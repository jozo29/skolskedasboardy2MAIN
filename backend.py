import datetime
import hmac
import io
import json
import os
import re
import time
import uuid
import xml.etree.ElementTree as ET
from typing import Optional

import requests
import uvicorn
from dotenv import load_dotenv
from edupage_api import Edupage
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image
from starlette.middleware.sessions import SessionMiddleware

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")
SLIDES_DIR = os.path.join(STATIC_DIR, "slides")
DATA_FILE = os.path.join(BASE_DIR, "slides_data.json")

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp"}
ALLOWED_ACCENTS = {"purple", "cyan", "orange", "green", "red"}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
DEFAULT_DATA = {
    "interval": 8,
    "slides": []
}

DANGEROUS_PATTERN = re.compile(
    r"(<\s*script|</\s*script|javascript\s*:|on\w+\s*=|<\s*iframe|<\s*object|<\s*embed)",
    re.IGNORECASE
)

DNI_V_TYZDNI = [
    "Pondelok",
    "Utorok",
    "Streda",
    "Štvrtok",
    "Piatok",
    "Sobota",
    "Nedeľa",
]

# Presné časy konca jednotlivých hodín podľa školského zvonenia (uprav podľa školy)
KONIEC_HODIN = {
    1: datetime.time(8, 45),
    2: datetime.time(9, 35),
    3: datetime.time(10, 30),
    4: datetime.time(11, 35),
    5: datetime.time(12, 30),
    6: datetime.time(13, 25),
    7: datetime.time(14, 15),
}

# Slovenský kalendár menín (mesiac, deň) -> mená
MENINY_SK = {
    (1, 1): "Nový rok",
    (1, 2): "Alexandra, Karina",
    (1, 3): "Daniela",
    (1, 4): "Drahoslav",
    (1, 5): "Andrea",
    (1, 6): "Antónia",
    (1, 7): "Bohuslava",
    (1, 8): "Severín",
    (1, 9): "Alexej",
    (1, 10): "Dáša",
    (1, 11): "Malvína",
    (1, 12): "Ernest",
    (1, 13): "Rastislav",
    (1, 14): "Radovan",
    (1, 15): "Dobroslav",
    (1, 16): "Kristína",
    (1, 17): "Nataša",
    (1, 18): "Bohdana",
    (1, 19): "Drahomíra, Mário",
    (1, 20): "Dalibor",
    (1, 21): "Vincent",
    (1, 22): "Zora",
    (1, 23): "Miloš",
    (1, 24): "Timotej",
    (1, 25): "Gejza",
    (1, 26): "Tamara",
    (1, 27): "Bohuš",
    (1, 28): "Alfonz",
    (1, 29): "Gašpar",
    (1, 30): "Ema",
    (1, 31): "Emil",
    (2, 1): "Tatiana",
    (2, 2): "Erik, Erika",
    (2, 3): "Blažej",
    (2, 4): "Veronika",
    (2, 5): "Agáta",
    (2, 6): "Dorota",
    (2, 7): "Vanda",
    (2, 8): "Zoja",
    (2, 9): "Zdenko",
    (2, 10): "Gabriela",
    (2, 11): "Dezider",
    (2, 12): "Perla",
    (2, 13): "Arpád",
    (2, 14): "Valentín",
    (2, 15): "Pravoslav",
    (2, 16): "Ida, Liana",
    (2, 17): "Miloslava",
    (2, 18): "Jaromír",
    (2, 19): "Vlasta",
    (2, 20): "Lívia",
    (2, 21): "Eleonóra",
    (2, 22): "Etela",
    (2, 23): "Roman, Romana",
    (2, 24): "Matej",
    (2, 25): "Frederik, Frederika",
    (2, 26): "Viktor",
    (2, 27): "Alexander",
    (2, 28): "Zlatica",
    (2, 29): "Radomír",
    (3, 1): "Albín",
    (3, 2): "Anežka",
    (3, 3): "Bohumil, Bohumila",
    (3, 4): "Kazimír",
    (3, 5): "Fridrich",
    (3, 6): "Radoslav, Radoslava",
    (3, 7): "Tomáš",
    (3, 8): "Alan, Alana",
    (3, 9): "Františka",
    (3, 10): "Branislav, Bruno",
    (3, 11): "Angela, Angelika",
    (3, 12): "Gregor",
    (3, 13): "Vlastimil",
    (3, 14): "Matilda",
    (3, 15): "Svetlana",
    (3, 16): "Boleslav",
    (3, 17): "Ľubica",
    (3, 18): "Eduard",
    (3, 19): "Jozef",
    (3, 20): "Víťazoslav, Klaudius",
    (3, 21): "Blahoslav",
    (3, 22): "Beňadik",
    (3, 23): "Adrián",
    (3, 24): "Gabriel",
    (3, 25): "Marián",
    (3, 26): "Emanuel",
    (3, 27): "Alena",
    (3, 28): "Soňa",
    (3, 29): "Miroslav",
    (3, 30): "Vieroslava",
    (3, 31): "Benjamín",
    (4, 1): "Hugo",
    (4, 2): "Zita",
    (4, 3): "Richard",
    (4, 4): "Izidor",
    (4, 5): "Miroslava",
    (4, 6): "Irena",
    (4, 7): "Zoltán",
    (4, 8): "Albert",
    (4, 9): "Milena",
    (4, 10): "Igor",
    (4, 11): "Július",
    (4, 12): "Estera",
    (4, 13): "Aleš",
    (4, 14): "Justína",
    (4, 15): "Fedor",
    (4, 16): "Dana, Danica",
    (4, 17): "Rudolf",
    (4, 18): "Valér",
    (4, 19): "Jela",
    (4, 20): "Marcel",
    (4, 21): "Ervín",
    (4, 22): "Slavomír",
    (4, 23): "Vojtech",
    (4, 24): "Juraj",
    (4, 25): "Marek",
    (4, 26): "Jaroslava",
    (4, 27): "Jaroslav",
    (4, 28): "Jarmila",
    (4, 29): "Lea",
    (4, 30): "Anastázia",
    (5, 1): "Žigmund",
    (5, 2): "Galina",
    (5, 3): "Florián",
    (5, 4): "Lesia, Lesana",
    (5, 5): "Hermína",
    (5, 6): "Monika",
    (5, 7): "Ingrida",
    (5, 8): "Roland",
    (5, 9): "Viktória",
    (5, 10): "Blažena",
    (5, 11): "Pankrác",
    (5, 12): "Servác",
    (5, 13): "Bonifác",
    (5, 14): "Žofia",
    (5, 15): "Svetozár",
    (5, 16): "Polykarp",
    (5, 17): "Miroslav",
    (5, 18): "Viola",
    (5, 19): "Gertrúda",
    (5, 20): "Bernard",
    (5, 21): "Zina",
    (5, 22): "Júlia, Juliana",
    (5, 23): "Želmíra",
    (5, 24): "Ela",
    (5, 25): "Urban",
    (5, 26): "Dušan",
    (5, 27): "Iveta",
    (5, 28): "Viliam",
    (5, 29): "Vilma",
    (5, 30): "Ferdinand",
    (5, 31): "Petronela, Petrana",
    (6, 1): "Žaneta",
    (6, 2): "Xénia",
    (6, 3): "Karolína",
    (6, 4): "Lenka",
    (6, 5): "Laura",
    (6, 6): "Norbert",
    (6, 7): "Róbert",
    (6, 8): "Medard",
    (6, 9): "Stanislava",
    (6, 10): "Margaréta",
    (6, 11): "Barnabáš",
    (6, 12): "Zlatko",
    (6, 13): "Antón",
    (6, 14): "Vasil",
    (6, 15): "Vít",
    (6, 16): "Blanka",
    (6, 17): "Adolf",
    (6, 18): "Vratislav",
    (6, 19): "Alojz",
    (6, 20): "Elena, Helena",
    (6, 21): "Alojzia",
    (6, 22): "Paulína",
    (6, 23): "Sidónia",
    (6, 24): "Adrián",
    (6, 25): "Gabriel, Gabriela",
    (6, 26): "Ivan",
    (6, 27): "Ladislav, Ladislava",
    (6, 28): "Beáta",
    (6, 29): "Peter, Pavol, Petra",
    (6, 30): "Melánia",
    (7, 1): "Diana",
    (7, 2): "Berta",
    (7, 3): "Miloslav",
    (7, 4): "Prokop",
    (7, 5): "Cyril, Metod",
    (7, 6): "Patrik, Patrícia",
    (7, 7): "Oliver",
    (7, 8): "Ivan",
    (7, 9): "Lujza",
    (7, 10): "Amália",
    (7, 11): "Milota",
    (7, 12): "Nina",
    (7, 13): "Margita",
    (7, 14): "Kamil",
    (7, 15): "Henrich",
    (7, 16): "Drahomír",
    (7, 17): "Bohuslav",
    (7, 18): "Kamila",
    (7, 19): "Dušana",
    (7, 20): "Iľja, Eliáš",
    (7, 21): "Daniel",
    (7, 22): "Magdaléna",
    (7, 23): "Oľga",
    (7, 24): "Vladimír",
    (7, 25): "Jakub",
    (7, 26): "Anna, Hana",
    (7, 27): "Božena",
    (7, 28): "Krištof",
    (7, 29): "Marta",
    (7, 30): "Libuša",
    (7, 31): "Ignác",
    (8, 1): "Božidara",
    (8, 2): "Gustáv",
    (8, 3): "Jerguš",
    (8, 4): "Dominik, Dominika",
    (8, 5): "Hortenzia",
    (8, 6): "Jozefína",
    (8, 7): "Štefánia",
    (8, 8): "Oskár",
    (8, 9): "Ľubomíra",
    (8, 10): "Vavrinec",
    (8, 11): "Zuzana",
    (8, 12): "Darina",
    (8, 13): "Ľubomír",
    (8, 14): "Mojmír",
    (8, 15): "Marcela",
    (8, 16): "Leonard",
    (8, 17): "Milica",
    (8, 18): "Elena, Helena",
    (8, 19): "Lýdia",
    (8, 20): "Anabela",
    (8, 21): "Jana",
    (8, 22): "Tichomír",
    (8, 23): "Filip",
    (8, 24): "Bartolomej",
    (8, 25): "Ľudovít",
    (8, 26): "Samuel",
    (8, 27): "Silvia",
    (8, 28): "Augustín",
    (8, 29): "Nikola, Nikolaj",
    (8, 30): "Ružena",
    (8, 31): "Nora",
    (9, 1): "Drahoslava",
    (9, 2): "Linda",
    (9, 3): "Belo",
    (9, 4): "Rozália",
    (9, 5): "Regína",
    (9, 6): "Alica",
    (9, 7): "Marianna",
    (9, 8): "Miriama",
    (9, 9): "Generosa",
    (9, 10): "Soňa",
    (9, 11): "Viera",
    (9, 12): "Branislav",
    (9, 13): "Oleg",
    (9, 14): "Valerín",
    (9, 15): "Jarmila",
    (9, 16): "Sebastián",
    (9, 17): "Barbara",
    (9, 18): "Róbert",
    (9, 19): "Konštantín",
    (9, 20): "Ľuboslav, Ľuboslava",
    (9, 21): "Matúš",
    (9, 22): "Móric",
    (9, 23): "Zdenka",
    (9, 24): "Ľuboš, Ľubor",
    (9, 25): "Vladislav",
    (9, 26): "Edita",
    (9, 27): "Cyprián",
    (9, 28): "Václav",
    (9, 29): "Michal, Michaela",
    (9, 30): "Jarolím",
    (10, 1): "Arnold",
    (10, 2): "Levoslav",
    (10, 3): "Stela",
    (10, 4): "František",
    (10, 5): "Viera",
    (10, 6): "Natália",
    (10, 7): "Eliška",
    (10, 8): "Brigita",
    (10, 9): "Dionýz",
    (10, 10): "Slavomíra",
    (10, 11): "Valentína",
    (10, 12): "Maximilián",
    (10, 13): "Koloman",
    (10, 14): "Boris",
    (10, 15): "Terézia",
    (10, 16): "Vladimíra",
    (10, 17): "Hedviga",
    (10, 18): "Lukáš",
    (10, 19): "Kristián",
    (10, 20): "Vendelín",
    (10, 21): "Uršuľa",
    (10, 22): "Sergej",
    (10, 23): "Alojzia",
    (10, 24): "Kvetoslava",
    (10, 25): "Aurel",
    (10, 26): "Demeter",
    (10, 27): "Sabína",
    (10, 28): "Dobromila",
    (10, 29): "Klára",
    (10, 30): "Šimon, Simona",
    (10, 31): "Aurélia",
    (11, 1): "Denis, Denisa",
    (11, 2): "—",
    (11, 3): "Hubert",
    (11, 4): "Karol",
    (11, 5): "Imrich",
    (11, 6): "Renáta",
    (11, 7): "René",
    (11, 8): "Bohumír",
    (11, 9): "Teodor",
    (11, 10): "Tibor",
    (11, 11): "Martin",
    (11, 12): "Svätopluk",
    (11, 13): "Stanislav",
    (11, 14): "Irma",
    (11, 15): "Leopold",
    (11, 16): "Agnesa",
    (11, 17): "Klaudia",
    (11, 18): "Eugen",
    (11, 19): "Alžbeta",
    (11, 20): "Félix",
    (11, 21): "Elvíra",
    (11, 22): "Cecília",
    (11, 23): "Klement",
    (11, 24): "Emília",
    (11, 25): "Katarína",
    (11, 26): "Kornel",
    (11, 27): "Milan",
    (11, 28): "Henrieta",
    (11, 29): "Vratko",
    (11, 30): "Ondrej, Andrej",
    (12, 1): "Edmund",
    (12, 2): "Bibiána",
    (12, 3): "Oldrich",
    (12, 4): "Barbora",
    (12, 5): "Oto",
    (12, 6): "Mikuláš",
    (12, 7): "Ambróz",
    (12, 8): "Marína",
    (12, 9): "Izabela",
    (12, 10): "Radúz",
    (12, 11): "Hilda",
    (12, 12): "Otília",
    (12, 13): "Lucia",
    (12, 14): "Branislava, Bronislava",
    (12, 15): "Ivica",
    (12, 16): "Albína",
    (12, 17): "Kornélia",
    (12, 18): "Sláva",
    (12, 19): "Judita",
    (12, 20): "Dagmara",
    (12, 21): "Bohdan",
    (12, 22): "Adela",
    (12, 23): "Nadežda",
    (12, 24): "Adam, Eva",
    (12, 25): "—",
    (12, 26): "Štefan",
    (12, 27): "Filoména",
    (12, 28): "Ivana, Ivona",
    (12, 29): "Milada",
    (12, 30): "Dávid",
    (12, 31): "Silvester",
}

os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(SLIDES_DIR, exist_ok=True)

SECRET_KEY = os.environ.get("SECRET_KEY", "").strip() or "zmen-tento-tajny-kluc-na-nieco-nahodne-12345"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "").strip()

app = FastAPI(title="Školská tabuľa & EduPage / Strava backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    https_only=False,
    same_site="lax",
    max_age=60 * 60 * 24 * 7,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def template_url_for(name: str, **path_params) -> str:
    """Pomocník kompatibilný so štýlom url_for('static', filename=...) zo starého Flask kódu."""
    if name == "static" and "filename" in path_params:
        rel = str(path_params["filename"]).lstrip("/")
        return f"/static/{rel}"
    route_map = {
        "index": "/",
        "api_slides": "/api/slides",
        "admin": "/admin",
        "admin_login": "/admin/login",
        "admin_logout": "/admin/logout",
    }
    if name in route_map:
        return route_map[name]
    try:
        return str(app.url_path_for(name, **path_params))
    except Exception:
        return "/"


templates.env.globals["url_for"] = template_url_for

# Pamäť (cache) — obnovuje sa každú minútu (60 s)
suplovanie_cache = {
    "cas": 0.0,
    "den_datum": "",
    "cielovy_datum": None,
    "suplovanie": []
}

jedalnicek_cache = {
    "cas": 0.0,
    "data": {"den_datum": "", "datum": "", "polozky": []}
}

info_cache = {
    "cas": 0.0,
    "data": {"meniny": "", "teplota": None, "lokalita": ""}
}


# --- Pomocné funkcie pre bezpečnosť a slajdy ---

def has_xss_payload(value: Optional[str]) -> bool:
    if not value:
        return False
    return bool(DANGEROUS_PATTERN.search(value))


def sanitize_plain_text(value: Optional[str], fallback: str = "") -> str:
    cleaned = str(value or "").strip()
    if has_xss_payload(cleaned):
        return fallback
    return cleaned


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "")
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned or "upload"


def normalize_slide(raw) -> Optional[dict]:
    if not isinstance(raw, dict):
        return None

    slide_type = raw.get("type", "image")
    slide_id = str(raw.get("id") or uuid.uuid4().hex[:8])
    default_title = "Oznam" if slide_type == "text" else "Položka"
    title = sanitize_plain_text(raw.get("title"), default_title) or default_title
    enabled = bool(raw.get("enabled", True))

    if slide_type == "text":
        text = sanitize_plain_text(raw.get("text"), "")
        if not text:
            return None
        accent = raw.get("accent", "purple")
        if accent not in ALLOWED_ACCENTS:
            accent = "purple"
        return {
            "id": slide_id,
            "type": "text",
            "title": title or "Oznam",
            "text": text,
            "accent": accent,
            "enabled": enabled
        }

    filename = os.path.basename(str(raw.get("file") or ""))
    url = raw.get("url")
    if isinstance(url, str) and has_xss_payload(url):
        url = None
    if filename and not url:
        url = f"/static/slides/{filename}"

    if not url:
        return None

    return {
        "id": slide_id,
        "type": "pdf" if slide_type == "pdf" else "image",
        "title": title or filename,
        "url": url,
        "file": filename,
        "enabled": enabled
    }


def load_data() -> dict:
    if not os.path.exists(DATA_FILE):
        save_data(DEFAULT_DATA)
        return {"interval": 8, "slides": []}

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return {"interval": 8, "slides": []}

    if not isinstance(raw, dict):
        return {"interval": 8, "slides": []}

    try:
        interval = int(raw.get("interval", 8))
    except (TypeError, ValueError):
        interval = 8
    if interval < 2 or interval > 300:
        interval = 8

    raw_slides = raw.get("slides", [])
    slides = []
    if isinstance(raw_slides, list):
        for item in raw_slides:
            clean = normalize_slide(item)
            if clean:
                slides.append(clean)

    return {"interval": interval, "slides": slides}


def save_data(data: dict) -> None:
    payload = {
        "interval": int(data.get("interval", 8)),
        "slides": data.get("slides", [])
    }
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def process_image_bytes(raw_bytes: bytes, title: str, ext: str) -> dict:
    slide_id = uuid.uuid4().hex[:8]
    out_name = f"{slide_id}.png"
    out_path = os.path.join(SLIDES_DIR, out_name)

    with Image.open(io.BytesIO(raw_bytes)) as img:
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (11, 17, 32, 255))
            final_img = Image.alpha_composite(bg, rgba).convert("RGB")
        else:
            final_img = img.convert("RGB")

        max_w, max_h = 1920, 1080
        if final_img.width > max_w or final_img.height > max_h:
            final_img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)

        final_img.save(out_path, "PNG", optimize=True)

    return {
        "id": slide_id,
        "type": "image",
        "source_ext": ext,
        "title": title,
        "url": f"/static/slides/{out_name}",
        "file": out_name,
        "enabled": True
    }


def process_pdf_bytes(raw_bytes: bytes, title: str, original_name: str) -> dict:
    slide_id = uuid.uuid4().hex[:8]
    out_name = f"{slide_id}.pdf"
    out_path = os.path.join(SLIDES_DIR, out_name)

    with open(out_path, "wb") as f_out:
        f_out.write(raw_bytes)

    label = title or os.path.splitext(original_name)[0]
    return {
        "id": slide_id,
        "type": "pdf",
        "title": label,
        "url": f"/static/slides/{out_name}",
        "file": out_name,
        "enabled": True
    }


def remove_slide_file(slide: dict) -> None:
    fname = slide.get("file")
    if not fname:
        return
    target = os.path.join(SLIDES_DIR, os.path.basename(fname))
    if os.path.exists(target):
        try:
            os.remove(target)
        except OSError:
            pass


def is_admin(request: Request) -> bool:
    return bool(request.session.get("is_admin"))


# --- Pomocné funkcie pre suplovanie, jedálniček, meniny a teplotu ---

def vytiahni_cislo_hodiny(hodina):
    """Získa najvyššie číslo hodiny (napr. z '1,6.' alebo 3 vráti 6 alebo 3)."""
    if isinstance(hodina, int):
        return hodina
    if not hodina:
        return None
    cisla = [
        int(cast.strip().rstrip("."))
        for cast in str(hodina).split(",")
        if cast.strip().rstrip(".").isdigit()
    ]
    return max(cisla) if cisla else None


def filtruj_podla_casu(polozky, cielovy_datum):
    """Ak ide o dnešný deň, skryje zmeny hodín, ktoré už skončili."""
    dnes = datetime.date.today()
    if cielovy_datum != dnes:
        return polozky

    teraz_cas = datetime.datetime.now().time()
    filtrovane = []

    for polozka in polozky:
        cislo_hod = vytiahni_cislo_hodiny(polozka.get("hodina"))
        koniec = KONIEC_HODIN.get(cislo_hod)
        if koniec is not None and teraz_cas > koniec:
            continue
        filtrovane.append(polozka)

    return filtrovane


def ziskaj_meniny_na_datum(den_datum: datetime.date) -> str:
    """Vráti slovenské mená na zadaný dátum."""
    return MENINY_SK.get((den_datum.month, den_datum.day), "—")


def ziskaj_teplotu() -> Optional[float]:
    """Načíta aktuálnu teplotu v °C z Open-Meteo (predvolene Babindol, okolie Nitry)."""
    lat = os.getenv("WEATHER_LAT", "48.2736").strip()
    lon = os.getenv("WEATHER_LON", "18.1494").strip()
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}&current=temperature_2m&timezone=Europe%2FBratislava"
    )
    try:
        resp = requests.get(url, timeout=6)
        resp.raise_for_status()
        payload = resp.json()
        teplota = payload.get("current", {}).get("temperature_2m")
        if teplota is not None:
            return round(float(teplota), 1)
    except Exception:
        pass
    return None


# --- Middleware pre bezpečnostné hlavičky ---

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'self';"
    )
    return response


# --- Endpointy pre slajdy a administráciu ---

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html", {})


@app.get("/api/slides")
def api_slides():
    data = load_data()
    active = [s for s in data["slides"] if s.get("enabled", True)]
    return JSONResponse({
        "interval": data["interval"],
        "slides": active
    })


@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_get(request: Request):
    return templates.TemplateResponse(request, "login.html", {"error": None})


@app.post("/admin/login", response_class=HTMLResponse)
async def admin_login_post(request: Request, password: str = Form(default="")):
    entered_password = password or ""
    if ADMIN_PASSWORD and hmac.compare_digest(entered_password, ADMIN_PASSWORD):
        request.session["is_admin"] = True
        return RedirectResponse(url="/admin", status_code=303)

    error = (
        "Zlé heslo, skús znova."
        if ADMIN_PASSWORD
        else "Chýba ADMIN_PASSWORD v súbore .env."
    )
    return templates.TemplateResponse(request, "login.html", {"error": error})


@app.post("/admin/logout")
def admin_logout(request: Request):
    request.session.pop("is_admin", None)
    return RedirectResponse(url="/admin/login", status_code=303)


@app.get("/admin", response_class=HTMLResponse)
def admin_get(request: Request):
    if not is_admin(request):
        return RedirectResponse(url="/admin/login", status_code=303)

    data = load_data()
    return templates.TemplateResponse(
        request,
        "admin.html",
        {"slides": data["slides"], "interval": data["interval"], "error": None}
    )


@app.post("/admin", response_class=HTMLResponse)
async def admin_post(
    request: Request,
    action: str = Form(default=""),
    title: str = Form(default=""),
    text_body: str = Form(default=""),
    accent: str = Form(default="purple"),
    interval: Optional[str] = Form(default=None),
    index: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
):
    if not is_admin(request):
        return RedirectResponse(url="/admin/login", status_code=303)

    data = load_data()

    if action == "add_text":
        raw_title = (title or "").strip() or "Oznam"
        raw_text = (text_body or "").strip()
        chosen_accent = accent if accent in ALLOWED_ACCENTS else "purple"

        if has_xss_payload(raw_title) or has_xss_payload(raw_text):
            return templates.TemplateResponse(
                request,
                "admin.html",
                {
                    "slides": data["slides"],
                    "interval": data["interval"],
                    "error": "Nepovolený obsah (skripty/tagy nie sú povolené)."
                }
            )

        if raw_text:
            data["slides"].append({
                "id": uuid.uuid4().hex[:8],
                "type": "text",
                "title": raw_title,
                "text": raw_text,
                "accent": chosen_accent,
                "enabled": True
            })
            save_data(data)

    elif action == "upload":
        raw_title = (title or "").strip()
        if has_xss_payload(raw_title):
            return templates.TemplateResponse(
                request,
                "admin.html",
                {
                    "slides": data["slides"],
                    "interval": data["interval"],
                    "error": "Nepovolený názov položky."
                }
            )

        if file and file.filename and allowed_file(file.filename):
            safe_name = sanitize_filename(file.filename)
            ext = safe_name.rsplit(".", 1)[1].lower()
            raw_bytes = await file.read()

            if len(raw_bytes) > MAX_UPLOAD_BYTES:
                return templates.TemplateResponse(
                    request,
                    "admin.html",
                    {
                        "slides": data["slides"],
                        "interval": data["interval"],
                        "error": "Súbor je príliš veľký (maximum je 25 MB)."
                    }
                )

            if ext == "pdf":
                slide = process_pdf_bytes(raw_bytes, raw_title, safe_name)
            else:
                label = raw_title or os.path.splitext(safe_name)[0]
                slide = process_image_bytes(raw_bytes, label, ext)

            data["slides"].append(slide)
            save_data(data)

    elif action == "settings":
        try:
            sec = int(interval if interval is not None else 8)
            if 2 <= sec <= 300:
                data["interval"] = sec
                save_data(data)
        except (TypeError, ValueError):
            pass

    elif action == "toggle":
        try:
            idx = int(index if index is not None else -1)
            if 0 <= idx < len(data["slides"]):
                data["slides"][idx]["enabled"] = not data["slides"][idx].get("enabled", True)
                save_data(data)
        except (TypeError, ValueError):
            pass

    elif action == "move_up":
        try:
            idx = int(index if index is not None else -1)
            if 1 <= idx < len(data["slides"]):
                data["slides"][idx - 1], data["slides"][idx] = data["slides"][idx], data["slides"][idx - 1]
                save_data(data)
        except (TypeError, ValueError):
            pass

    elif action == "move_down":
        try:
            idx = int(index if index is not None else -1)
            if 0 <= idx < len(data["slides"]) - 1:
                data["slides"][idx + 1], data["slides"][idx] = data["slides"][idx], data["slides"][idx + 1]
                save_data(data)
        except (TypeError, ValueError):
            pass

    elif action == "delete":
        try:
            idx = int(index if index is not None else -1)
            if 0 <= idx < len(data["slides"]):
                removed = data["slides"].pop(idx)
                remove_slide_file(removed)
                save_data(data)
        except (TypeError, ValueError):
            pass

    return RedirectResponse(url="/admin", status_code=303)


# --- Endpointy pre suplovanie, jedálniček a info lištu ---

@app.get("/api/info")
def ziskaj_info():
    """Vráti aktuálne meniny a teplotu (obnovované každých 60 sekúnd)."""
    teraz = time.time()
    dnes = datetime.date.today()
    meniny = ziskaj_meniny_na_datum(dnes)
    lokalita = os.getenv("WEATHER_CITY", "Babindol").strip()

    if teraz - info_cache["cas"] < 60 and info_cache["cas"] != 0:
        cached = dict(info_cache["data"])
        cached["meniny"] = meniny
        return cached

    teplota = ziskaj_teplotu()
    if teplota is None and info_cache["data"].get("teplota") is not None:
        teplota = info_cache["data"]["teplota"]

    vysledok = {
        "meniny": meniny,
        "teplota": teplota,
        "lokalita": lokalita,
    }
    info_cache["cas"] = teraz
    info_cache["data"] = vysledok
    return vysledok


@app.get("/api/suplovanie")
def ziskaj_suplovanie():
    teraz = time.time()

    dnes = datetime.date.today()
    dni_do_pondellka = (0 - dnes.weekday()) % 7
    if dni_do_pondellka == 0:
        dni_do_pondellka = 7
    cielovy_datum = dnes + datetime.timedelta(days=dni_do_pondellka)

    # Obnovuje sa každých 60 sekúnd (1 minúta)
    if teraz - suplovanie_cache["cas"] < 60 and suplovanie_cache["cas"] != 0:
        return {
            "den_datum": suplovanie_cache["den_datum"],
            "suplovanie": filtruj_podla_casu(
                suplovanie_cache["suplovanie"],
                suplovanie_cache["cielovy_datum"]
            )
        }

    username = os.getenv("EDUPAGE_USERNAME")
    password = os.getenv("EDUPAGE_PASSWORD")
    subdomain = os.getenv("EDUPAGE_SUBDOMAIN")

    edupage = Edupage()
    edupage.login(username, password, subdomain)

    zmeny = edupage.get_timetable_changes(cielovy_datum)

    den_datum = f"{DNI_V_TYZDNI[cielovy_datum.weekday()]} {cielovy_datum.strftime('%d-%m-%Y')}"

    vysledok = []
    if zmeny:
        for zmena in zmeny:
            vysledok.append({
                "trieda": zmena.change_class,
                "hodina": zmena.lesson_n,
                "popis": zmena.title
            })

    suplovanie_cache["cas"] = teraz
    suplovanie_cache["den_datum"] = den_datum
    suplovanie_cache["cielovy_datum"] = cielovy_datum
    suplovanie_cache["suplovanie"] = vysledok
    return {
        "den_datum": den_datum,
        "suplovanie": filtruj_podla_casu(vysledok, cielovy_datum)
    }


@app.get("/api/jedalnicek")
def ziskaj_jedalnicek():
    teraz = time.time()

    # Ak sú dáta mladšie ako 600 sekúnd (10 minút), vráť ich z pamäte
    if teraz - jedalnicek_cache["cas"] < 600 and jedalnicek_cache["cas"] != 0:
        return jedalnicek_cache["data"]

    cislo = os.getenv("STRAVA_CISLO_JEDALNE", "9739").strip()
    url = f"https://www.strava.cz/strava5/Jidelnicky/XML?zarizeni={cislo}"

    resp = requests.get(url, timeout=10)
    resp.encoding = "utf-8"
    root = ET.fromstring(resp.text)

    dnes_str = datetime.date.today().strftime("%d-%m-%Y")
    vybrany_den = None

    # Najprv skús nájsť dnešný dátum, inak vezmi prvý dostupný deň v XML (napr. pondelok)
    for den in root.findall("den"):
        if den.attrib.get("datum", "").strip() == dnes_str:
            vybrany_den = den
            break

    if vybrany_den is None:
        vybrany_den = root.find("den")

    datum_text = vybrany_den.attrib.get("datum", "").strip() if vybrany_den is not None else ""
    den_datum = datum_text
    try:
        parsed_datum = datetime.datetime.strptime(datum_text, "%d-%m-%Y").date()
        den_datum = f"{DNI_V_TYZDNI[parsed_datum.weekday()]} {datum_text}"
    except ValueError:
        pass

    polozky = []

    if vybrany_den is not None:
        for jidlo in vybrany_den.findall("jidlo"):
            druh = jidlo.attrib.get("druh", "").strip()
            nazev = jidlo.attrib.get("nazev", "").strip()

            # Zobrazíme základnú Desiatu a Obed 1 (pričom Obed 1 sa zobrazí ako Obed)
            if druh in ("Desiata", "Obed 1"):
                zobrazovany_druh = "Obed" if druh == "Obed 1" else druh
                polozky.append({
                    "druh": zobrazovany_druh,
                    "nazev": nazev
                })

    vysledok = {
        "den_datum": den_datum,
        "datum": datum_text,
        "polozky": polozky
    }

    jedalnicek_cache["cas"] = teraz
    jedalnicek_cache["data"] = vysledok
    return vysledok


if __name__ == "__main__":
    uvicorn.run("backend:app", host="0.0.0.0", port=8000, reload=True)