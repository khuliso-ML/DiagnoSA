"""DiagnoSA - patient-centred chest X-ray support for South African clinics (pilot build).

RESEARCH / DEMO ONLY. Not a medical device. Not for clinical use Yet.
Run:  streamlit run main.py
"""
import hashlib
import html
import io
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from cryptography.fernet import Fernet
from PIL import Image, ImageDraw, ImageFont

from patient_text import CONSENT_VERSION, TEXT, VERIFIED

# ------------------------------------------------------------------ config
LABELS = ["TB", "Pneumonia", "Pleural effusion", "Cardiomegaly",
          "Consolidation", "Edema", "Pneumothorax", "Nodule/Mass"]
THRESH = {l: 0.50 for l in LABELS}
THRESH["TB"] = 0.35  # sensitivity favoured (mirrors upweighting in training); more false positives
SYMPTOMS = {"Cough > 2 weeks": 1, "Fever": 1, "Night sweats": 1,
            "Weight loss": 1, "TB contact": 1, "Coughing blood": 2}
LEVELS = ["Urgent", "Priority", "Routine"]
ICON = {"Urgent": "🔴", "Priority": "🟠", "Routine": "🟢"}
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def cfg(name, default=None):
    """Environment variable first, then Streamlit secrets."""
    if os.getenv(name):
        return os.environ[name]
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


DATA = Path(cfg("DIAGNOSA_DATA", "data"))
MODELS = Path(cfg("DIAGNOSA_MODELS", "models"))
IMG = DATA / "images"
IMG.mkdir(parents=True, exist_ok=True)
ALLOW_DEMO = str(cfg("DIAGNOSA_ALLOW_DEMO", "1")) == "1"  # set 0 for any pilot
EMR_URL, EMR_TOKEN = cfg("DIAGNOSA_EMR_URL"), cfg("DIAGNOSA_EMR_TOKEN")


def _fernet():
    k = cfg("DIAGNOSA_FERNET_KEY")
    if k:
        return Fernet(str(k).encode())
    p = DATA / ".fernet_key"
    if not p.exists():
        p.write_bytes(Fernet.generate_key())
    return Fernet(p.read_bytes().strip())


FERNET = _fernet()


# ------------------------------------------------------------------ CXR engine
def looks_like_xray(img):
    """Cheap input guard: large enough and (near) greyscale. Not a real classifier."""
    a = np.asarray(img.convert("RGB").resize((128, 128)), dtype=np.int16)
    colour = np.abs(a[..., 0] - a[..., 1]).mean() + np.abs(a[..., 1] - a[..., 2]).mean()
    return min(img.size) >= 256 and colour < 12


def prep(img):
    a = np.asarray(img.convert("RGB").resize((224, 224), Image.BILINEAR), dtype=np.float32) / 255
    return ((a - MEAN) / STD).transpose(2, 0, 1)[None].astype(np.float32)


def colormap(h):
    """Jet-style colours for heat values in [0,1]."""
    r = np.clip(1.5 - np.abs(4 * h - 3), 0, 1)
    g = np.clip(1.5 - np.abs(4 * h - 2), 0, 1)
    b = np.clip(1.5 - np.abs(4 * h - 1), 0, 1)
    return np.stack([r, g, b], -1) * 255


def render_overlay(img, cam, alpha=0.55, label=None):
    """Blend a [0,1] heatmap over the X-ray. Cold areas stay transparent."""
    base = img.convert("RGB")
    h = np.asarray(Image.fromarray((cam * 255).astype("uint8")).resize(base.size, Image.BICUBIC),
                   dtype=np.float32) / 255
    w = alpha * np.clip((h - 0.2) / 0.8, 0, 1)[..., None]
    out = np.asarray(base, dtype=np.float32) * (1 - w) + colormap(h) * w
    res = Image.fromarray(out.astype("uint8"))
    if label:  # watermark so simulated maps can never be mistaken for real ones
        size = max(14, base.size[0] // 16)
        try:
            font = ImageFont.load_default(size=size)
        except TypeError:
            font = ImageFont.load_default()
        d = ImageDraw.Draw(res)
        d.rectangle([0, 0, size * 7, size * 1.5], fill=(0, 0, 0))
        d.text((size * 0.3, size * 0.15), label, fill=(255, 200, 0), font=font)
    return res


def fake_cam(seed, n=56):
    """DEMO ONLY: smooth random blobs in the lung fields. Not model output."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n] / n
    cam = np.zeros((n, n))
    for _ in range(int(rng.integers(1, 3))):
        cy, cx, sd = rng.uniform(.3, .75), rng.uniform(.25, .75), rng.uniform(.07, .14)
        cam += np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * sd * sd))
    return (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)


# ------------------------------------------------------------------ logo
LOGO_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" '
            'fill="#0B3C5D"/><path fill="#fff" fill-rule="evenodd" d="M20 14H33A18 18 0 0 1 33 50H20Z '
            'M27 21H33A11 11 0 0 1 33 43H27Z"/><path fill="#2DD4BF" d="M31 30.5H40V33.5H31Z M34 27H37V37H34Z"/></svg>')


def mark_png(size=256):
    """Same mark as LOGO_SVG, drawn with PIL (used for the browser-tab icon)."""
    k = size * 4 / 64
    im = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    box = lambda x0, y0, x1, y1: [x0 * k, y0 * k, x1 * k, y1 * k]
    d.rounded_rectangle(box(0, 0, 63.9, 63.9), radius=14 * k, fill=(11, 60, 93, 255))
    d.rectangle(box(20, 14, 33, 50), fill="white")
    d.pieslice(box(15, 14, 51, 50), -90, 90, fill="white")
    d.rectangle(box(27, 21, 33, 43), fill=(11, 60, 93, 255))
    d.pieslice(box(22, 21, 44, 43), -90, 90, fill=(11, 60, 93, 255))
    d.rectangle(box(31, 30.5, 40, 33.5), fill=(45, 212, 191, 255))
    d.rectangle(box(34, 27, 37, 37), fill=(45, 212, 191, 255))
    return im.resize((size, size), Image.LANCZOS)


def show_logo(scale=1.0):
    """Drop your own file at assets/logo.png or assets/logo.svg to replace the built-in mark."""
    import base64
    d = Path(__file__).resolve().parent / "assets"
    if (d / "logo.png").exists():
        st.image(str(d / "logo.png"), width=int(220 * scale))
        return
    svg = (d / "logo.svg").read_text() if (d / "logo.svg").exists() else LOGO_SVG
    uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:{12 * scale:.0f}px">'
        f'<img src="{uri}" width="{44 * scale:.0f}" height="{44 * scale:.0f}">'
        f'<span style="font-size:{1.7 * scale:.2f}rem;font-weight:700;letter-spacing:-0.5px">'
        f'Diagno<span style="color:#14B8A6">SA</span></span></div>', unsafe_allow_html=True)


class Engine:
    """Torch .pt (gives Grad-CAM) > ONNX .onnx (lightweight) > demo (simulated scores)."""

    def __init__(self):
        self.tm = self.sess = None
        self.lock = threading.Lock()
        pt, onnx = MODELS / "diagnosa_densenet121.pt", MODELS / "diagnosa_densenet121.onnx"
        try:
            import torch
            import torch.nn as nn
            from torchvision import models
            if pt.exists():
                m = models.densenet121(weights=None)
                m.classifier = nn.Linear(m.classifier.in_features, len(LABELS))
                m.load_state_dict(torch.load(pt, map_location="cpu"))
                self.tm = m.eval()
        except ImportError:
            pass
        if self.tm is None and onnx.exists():
            import onnxruntime as ort
            self.sess = ort.InferenceSession(str(onnx), providers=["CPUExecutionProvider"])
        self.mode = "model" if (self.tm or self.sess) else "demo"

    def predict(self, img, raw):
        """Returns (probs, heatmap in [0,1] or None, kind). kind: 1 Grad-CAM, 2 occlusion, 3 simulated."""
        if self.tm is not None:
            probs, cam = self._torch(img)
            return probs, cam, 1
        if self.sess is not None:
            x = prep(img)
            p = self._sig(x)[0]
            return dict(zip(LABELS, p.round(3).tolist())), self._occlusion(x, int(p.argmax())), 2
        seed = int(hashlib.sha256(raw).hexdigest(), 16) % (2**32)  # demo: deterministic fake scores
        p = np.random.default_rng(seed).beta(1.2, 4, len(LABELS))
        return dict(zip(LABELS, p.round(3).tolist())), fake_cam(seed), 3

    def _sig(self, x):
        logits = self.sess.run(None, {self.sess.get_inputs()[0].name: x})[0]
        return 1 / (1 + np.exp(-logits))

    def _occlusion(self, x, top, g=7, win=64):
        """Gradient-free heatmap: how much does the top score drop when a patch is blanked out?"""
        base, step, batch = self._sig(x)[0, top], 224 // 7, []
        for i in range(g):
            for j in range(g):
                m = x.copy()
                cy, cx = i * step + step // 2, j * step + step // 2
                m[:, :, max(0, cy - win // 2):min(224, cy + win // 2), max(0, cx - win // 2):min(224, cx + win // 2)] = 0.0
                batch.append(m)
        try:
            p = self._sig(np.concatenate(batch))[:, top]
        except Exception:  # model exported with a fixed batch size
            p = np.array([self._sig(m)[0, top] for m in batch])
        cam = np.clip(base - p, 0, None).reshape(g, g)
        return (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)

    def _torch(self, img):
        import torch
        import torch.nn.functional as F
        with self.lock:
            feats = self.tm.features(torch.from_numpy(prep(img)))
            feats.retain_grad()
            logits = self.tm.classifier(F.adaptive_avg_pool2d(F.relu(feats), 1).flatten(1))
            probs = torch.sigmoid(logits)[0].detach().numpy()
            self.tm.zero_grad()
            logits[0, int(probs.argmax())].backward()  # Grad-CAM on top class
            w = feats.grad.mean(dim=(2, 3), keepdim=True)
            cam = F.relu((w * feats).sum(1)).squeeze().detach().numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        return dict(zip(LABELS, probs.round(3).tolist())), cam


@st.cache_resource
def engine():
    return Engine()


def triage(probs, symptoms, spo2, hiv, age):
    """Rule-based, NOT clinically validated."""
    score = round(probs["TB"] * 4)
    score += sum(SYMPTOMS[s] for s in symptoms)
    score += 4 if spo2 < 92 else 2 if spo2 < 95 else 0
    score += 1 if hiv == "Positive" else 0
    score += 1 if age < 5 or age > 65 else 0
    score += 4 if probs["Pneumothorax"] >= THRESH["Pneumothorax"] else 0
    return ("Urgent" if score >= 7 else "Priority" if score >= 4 else "Routine"), score


def to_fhir(r):
    """Simplified FHIR-style DiagnosticReport (illustrative, not validated)."""
    final = r["status"] == "reviewed"
    lvl = r["final_level"] if final else r["level"]
    tail = f"Clinician reviewed ({r['decision']})." if final else "Requires clinician review."
    plan = f" Patient plan: {OUTCOMES[r['patient_outcome']]}." if r.get("patient_outcome") else ""
    return {
        "resourceType": "DiagnosticReport", "id": r["id"],
        "status": "final" if final else "preliminary",
        "code": {"text": "AI-assisted chest X-ray screening (decision support)"},
        "subject": {"identifier": {"value": unseal(r.get("folder_enc")) or r["id"]}},
        "effectiveDateTime": r["created_at"],
        "conclusion": f"Top finding: {r['top_finding']}; TB probability {r['tb_prob']}; triage {lvl}. {tail}{plan}",
        "extension": [{"url": "triage-score", "valueInteger": r["score"]},
                      {"url": "inference-mode", "valueString": r["mode"]}],
    }


# ------------------------------------------------------------------ patient care
MIN_AGE = 15  # WHO does not yet recommend TB CAD under 15
SAST = timezone(timedelta(hours=2))
# What the clinician decides the patient should be told. Patients never see AI scores.
OUTCOMES = {"clear": "No urgent finding", "sputum": "TB test needed (sputum)", "return": "Come back for a check",
            "doctor": "See a doctor today", "emergency": "Emergency care now"}
NEEDS_DATE = ("sputum", "return")
RISKS = ["Had TB in the last 2 years", "Mine work or silica dust", "Diabetes", "Pregnant or may be pregnant", "Smokes"]
HIV = ["Unknown", "Prefers not to say", "Negative", "Positive"]


def today():
    return datetime.now(SAST).date()


def seal(s):
    return FERNET.encrypt(s.encode()).decode() if s else None


def unseal(s):
    return FERNET.decrypt(s.encode()).decode() if s else ""


def clean_cell(s):
    """South African cellphone number as +27XXXXXXXXX, or '' if blank."""
    s = re.sub(r"[\s()-]", "", s or "")
    if not s:
        return ""
    if not re.fullmatch(r"(\+27|27|0)[6-8]\d{8}", s):
        raise ValueError("Cellphone number should look like 082 123 4567")
    return "+27" + s[-9:]


def danger_signs(spo2, syms, probs=None):
    """Reasons this patient should not sit in a queue. Advisory; does not change the triage score."""
    out = []
    if spo2 is not None and spo2 < 92:
        out.append(f"oxygen is {spo2}%")
    if "Coughing blood" in syms:
        out.append("coughing blood")
    if probs and probs["Pneumothorax"] >= THRESH["Pneumothorax"]:
        out.append("possible collapsed lung on the X-ray")
    return out


def tb_test_reasons(syms, hiv, risks, probs):
    """South African targeted universal testing groups, plus symptoms and the AI flag."""
    r = []
    if hiv == "Positive":
        r.append("living with HIV")
    if "TB contact" in syms:
        r.append("TB contact")
    if RISKS[0] in risks:
        r.append("TB in the last 2 years")
    if any(s != "TB contact" for s in syms):
        r.append("symptoms")
    if probs["TB"] >= THRESH["TB"]:
        r.append("X-ray flagged by the AI")
    return r


def patient_parts(c, discreet=False):
    """[(heading or None, text)] the patient may see, in one or two languages."""
    lang = c["language"] if c["language"] in TEXT else "English"
    out = []
    for l in ([lang] if VERIFIED[lang] else [lang, "English"]):
        t = TEXT[l]
        date = (t["come_back"].format(date=c["return_date"]) if c["return_date"] else "")
        if discreet:
            parts = [("Clinic visit", date)] if l == "English" else [(None, date)]
            out += [p for p in parts if p[1]] + [(t["danger"], "; ".join(t["danger_list"]) + ". " + t["call"])]
            continue
        out += [(t["title"], t["checked"]), (t["next"], t[c["patient_outcome"]])]
        if date:
            out.append((None, date))
        out += [(t["danger"], "; ".join(t["danger_list"]) + ". " + t["call"]), (None, t["meds"]), (None, t["rights"])]
    if not discreet and c["patient_note"]:
        out.append(("From your health worker", c["patient_note"]))
    return out


def patient_letter(c, discreet=False):
    """Large-print, self-contained HTML. Works offline and prints from any browser."""
    if c["status"] != "reviewed" or not c["patient_outcome"]:
        raise ValueError("A clinician must review the X-ray before the patient gets a result")
    e = html.escape
    body = "".join((f"<h2>{e(h)}</h2>" if h else "") + f"<p>{e(x)}</p>" for h, x in patient_parts(c, discreet))
    demo = "<p class=demo>PRACTICE ONLY. This is not a real result.</p>" if c["mode"] == "demo" else ""
    return ("<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            f"<title>{'Clinic visit' if discreet else 'Your clinic letter'}</title><style>"
            "body{font:20px/1.5 Arial,sans-serif;max-width:700px;margin:24px auto;padding:0 16px;color:#111}"
            "h2{font-size:24px;margin:24px 0 4px;color:#0B3C5D}p{margin:4px 0 12px}"
            ".demo{border:4px solid #b00;padding:12px;font-weight:bold;color:#b00}</style></head><body>"
            f"{demo}{body}<p><small>Ref: {e(c['id'])}</small></p></body></html>")


# ------------------------------------------------------------------ database
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
  pw_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('nurse','clinician','admin')),
  active INTEGER DEFAULT 1, created_at TEXT);
CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, created_at TEXT NOT NULL, created_by TEXT NOT NULL,
  age INTEGER, hiv TEXT, spo2 INTEGER, symptoms TEXT, probs TEXT NOT NULL, top_finding TEXT, tb_prob REAL,
  level TEXT, score INTEGER, mode TEXT, has_overlay INTEGER DEFAULT 0, status TEXT DEFAULT 'pending',
  decision TEXT, final_level TEXT, notes TEXT, reviewed_by TEXT, reviewed_at TEXT,
  synced INTEGER DEFAULT 0, synced_at TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts TEXT, actor TEXT, action TEXT, case_id TEXT, detail TEXT);
"""
# Added to existing databases on start-up; nothing is removed.
NEW_COLUMNS = ["language", "consent_by", "consent_version", "consent_at", "interpreter", "folder_enc", "cell_enc",
               "risks", "patient_outcome", "patient_note", "return_date", "returned_at", "understood_at"]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def tx():
    c = sqlite3.connect(DATA / "diagnosa.db", timeout=10)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def hash_pw(pw, salt=None):
    salt = salt or os.urandom(16)
    return salt.hex() + ":" + hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32).hex()


def verify_pw(pw, stored):
    import hmac
    return hmac.compare_digest(hash_pw(pw, bytes.fromhex(stored.split(":")[0])), stored)


def audit(c, actor, action, case_id=None, detail=""):
    c.execute("INSERT INTO audit(ts,actor,action,case_id,detail) VALUES(?,?,?,?,?)",
              (now(), actor, action, case_id, detail))


@st.cache_resource
def init_db():
    with tx() as c:
        c.executescript(SCHEMA)
        have = {r["name"] for r in c.execute("PRAGMA table_info(cases)")}
        for col in NEW_COLUMNS:
            if col not in have:
                c.execute(f"ALTER TABLE cases ADD COLUMN {col} TEXT")
        if not c.execute("SELECT 1 FROM users").fetchone():
            pw = cfg("DIAGNOSA_ADMIN_PASSWORD") or secrets.token_urlsafe(12)
            c.execute("INSERT INTO users(username,pw_hash,role,created_at) VALUES('admin',?,'admin',?)",
                      (hash_pw(str(pw)), now()))
            if not cfg("DIAGNOSA_ADMIN_PASSWORD"):
                print(f"[DiagnoSA] First run. admin password: {pw}")
    return True


# ------------------------------------------------------------------ services
@st.cache_resource
def _fails():
    return {}


def need(actor, *roles):
    """Enforce the role here too, not only by hiding pages."""
    with tx() as c:
        u = c.execute("SELECT role FROM users WHERE username=? AND active=1", (actor,)).fetchone()
    if not u or u["role"] not in roles:
        raise ValueError("You do not have permission to do this")


def authenticate(username, password):
    f = _fails()
    n, t = f.get(username, (0, 0))
    if n >= 5 and time.time() - t < 900:
        raise ValueError("Too many attempts. Try again in 15 minutes.")
    with tx() as c:
        u = c.execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
        ok = bool(u) and verify_pw(password, u["pw_hash"])
        audit(c, username, "login_ok" if ok else "login_fail")
    if not ok:
        f[username] = (n + 1, time.time())
        raise ValueError("Invalid credentials")
    f.pop(username, None)
    return u["username"], u["role"]


def add_user(actor, username, password, role):
    need(actor, "admin")
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters")
    if not username.strip():
        raise ValueError("Username required")
    with tx() as c:
        if c.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            raise ValueError("Username exists")
        c.execute("INSERT INTO users(username,pw_hash,role,created_at) VALUES(?,?,?,?)",
                  (username, hash_pw(password), role, now()))
        audit(c, actor, "user_create", detail=f"{username}:{role}")


def set_active(actor, username, active):
    need(actor, "admin")
    if username == actor:
        raise ValueError("You cannot deactivate yourself")
    with tx() as c:
        c.execute("UPDATE users SET active=? WHERE username=?", (int(active), username))
        audit(c, actor, "user_activate" if active else "user_deactivate", detail=username)


def change_password(actor, old, new):
    if len(new) < 10:
        raise ValueError("Password must be at least 10 characters")
    with tx() as c:
        r = c.execute("SELECT pw_hash FROM users WHERE username=?", (actor,)).fetchone()
        if not verify_pw(old, r["pw_hash"]):
            raise ValueError("Current password is wrong")
        c.execute("UPDATE users SET pw_hash=? WHERE username=?", (hash_pw(new), actor))
        audit(c, actor, "password_change")


def _row(r):
    d = dict(r)
    d["probs"] = json.loads(d["probs"])
    return d


def list_cases(status=None):
    """Most urgent first, then whoever has waited longest."""
    q = "SELECT * FROM cases" + (" WHERE status=?" if status else "")
    q += " ORDER BY CASE level WHEN 'Urgent' THEN 0 WHEN 'Priority' THEN 1 ELSE 2 END, created_at"
    with tx() as c:
        return [_row(r) for r in c.execute(q, (status,) if status else ())]


def get_case(cid):
    with tx() as c:
        r = c.execute("SELECT * FROM cases WHERE id=?", (cid,)).fetchone()
    if not r:
        raise ValueError("Case not found")
    return _row(r)


def load_xray(raw):
    """Open an image. 16-bit X-rays are rescaled; a plain convert() would turn them white."""
    img = Image.open(io.BytesIO(raw))
    img.load()
    if img.mode.startswith(("I", "F")):
        a = np.asarray(img, dtype=np.float32)
        a = (a - a.min()) / max(float(a.max() - a.min()), 1e-8)
        img = Image.fromarray((a * 255).astype("uint8"))
    return img


def create_case(actor, raw, age, spo2, hiv, syms, risks=(), language="English", consent_by="Patient",
                interpreter="", folder="", cell=""):
    need(actor, "nurse", "clinician")
    if age < MIN_AGE:
        raise ValueError(f"AI reading is for people aged {MIN_AGE} and older. A clinician must see this child.")
    cell = clean_cell(cell)
    eng = engine()
    if eng.mode == "demo" and not ALLOW_DEMO:
        raise ValueError("No trained model loaded. Refusing to produce simulated results.")
    if len(raw) > 15_000_000:
        raise ValueError("File too large (15 MB max)")
    try:
        img = load_xray(raw)
    except Exception:
        raise ValueError("Not a valid PNG/JPG image")
    if not looks_like_xray(img):
        raise ValueError("This does not look like a chest X-ray (too small or a colour image)")
    probs, cam, kind = eng.predict(img, raw)
    level, score = triage(probs, syms, spo2, hiv, age)
    top = max(probs, key=probs.get)
    cid = "PT-" + uuid.uuid4().hex[:8]  # pseudonymous, no names stored
    (IMG / f"{cid}.enc").write_bytes(FERNET.encrypt(raw))
    if cam is not None:
        buf = io.BytesIO()
        Image.fromarray((cam * 255).astype("uint8")).save(buf, "PNG")
        (IMG / f"{cid}.cam.enc").write_bytes(FERNET.encrypt(buf.getvalue()))
    row = dict(id=cid, created_at=now(), created_by=actor, age=age, hiv=hiv, spo2=spo2, symptoms=", ".join(syms),
               probs=json.dumps(probs), top_finding=top, tb_prob=probs["TB"], level=level, score=score,
               mode=eng.mode, has_overlay=kind if cam is not None else 0, risks=", ".join(risks),
               language=language, consent_by=consent_by, consent_version=CONSENT_VERSION, consent_at=now(),
               interpreter=interpreter, folder_enc=seal(folder.strip()), cell_enc=seal(cell))
    with tx() as c:
        c.execute(f"INSERT INTO cases({','.join(row)}) VALUES({','.join('?' * len(row))})", list(row.values()))
        audit(c, actor, "consent", cid, f"{consent_by}, {language}, {CONSENT_VERSION}")
        audit(c, actor, "case_create", cid, f"level={level} mode={eng.mode}")
    return get_case(cid)


def case_image(actor, cid, part="orig", log=True):
    """part: 'orig' (X-ray) or 'cam' (raw heatmap). Returns bytes, or None if absent."""
    path = IMG / f"{cid}.{'cam.' if part == 'cam' else ''}enc"
    if not path.exists():
        return None
    data = FERNET.decrypt(path.read_bytes())
    if part == "orig" and log:
        with tx() as con:
            audit(con, actor, "image_view", cid)
    return data


def review_case(actor, cid, decision, final_level, notes, outcome, patient_note="", return_date=None):
    need(actor, "clinician")
    c = get_case(cid)
    if decision == "overridden" and not notes.strip():
        raise ValueError("Notes are required when overriding the AI triage")
    if outcome not in OUTCOMES:
        raise ValueError("Choose what the patient should be told")
    if outcome in NEEDS_DATE and not return_date:
        raise ValueError("Choose the date the patient should come back")
    final = c["level"] if decision == "accepted" else final_level
    if final == "Urgent" and outcome in ("clear", "return"):
        raise ValueError("Triage is Urgent, but the patient message is not. Please check both.")
    with tx() as con:
        n = con.execute("""UPDATE cases SET status='reviewed',decision=?,final_level=?,notes=?,reviewed_by=?,
                       reviewed_at=?,patient_outcome=?,patient_note=?,return_date=? WHERE id=? AND status='pending'""",
                        (decision, final, notes, actor, now(), outcome, patient_note.strip(),
                         str(return_date) if return_date else None, cid)).rowcount
        if not n:
            raise ValueError("Already reviewed")
        audit(con, actor, "case_review", cid, f"{decision}->{final}; patient={outcome}")


def mark(actor, cid, what):
    """what: 'understood' (teach-back done) or 'returned' (came back to the clinic)."""
    need(actor, "nurse", "clinician")
    col = {"understood": "understood_at", "returned": "returned_at"}[what]
    with tx() as c:
        c.execute(f"UPDATE cases SET {col}=? WHERE id=?", (now(), cid))
        audit(c, actor, f"patient_{what}", cid)


def delete_case(actor, cid):
    need(actor, "admin")
    get_case(cid)
    for p in IMG.glob(f"{cid}.*"):
        p.unlink()
    with tx() as c:
        c.execute("DELETE FROM cases WHERE id=?", (cid,))
        audit(c, actor, "case_delete", cid, "data-subject request")


def emr_ready():
    """Reviewed, real (not simulated), and linked to a patient folder."""
    return [c for c in list_cases("reviewed") if not c["synced"] and c["mode"] == "model" and c["folder_enc"]]


def emr_sync(actor):
    """Stops at the first failure; the rest stay queued. No lock is held during network calls."""
    need(actor, "clinician", "admin")
    if not EMR_URL:
        raise ValueError("No EMR is set up, so nothing was sent")
    import requests
    rows, done = emr_ready(), 0
    h = {"Authorization": f"Bearer {EMR_TOKEN}"} if EMR_TOKEN else {}
    for r in rows:
        try:
            requests.post(EMR_URL, json=to_fhir(r), headers=h, timeout=10).raise_for_status()
        except Exception as e:
            return done, len(rows) - done, f"EMR unreachable or rejected record: {type(e).__name__}"
        with tx() as c:
            c.execute("UPDATE cases SET synced=1,synced_at=? WHERE id=?", (now(), r["id"]))
            audit(c, actor, "emr_sync", r["id"], EMR_URL)
        done += 1
    return done, 0, None


def audit_rows():
    with tx() as c:
        return [dict(r) for r in c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 500")]


def user_rows():
    with tx() as c:
        return [dict(r) for r in c.execute("SELECT username,role,active,created_at FROM users")]


# ------------------------------------------------------------------ UI
ss = st.session_state
HEAT_NAME = {1: "Grad-CAM", 2: "Occlusion map", 3: "SIMULATED heatmap (demo mode)"}


def name_of(c):
    folder = unseal(c["folder_enc"])
    return f"{c['id']}" + (f" · folder {folder}" if folder else "")


def words(s):
    return [x for x in (s or "").split(", ") if x]


def show_case(c):
    """STAFF view. Not for patients."""
    st.subheader(f"{ICON[c['level']]} AI triage: {c['level']} (score {c['score']}) · {name_of(c)}")
    st.caption(f"Staff only. Age {c['age']} · oxygen {c['spo2']}% · HIV {c['hiv']} · speaks {c['language'] or 'English'}"
               f" · symptoms: {c['symptoms'] or 'none'} · risks: {c['risks'] or 'none'}")
    if c["status"] == "reviewed":
        st.success(f"Clinician {c['reviewed_by']}: {c['decision']} → {c['final_level']}. {c['notes'] or ''}")
    else:
        signs = danger_signs(c["spo2"], words(c["symptoms"]), c["probs"])
        if signs:
            st.error("**Do not leave this patient in the queue:** " + ", ".join(signs) + ". Call a clinician now.")
        st.warning("Awaiting clinician review. AI output is decision support only.")
    flagged = [k for k, p in c["probs"].items() if p >= THRESH[k]]
    if flagged and c["level"] == "Routine":
        st.warning(f"The AI flagged {', '.join(flagged)}, but the triage rule says Routine. Please look carefully.")
    why = tb_test_reasons(words(c["symptoms"]), c["hiv"], words(c["risks"]), c["probs"])
    if why:
        st.info("**Consider a TB sputum test** (" + ", ".join(why) + "). An X-ray cannot confirm or rule out TB.")
    seen = ss.setdefault("seen", set())
    raw = case_image(ss.user, c["id"], "orig", log=c["id"] not in seen)
    if raw is None:
        st.info("The X-ray image for this case is no longer available.")
        return
    seen.add(c["id"])
    orig = load_xray(raw)
    kind = int(c["has_overlay"] or 0)
    cam_bytes = case_image(ss.user, c["id"], "cam") if kind else None
    top = c["top_finding"]
    if cam_bytes:
        alpha = st.slider("Heatmap opacity", 0.0, 1.0, 0.55, 0.05, key=f"alpha_{c['id']}")
    a, b = st.columns(2)
    a.image(orig, caption="Uploaded X-ray")
    if cam_bytes:
        cam = np.asarray(Image.open(io.BytesIO(cam_bytes)), dtype=np.float32) / 255
        b.image(render_overlay(orig, cam, alpha, "SIMULATED" if kind == 3 else None),
                caption=f"{HEAT_NAME.get(kind, 'Heatmap')} for top finding: {top} ({c['probs'][top]:.0%})")
        b.caption("Red/yellow = stronger influence on the model's top finding. It shows where the model "
                  "looked, not where disease is." +
                  (" Illustrative only: random pattern, no real model loaded." if kind == 3 else ""))
    else:
        b.info("No heatmap available for this case.")
    df = pd.DataFrame({"Finding": list(c["probs"]), "Probability": list(c["probs"].values()),
                       "Flagged": [p >= THRESH[k] for k, p in c["probs"].items()]})
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"Probability": st.column_config.ProgressColumn(min_value=0.0, max_value=1.0)})
    st.caption(f"TB flag threshold {THRESH['TB']} (others 0.50). Lower TB threshold favours sensitivity "
               "and increases false positives.")


def next_patient():
    ss.n = ss.get("n", 0) + 1  # new widget keys, so nothing carries over from the last patient
    ss.pop("last", None)


def screener():
    n = ss.setdefault("n", 0)
    st.button("Start next patient", on_click=next_patient)
    st.subheader("1. Talk to the patient")
    lang = st.selectbox("Which language is most comfortable for the patient?", list(TEXT), key=f"lang{n}")
    st.info(TEXT[lang]["consent"])
    if not VERIFIED[lang]:
        st.caption("Draft translation, not yet checked by a health translator. Use an interpreter. English: "
                   + TEXT["English"]["consent"])
    c1, c2 = st.columns(2)
    by = c1.selectbox("Who agreed?", ["Patient", "Parent or legal guardian", "Other person legally allowed"],
                      key=f"by{n}")
    interp = c2.text_input("Interpreter (role only, e.g. nurse, community health worker)", key=f"int{n}")
    consent = st.checkbox("I read this out, answered questions, and the person above freely agreed (POPIA)",
                          key=f"ok{n}")
    st.caption("If the answer is no: do not use this tool. Continue with normal care.")

    st.subheader("2. Check the patient")
    c1, c2, c3 = st.columns(3)
    age = c1.number_input("Age", 0, 110, None, key=f"age{n}")
    spo2 = c2.number_input("Oxygen, SpO₂ (%)", 50, 100, None, key=f"spo2{n}",
                           help="Finger oximeters can read too high on darker skin, and cold hands or nail polish "
                                "affect them. If the patient looks breathless, trust the patient.")
    hiv = c3.selectbox("HIV status (ask in private; may decline)", HIV, key=f"hiv{n}")
    syms = st.multiselect("Symptoms", list(SYMPTOMS), key=f"syms{n}")
    risks = st.multiselect("Other things that matter", RISKS, key=f"risks{n}")
    signs = danger_signs(spo2, syms)
    if signs:
        st.error("**Get a clinician now, before the X-ray:** " + ", ".join(signs) + ".")
    if "Pregnant or may be pregnant" in risks:
        st.warning("Pregnant or may be pregnant: a clinician should decide whether the X-ray is needed and use shielding "
                   "per local policy.")
    if age is not None and age < MIN_AGE:
        st.error(f"This AI must not be used under age {MIN_AGE}. Send the child to a clinician.")
    elif age is not None and age < 18 and by == "Patient":
        st.warning("Under 18: check whether a parent or guardian must also agree, per clinic policy.")

    st.subheader("3. Keep in touch (optional)")
    c1, c2 = st.columns(2)
    folder = c1.text_input("Clinic folder number or HPRN", key=f"folder{n}", help="Stored encrypted. Needed for the EMR.")
    cell = c2.text_input("Cellphone, only if it is safe to contact them", key=f"cell{n}",
                         help="Ask: does anyone else read your messages? Reminders never mention TB, HIV or results.")

    st.subheader("4. X-ray")
    up = st.file_uploader("Chest X-ray (PNG/JPG)", type=["png", "jpg", "jpeg"], key=f"up{n}")
    inputs = (up.file_id if up else None, age, spo2, hiv, tuple(syms), tuple(risks), folder, cell, lang)
    ready = consent and up and age is not None and age >= MIN_AGE and spo2 is not None
    if st.button("Analyse", type="primary", disabled=not ready):
        ss.pop("last", None)
        try:
            c = create_case(ss.user, up.getvalue(), age, spo2, hiv, syms, risks, lang, by, interp, folder, cell)
            ss.last = (c["id"], inputs)
        except ValueError as e:
            st.error(str(e))
    if ss.get("last"):
        cid, used = ss.last
        if used != inputs:
            st.info("Details have changed, so the earlier result is hidden. Analyse again or start the next patient.")
            return
        st.success(f"Tell the patient: {TEXT[lang]['waiting']}" +
                   ("" if lang == "English" else f"  \n_{TEXT['English']['waiting']}_"))
        try:
            show_case(get_case(cid))
        except ValueError as e:
            st.info(str(e))


def waited(c):
    mins = int((datetime.now(timezone.utc) - datetime.fromisoformat(c["created_at"])).total_seconds() // 60)
    return f"{mins} min" if mins < 60 else f"{mins // 60} h" if mins < 2880 else f"{mins // 1440} days"


def review_queue():
    cases = list_cases("pending")
    if not cases:
        st.info("No patients waiting for review.")
        return
    by_id = {c["id"]: c for c in cases}
    cid = st.selectbox(f"{len(cases)} waiting (most urgent, then longest wait)", list(by_id),
                       format_func=lambda i: f"{ICON[by_id[i]['level']]} {name_of(by_id[i])} · {by_id[i]['level']} · "
                                             f"waiting {waited(by_id[i])}")
    c = by_id[cid]
    show_case(c)
    with st.form(f"review_{cid}"):  # keyed per patient, so notes never carry over
        st.markdown("**Your decision**")
        decision = st.radio("Decision", ["accepted", "overridden"], horizontal=True, key=f"dec_{cid}")
        final = st.selectbox("Final triage level (used if overriding)", LEVELS, index=LEVELS.index(c["level"]),
                             key=f"fin_{cid}")
        notes = st.text_area("Clinical notes, staff only (required if overriding)", key=f"notes_{cid}")
        st.markdown("**What the patient will be told**")
        outcome = st.selectbox("Message", list(OUTCOMES), index=None, format_func=OUTCOMES.get, key=f"out_{cid}",
                               help="\n\n".join(f"**{OUTCOMES[k]}:** {TEXT['English'][k]}" for k in OUTCOMES))
        when = st.date_input("Come back on (needed for a TB test or check)", None, min_value=today(), key=f"when_{cid}")
        note = st.text_area("Personal note to the patient (plain words, in their language; goes on their letter)",
                            key=f"pn_{cid}")
        if st.form_submit_button("Sign off", type="primary"):
            try:
                review_case(ss.user, cid, decision, final, notes, outcome, note, when)
                st.rerun()
            except ValueError as e:
                st.error(str(e))


def patient_results():
    cases = sorted(list_cases(), key=lambda c: c["created_at"], reverse=True)
    if not cases:
        st.info("No patients yet.")
        return
    by_id = {c["id"]: c for c in cases}
    cid = st.selectbox("Patient", list(by_id), index=None, format_func=lambda i: name_of(by_id[i]),
                       placeholder="Choose, and check the folder number with the patient")
    if not cid:
        return
    c = by_id[cid]
    if c["status"] != "reviewed":
        for l in dict.fromkeys([c["language"] or "English", "English"]):
            st.info(TEXT.get(l, TEXT["English"])["waiting"])
        return
    if not c["patient_outcome"]:
        st.warning("This case was reviewed before patient messages existed. Ask the clinician to speak to the patient.")
        return
    if c["mode"] == "demo":
        st.error("PRACTICE ONLY. This is not a real result.")
    st.caption("Talk in private. Ask who the patient wants in the room. Sit down, and go slowly.")
    with st.container(border=True):
        for h, x in patient_parts(c):
            if h:
                st.markdown(f"### {h}")
            st.text(x)
    a, b = st.columns(2)
    a.download_button("Full letter (print)", patient_letter(c), f"letter-{cid}.html", "text/html")
    b.download_button("Private slip (no diagnosis)", patient_letter(c, True), f"visit-{cid}.html", "text/html",
                      help="For patients who do not want family or an employer to see why they came.")
    if c["understood_at"]:
        st.success("Patient explained it back in their own words.")
    else:
        st.markdown("**Check that it was clear.** Ask: *I want to be sure I explained well. What will you do next, "
                    "when will you come back, and what would make you get help sooner?*")
        if ss.role != "admin" and st.button("The patient explained it back"):
            mark(ss.user, cid, "understood")
            st.rerun()


def followups():
    due = sorted((c for c in list_cases("reviewed") if c["return_date"] and not c["returned_at"]),
                 key=lambda c: c["return_date"])
    if not due:
        st.info("No patients due to come back.")
        return
    late = [c for c in due if c["return_date"] < str(today())]
    a, b = st.columns(2)
    a.metric("Due to come back", len(due))
    b.metric("Missed their date", len(late))
    for c in due:
        with st.expander(f"{'🔴 Missed' if c in late else '📅'} {c['return_date']} · {name_of(c)} · "
                         f"{OUTCOMES[c['patient_outcome']]}"):
            lang = c["language"] if c["language"] in TEXT else "English"
            cell = unseal(c["cell_enc"])
            st.write(f"Speaks {lang}. " + (f"Contact: {cell}" if cell else "No safe number: follow the clinic tracing policy."))
            if cell and c not in late:
                st.caption("Message to copy. It does not mention TB, HIV or results. Nothing is sent automatically.")
                st.code(TEXT[lang]["reminder"].format(date=c["return_date"]), language=None, wrap_lines=True)
            if c in late:
                st.write("Ask kindly what got in the way (taxi fare, work, childcare, stigma, medicine side effects) "
                         "and agree a date that works.")
            if st.button("Patient came back", key=f"ret_{c['id']}"):
                mark(ss.user, c["id"], "returned")
                st.rerun()


def support():
    st.markdown("""
**Emergency:** ambulance **10177**, or **112** from a cellphone
**National AIDS Helpline (free):** 0800 012 322
**Information Regulator (privacy complaints, free):** 0800 017 160

Patients may:
- say no to AI and get the same care
- ask for an interpreter, or someone of their choice in the room
- ask a clinician to explain a result, or get a second opinion
- see or correct their record, or ask for it to be deleted (the clinic must check how long the law requires records to be kept)
- complain to the clinic without it affecting their care

Words that help: "person with TB", not "TB suspect". "Missed a visit", not "defaulter".
""".replace("\n**", "  \n**"))


HIDE = ["probs", "folder_enc", "cell_enc", "notes", "patient_note"]


def dashboard():
    cs = list_cases()
    if not cs:
        st.info("No cases analysed yet.")
        return
    df = pd.DataFrame(cs).drop(columns=HIDE)
    rev = df[df.status == "reviewed"]
    told = rev[rev.patient_outcome.notna()]
    m = st.columns(6)
    m[0].metric("Patients", len(df))
    m[1].metric("Waiting for review", int((df.status == "pending").sum()))
    m[2].metric("Urgent and waiting", int(((df.level == "Urgent") & (df.status == "pending")).sum()))
    m[3].metric("Missed return date", int(((rev.return_date.fillna("9999") < str(today())) & rev.returned_at.isna()).sum()))
    m[4].metric("Result explained", f"{told.understood_at.notna().mean():.0%}" if len(told) else "n/a")
    m[5].metric("Override rate", f"{(rev.decision == 'overridden').mean():.0%}" if len(rev) else "n/a")
    st.bar_chart(df.level.value_counts())
    if ss.role in ("clinician", "admin"):
        st.dataframe(df, hide_index=True, width="stretch")
        st.download_button("Download CSV", df.to_csv(index=False), "diagnosa_cases.csv")


def emr():
    reviewed, ready = list_cases("reviewed"), emr_ready()
    st.write(f"**Ready to send:** {len(ready)}  ·  **Network:** {'offline' if ss.offline else 'online'}")
    st.caption("Only clinician-reviewed, non-simulated cases with a folder number are sent.")
    if not EMR_URL:
        st.info("No EMR is set up. Set DIAGNOSA_EMR_URL to send records.")
    if st.button("Sync to EMR", disabled=ss.offline or not EMR_URL or not ready):
        done, left, err = emr_sync(ss.user)
        (st.error if err else st.success)(err or f"Synced {done} record(s).")
    if reviewed:
        pick = st.selectbox("Preview FHIR-style payload", [c["id"] for c in reviewed])
        st.json(to_fhir(get_case(pick)))


def admin_tab():
    st.subheader("Users")
    with st.form("newuser"):
        c1, c2, c3 = st.columns(3)
        name, pw = c1.text_input("Username"), c2.text_input("Password (10+ chars)", type="password")
        role = c3.selectbox("Role", ["nurse", "clinician", "admin"])
        if st.form_submit_button("Create user"):
            try:
                add_user(ss.user, name, pw, role)
                st.success("User created")
            except ValueError as e:
                st.error(str(e))
    users = user_rows()
    st.dataframe(pd.DataFrame(users), hide_index=True, width="stretch")
    others = {u["username"]: u["active"] for u in users if u["username"] != ss.user}
    if others:
        who = st.selectbox("Staff member", list(others))
        if st.button("Deactivate" if others[who] else "Reactivate"):
            set_active(ss.user, who, not others[who])
            st.rerun()
    st.subheader("Delete a case (data-subject request)")
    ids = [c["id"] for c in list_cases()]
    if ids:
        d1, d2 = st.columns([3, 1])
        pick = d1.selectbox("Case", ids, label_visibility="collapsed")
        if d2.button("Delete case and images"):
            delete_case(ss.user, pick)
            st.rerun()
    st.subheader("Audit log")
    st.dataframe(pd.DataFrame(audit_rows()), hide_index=True, width="stretch")


def compliance():
    st.markdown(f"""
**Built into this prototype**
- Consent read in the patient's language, with who agreed, when and which wording recorded
- No patient names; folder and cellphone numbers and X-rays encrypted at rest
- Patients get a result only after a clinician signs off, and never see AI scores
- AI reading refused under age {MIN_AGE} (WHO does not yet recommend TB CAD for younger children)
- Role-based access, scrypt password hashing, login throttling, audit log
- Simulated cases are marked as practice and never sent to the EMR

**Still needed before any real use**
- Every translation checked by a fluent health translator (`patient_text.py`), and the other official languages added
- Triage rules approved by clinicians
- POPIA review: health data, consent for under-18s, record-retention periods, Information Officer
- Validation on South African clinical data, with subgroup performance (age, sex, HIV status, equipment)
- SAHPRA registration
- Encryption key kept apart from `data/`, backups, TLS, per-clinic data separation, DICOM ingestion
- ISO 13485, IEC 62304, ISO 14971 documentation; ethics approval; incident process
""")


def main():
    st.set_page_config(page_title="DiagnoSA", page_icon=mark_png(128), layout="wide")
    init_db()
    ss.setdefault("offline", False)
    if not ss.get("user"):
        show_logo(1.6)
        st.caption("Research prototype. Not a medical device.")
        with st.form("login"):
            u, p = st.text_input("Username"), st.text_input("Password", type="password")
            if st.form_submit_button("Sign in", type="primary"):
                try:
                    ss.user, ss.role = authenticate(u, p)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        return

    views = {
        "nurse": {"See a patient": screener, "Patient results": patient_results, "Follow-ups": followups,
                  "Clinic dashboard": dashboard},
        "clinician": {"Review queue": review_queue, "See a patient": screener, "Patient results": patient_results,
                      "Follow-ups": followups, "Clinic dashboard": dashboard, "EMR bridge": emr},
        "admin": {"Clinic dashboard": dashboard, "EMR bridge": emr, "Users & audit": admin_tab},
    }[ss.role]
    views["Help and patient rights"] = support
    views["Compliance notes"] = compliance

    with st.sidebar:
        show_logo()
        st.caption(f"Signed in: **{ss.user}** ({ss.role})")
        page = st.radio("Go to", list(views), key="page")  # one page at a time: others do not run or log views
        ss.offline = st.toggle("Offline mode", ss.offline, help="Keeps records on this computer; EMR sync disabled.")
        st.caption("Inference mode: **" + ("trained model" if engine().mode == "model" else "DEMO (simulated scores)") + "**")
        if engine().mode == "demo":
            st.warning(f"No weights in `{MODELS}`. Scores are simulated and meaningless clinically.")
        st.error("Research prototype. Not a medical device. Clinician must review every result.")
        with st.expander("Change password"):
            with st.form("pw"):
                old, new = st.text_input("Current", type="password"), st.text_input("New (10+ chars)", type="password")
                if st.form_submit_button("Update"):
                    try:
                        change_password(ss.user, old, new)
                        st.success("Password updated")
                    except ValueError as e:
                        st.error(str(e))
        if st.button("Sign out"):
            ss.clear()
            st.rerun()
    try:
        views[page]()
    except ValueError as e:  # e.g. account deactivated while signed in
        st.error(str(e))


if __name__ == "__main__":
    main()
