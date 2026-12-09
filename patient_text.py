"""Everything a PATIENT reads, in one place, so a translator can correct it without touching code.

Set VERIFIED[language] = True only after a fluent speaker (ideally a health translator) and a
clinician have approved every line. Until then the app prints the English next to it.
Placeholders in {braces} must stay exactly as they are.
"""

VERIFIED = {"English": True, "isiZulu": False, "isiXhosa": False, "Afrikaans": False, "Sesotho": False}
CONSENT_VERSION = "2026-12-a"

TEXT = {
    "English": {
        "title": "Your chest X-ray",
        "consent": "We would like to use a computer program to help look at your chest X-ray. A health worker "
                   "makes the decision, not the computer. The program is still being tested and can be wrong. "
                   "We keep your X-ray safe, without your name. You can say no. If you say no, you will get "
                   "the same care.",
        "waiting": "A health worker still needs to check your X-ray. Please wait. Tell the staff straight away "
                   "if you feel worse.",
        "checked": "A health worker checked your X-ray. A computer helped, but it did not decide.",
        "next": "What happens next",
        "clear": "Nothing on your X-ray today needs urgent care. An X-ray cannot show every illness. Come back "
                 "if you feel worse or do not get better.",
        "sputum": "You need a TB test. This does not mean you have TB. We will ask you to cough up some mucus "
                  "for the test. TB can be cured, and treatment is free at public clinics.",
        "return": "Please come back to the clinic so that we can check on you.",
        "doctor": "Please see a doctor today, before you go home.",
        "emergency": "You need emergency care now. Please stay with the staff. They will help you.",
        "come_back": "Come back on: {date}",
        "danger": "Get help straight away if:",
        "danger_list": ["it is hard to breathe", "you cough up blood", "you have bad chest pain",
                        "you are confused or very weak"],
        "call": "Call an ambulance: 10177, or 112 from a cellphone.",
        "meds": "Keep taking your medicine unless a health worker tells you to stop.",
        "rights": "You may ask questions, ask for someone who speaks your language, see your results, or "
                  "complain. This will not affect your care.",
        "reminder": "Hello. This is a reminder to visit the clinic on {date}. If you cannot come, please "
                    "contact the clinic for another date.",
    },
    "isiZulu": {
        "title": "I-X-ray yesifuba sakho",
        "consent": "Sicela ukusebenzisa uhlelo lwekhompyutha ukuze lusize ekubhekeni i-X-ray yesifuba sakho. "
                   "Isisebenzi sezempilo yisona esithatha isinqumo, hhayi ikhompyutha. Lolu hlelo lusahlolwa "
                   "futhi lungenza amaphutha. Sizoyigcina iphephile i-X-ray yakho, ngaphandle kwegama lakho. "
                   "Ungenqaba. Uma wenqaba, uzothola ukunakekelwa okufanayo.",
        "waiting": "Isisebenzi sezempilo kusafanele sihlole i-X-ray yakho. Sicela ulinde. Tshela abasebenzi "
                   "ngokushesha uma uzizwa uba kubi kakhulu.",
        "checked": "Isisebenzi sezempilo siyihlolile i-X-ray yakho. Ikhompyutha isizile, kodwa ayithathanga isinqumo.",
        "next": "Okuzokwenzeka manje",
        "clear": "Akukho lutho ku-X-ray yakho namuhla oludinga usizo oluphuthumayo. I-X-ray ayikwazi ukukhombisa "
                 "zonke izifo. Buya uma uzizwa uba kubi kakhulu noma ungabi ngcono.",
        "sputum": "Udinga ukuhlolelwa i-TB. Lokhu akusho ukuthi une-TB. Sizokucela ukuthi ukhwehlele ukhiphe "
                  "isikhwehlela ukuze sihlolwe. I-TB iyelapheka, futhi ukwelashwa kumahhala emitholampilo kahulumeni.",
        "return": "Sicela ubuyele emtholampilo ukuze sikuhlole.",
        "doctor": "Sicela ubonane nodokotela namuhla, ngaphambi kokuthi uye ekhaya.",
        "emergency": "Udinga usizo oluphuthumayo manje. Sicela uhlale nabasebenzi. Bazokusiza.",
        "come_back": "Buya ngomhla ka: {date}",
        "danger": "Thola usizo ngokushesha uma:",
        "danger_list": ["kunzima ukuphefumula", "ukhwehlela igazi", "unobuhlungu obukhulu esifubeni",
                        "udidekile noma ubuthakathaka kakhulu"],
        "call": "Shayela i-ambulensi: 10177, noma 112 ngeselula.",
        "meds": "Qhubeka uthathe umuthi wakho ngaphandle uma isisebenzi sezempilo sithi yeka.",
        "rights": "Ungabuza imibuzo, ucele umuntu okhuluma ulimi lwakho, ubone imiphumela yakho, noma ufake "
                  "isikhalazo. Lokhu ngeke kuthinte ukunakekelwa kwakho.",
        "reminder": "Sawubona. Lesi yisikhumbuzo sokuvakashela umtholampilo ngomhla ka {date}. Uma ungakwazi "
                    "ukuza, sicela uthinte umtholampilo ukuze uthole olunye usuku.",
    },
    "isiXhosa": {
        "title": "I-X-ray yesifuba sakho",
        "consent": "Sicela ukusebenzisa inkqubo yekhompyutha ukunceda ekujongeni i-X-ray yesifuba sakho. "
                   "Ngumsebenzi wezempilo owenza isigqibo, hayi ikhompyutha. Le nkqubo isavavanywa kwaye "
                   "ingenza iimpazamo. Siza kuyigcina ikhuselekile i-X-ray yakho, ngaphandle kwegama lakho. "
                   "Ungala. Ukuba uyala, uza kufumana ukhathalelo olufanayo.",
        "waiting": "Umsebenzi wezempilo kusafuneka ajonge i-X-ray yakho. Nceda ulinde. Xelela abasebenzi "
                   "ngokukhawuleza ukuba uziva usiba mandundu.",
        "checked": "Umsebenzi wezempilo uyijongile i-X-ray yakho. Ikhompyutha incedile, kodwa ayisenzanga isigqibo.",
        "next": "Okuza kwenzeka ngoku",
        "clear": "Akukho nto kwi-X-ray yakho namhlanje efuna uncedo olungxamisekileyo. I-X-ray ayinakubonisa zonke "
                 "izifo. Buya ukuba uziva usiba mandundu okanye ungabi ngcono.",
        "sputum": "Kufuneka uvavanyelwe i-TB. Oku akuthethi ukuba une-TB. Siza kukucela ukhohlele ukhuphe "
                  "isikhohlela ukuze sivavanywe. I-TB iyanyangeka, kwaye unyango lusimahla kwiikliniki zikarhulumente.",
        "return": "Nceda ubuyele ekliniki ukuze sikujonge.",
        "doctor": "Nceda ubone ugqirha namhlanje, phambi kokuba ugoduke.",
        "emergency": "Ufuna uncedo olungxamisekileyo ngoku. Nceda uhlale nabasebenzi. Baza kukunceda.",
        "come_back": "Buya ngomhla we: {date}",
        "danger": "Fumana uncedo ngokukhawuleza ukuba:",
        "danger_list": ["kunzima ukuphefumla", "ukhohlela igazi", "uneentlungu ezinkulu esifubeni",
                        "ubhidekile okanye ubuthathaka kakhulu"],
        "call": "Tsalela umnxeba i-ambulensi: 10177, okanye 112 ngeselfowuni.",
        "meds": "Qhubeka uthatha amayeza akho ngaphandle kokuba umsebenzi wezempilo uthi yeka.",
        "rights": "Ungabuza imibuzo, ucele umntu othetha ulwimi lwakho, ubone iziphumo zakho, okanye ufake "
                  "isikhalazo. Oku akusayi kuchaphazela ukhathalelo lwakho.",
        "reminder": "Molo. Esi sisikhumbuzo sokutyelela ikliniki ngomhla we {date}. Ukuba awukwazi ukuza, nceda "
                    "uqhagamshelane nekliniki ufumane olunye usuku.",
    },
    "Afrikaans": {
        "title": "Jou bors-X-straal",
        "consent": "Ons wil graag 'n rekenaarprogram gebruik om te help om na jou bors-X-straal te kyk. 'n "
                   "Gesondheidswerker neem die besluit, nie die rekenaar nie. Die program word nog getoets en kan "
                   "verkeerd wees. Ons bewaar jou X-straal veilig, sonder jou naam. Jy mag nee sê. As jy nee sê, "
                   "kry jy dieselfde sorg.",
        "waiting": "'n Gesondheidswerker moet nog na jou X-straal kyk. Wag asseblief. Sê dadelik vir die personeel "
                   "as jy slegter voel.",
        "checked": "'n Gesondheidswerker het na jou X-straal gekyk. 'n Rekenaar het gehelp, maar dit het nie besluit nie.",
        "next": "Wat gebeur nou",
        "clear": "Niks op jou X-straal het vandag dringende sorg nodig nie. 'n X-straal kan nie elke siekte wys "
                 "nie. Kom terug as jy slegter voel of nie beter word nie.",
        "sputum": "Jy het 'n TB-toets nodig. Dit beteken nie jy het TB nie. Ons sal jou vra om slym op te hoes vir "
                  "die toets. TB kan genees word, en behandeling is gratis by openbare klinieke.",
        "return": "Kom asseblief terug na die kliniek sodat ons kan kyk hoe dit met jou gaan.",
        "doctor": "Sien asseblief vandag 'n dokter, voordat jy huis toe gaan.",
        "emergency": "Jy het nou noodsorg nodig. Bly asseblief by die personeel. Hulle sal jou help.",
        "come_back": "Kom terug op: {date}",
        "danger": "Kry dadelik hulp as:",
        "danger_list": ["dit moeilik is om asem te haal", "jy bloed ophoes", "jy erge borspyn het",
                        "jy verward of baie swak is"],
        "call": "Bel 'n ambulans: 10177, of 112 vanaf 'n selfoon.",
        "meds": "Hou aan om jou medisyne te gebruik, tensy 'n gesondheidswerker sê jy moet ophou.",
        "rights": "Jy mag vrae vra, iemand vra wat jou taal praat, jou uitslae sien, of kla. Dit sal nie jou sorg "
                  "beïnvloed nie.",
        "reminder": "Hallo. Dit is 'n herinnering om die kliniek te besoek op {date}. As jy nie kan kom nie, kontak "
                    "asseblief die kliniek vir 'n ander datum.",
    },
    "Sesotho": {
        "title": "X-ray ya sefuba sa hao",
        "consent": "Re kopa ho sebedisa lenaneo la khomphutha ho thusa ho sheba X-ray ya sefuba sa hao. Mosebeletsi "
                   "wa bophelo bo botle ke yena ya etsang qeto, eseng khomphutha. Lenaneo lena le ntse le lekwa mme "
                   "le ka etsa diphoso. Re tla boloka X-ray ya hao e bolokehile, ntle le lebitso la hao. O ka hana. "
                   "Haeba o hana, o tla fumana tlhokomelo e tshwanang.",
        "waiting": "Mosebeletsi wa bophelo bo botle o ntse a lokela ho sheba X-ray ya hao. Ka kopo ema. Bolella "
                   "basebetsi hanghang haeba o ikutlwa o mpefala.",
        "checked": "Mosebeletsi wa bophelo bo botle o shebile X-ray ya hao. Khomphutha e thusitse, empa ha e a etsa qeto.",
        "next": "Se tla etsahala jwale",
        "clear": "Ha ho letho ho X-ray ya hao kajeno le hlokang thuso ya potlako. X-ray e ke ke ya bontsha mafu "
                 "kaofela. Kgutla haeba o ikutlwa o mpefala kapa o sa fole.",
        "sputum": "O hloka teko ya TB. Sena ha se bolele hore o na le TB. Re tla o kopa ho kgohlela sekgohlela bakeng "
                  "sa teko. TB e ya phekoleha, mme kalafo ke mahala ditleliniking tsa mmuso.",
        "return": "Ka kopo kgutlela tleliniking hore re o hlahlobe.",
        "doctor": "Ka kopo bona ngaka kajeno, pele o ya hae.",
        "emergency": "O hloka thuso ya tshohanyetso hona jwale. Ka kopo dula le basebetsi. Ba tla o thusa.",
        "come_back": "Kgutla ka la: {date}",
        "danger": "Fumana thuso hanghang haeba:",
        "danger_list": ["ho le thata ho hema", "o kgohlela madi", "o na le bohloko bo boholo sefubeng",
                        "o ferekane kapa o fokola haholo"],
        "call": "Letsetsa ambulense: 10177, kapa 112 ka selefounu.",
        "meds": "Tswela pele ho nka meriana ya hao ntle le haeba mosebeletsi wa bophelo bo botle a re o emise.",
        "rights": "O ka botsa dipotso, wa kopa motho ya buang puo ya hao, wa bona diphetho tsa hao, kapa wa tletleba. "
                  "Sena se ke ke sa ama tlhokomelo ya hao.",
        "reminder": "Dumela. Sena ke kgopotso ya ho etela tleliniki ka la {date}. Haeba o sa kgone ho tla, ka kopo "
                    "ikopanye le tleliniki bakeng sa letsatsi le leng.",
    },
}
