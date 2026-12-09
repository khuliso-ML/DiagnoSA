# DiagnoSA

## Project overview

DiagnoSA helps South African clinics screen chest X-rays for tuberculosis (TB) and other lung and heart conditions. An AI model suggests how urgent each case is, a clinician decides, and the patient gets a clear explanation in their own language.

> **Research prototype. Not a medical device and not for clinical use.**
> No trained model is included, so results are **simulated** until you add one.

### How it works

1. **Consent:** a nurse reads a short explanation aloud in the patient's language. Saying no does not affect care.
2. **Screening:** the nurse records age, oxygen level, HIV status (optional), symptoms and risks, then uploads the X-ray.
3. **AI support:** the app scores eight findings, shows a heatmap and suggests Urgent, Priority or Routine.
4. **Clinician review:** a clinician accepts or overrides the suggestion and chooses what to tell the patient.
5. **Results and follow-up:** the patient gets a printable letter, and staff can see who is due back or has missed a visit.

The eight findings are TB, pneumonia, pleural effusion, cardiomegaly, consolidation, edema, pneumothorax and nodule/mass.

## Features

**For patients**

- Five languages: English, isiZulu, isiXhosa, Afrikaans and Sesotho
- No result until a clinician signs off, and AI scores are never shown to patients
- A private visit slip and reminder text that don't mention TB, HIV or results
- Warnings to staff about danger signs, such as low oxygen or coughing blood
- No AI reading for children under 15, as [WHO does not yet recommend it](https://www.who.int/news/item/11-06-2025-who-approves-six-software-products-for-computer-aided-detection-of-tb-on-chest-x-ray)

**For clinic staff**

- AI scores for eight chest X-ray findings, with a heatmap showing where the model looked
- Suggested urgency level and a review queue with the most urgent patients first
- Prompts to consider a TB sputum test
- Follow-up list, clinic dashboard and export to a patient records system (EMR)
- Separate nurse, clinician and admin access, encrypted X-rays and an audit log

## Technologies used

| Area | Technology |
|---|---|
| Language | Python |
| Web app | Streamlit |
| AI model | DenseNet-121, run with ONNX Runtime or PyTorch |
| Heatmaps | Grad-CAM (PyTorch) or occlusion maps (ONNX) |
| Images and data | Pillow, NumPy, pandas |
| Database | SQLite |
| Security | Fernet encryption (`cryptography`), scrypt password hashing |
| EMR connection | Requests, with FHIR-style JSON |
| Testing | pytest, Streamlit AppTest |

## Setup instructions

You need Python 3 (tested on 3.14). In PowerShell, from this folder:

```powershell
py -m pip install -r requirements.txt
$env:DIAGNOSA_ADMIN_PASSWORD = "choose-a-long-password"   # only used the first time
py -m streamlit run main.py
```

1. Open the address shown in the terminal, usually <http://localhost:8501>.
2. Sign in as `admin`. If you didn't set a password, a random one is printed in the terminal on first run.
3. On **Users & audit**, create a nurse and a clinician.
4. Sign in as the nurse to screen a patient, then as the clinician to review the case.

Use only sample or properly anonymised X-rays (PNG or JPG, at least 256 × 256 pixels, up to 15 MB).

## Who can do what

| | Nurse | Clinician | Admin |
|---|:---:|:---:|:---:|
| Screen patients, give results, follow up | ✓ | ✓ | |
| Review and sign off cases | | ✓ | |
| View the clinic dashboard | ✓ | ✓ | ✓ |
| Export case data, send to patient records system (EMR) | | ✓ | ✓ |
| Manage users, delete cases, read the audit log | | | ✓ |

## Adding a trained model

Put one of these in `models/`. Both are DenseNet-121 with eight outputs, in the order of the findings listed above.

| File | Heatmap | Also install |
|---|---|---|
| `diagnosa_densenet121.pt` (PyTorch state dict) | Grad-CAM | `torch torchvision` |
| `diagnosa_densenet121.onnx` | Occlusion map | Nothing |

The `.pt` file is used if both are present and PyTorch is installed. To convert `.pt` to ONNX, run `py scripts/export_onnx.py` (needs `torch`, `torchvision` and `onnx`).

## Settings

Set these as environment variables or Streamlit secrets. All are optional.

| Name | Default | Purpose |
|---|---|---|
| `DIAGNOSA_ADMIN_PASSWORD` | Random | Admin password on first run |
| `DIAGNOSA_ALLOW_DEMO` | `1` | Set to `0` to refuse simulated results |
| `DIAGNOSA_FERNET_KEY` | Created in `data/` | Encryption key for X-rays, folder numbers and cellphone numbers |
| `DIAGNOSA_DATA` | `data` | Where the database and images are stored |
| `DIAGNOSA_MODELS` | `models` | Where model files are stored |
| `DIAGNOSA_EMR_URL` | Off | EMR address that receives FHIR-style reports |
| `DIAGNOSA_EMR_TOKEN` | None | Access token for the EMR |

## Protecting patient data

- **Never commit or share `data/`.** It holds the database, X-rays and, by default, the key that unlocks them. Keep it out of synced folders such as OneDrive.
- **Back up the encryption key separately.** Without it, encrypted data can't be recovered.
- **The database is only partly encrypted.** Age, HIV status, symptoms and clinical notes are stored as plain text, so protect the computer and disk too.

## Project files

| Path | What it is |
|---|---|
| `main.py` | The app |
| `patient_text.py` | Everything patients read, in every language |
| `tests/test_main.py` | Tests |
| `scripts/export_onnx.py` | Model converter |
| `app/`, `tests/test_api.py` | Earlier version, no longer used |

Run the tests with:

```powershell
py -m pytest tests/test_main.py
```

### Improving a translation

Edit `patient_text.py` and leave placeholders such as `{date}` unchanged. Once a fluent speaker and a clinician have approved every line, set that language to `True` in `VERIFIED`. Until then, the app shows English alongside it.

## Before use with real patients

- [ ] Train the model and validate it on South African patients, including by age, sex and HIV status
- [ ] Have clinicians approve the triage rules, which are not validated
- [ ] Have all translations checked, and add the remaining official languages
- [ ] Get ethics approval and SAHPRA registration
- [ ] Complete a POPIA review, including consent for under-18s and record-keeping periods
- [ ] Set up secure hosting (TLS), backups and separate key storage
