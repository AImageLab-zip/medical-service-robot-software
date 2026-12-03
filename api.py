from insightface.app import FaceAnalysis
from cam_recognition import identify_from_image
from fetch_api_patient_data import execute_fetch_and_update
from text_recognition import execute_text_recognition
from fastapi import Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import RedirectResponse, JSONResponse
from starlette.middleware.sessions import SessionMiddleware
import hmac
import secrets
import asyncio
import numpy as np
from faster_whisper import WhisperModel
from local_db_builder import db_creation
from fastapi import UploadFile, File
from PIL import Image
import io
import os
from scheduler import scheduler, nightly_refresh
import time 
from dotenv import load_dotenv

load_dotenv()

global patient_id
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_FILE = os.path.join(
    BASE_DIR,
    "patient_data.db"
)

EMBEDDINGS_FILE = os.path.join(
    BASE_DIR,
    "db_local_embeddings",
    "db_embeddings.npz"
)

DB = np.load(EMBEDDINGS_FILE)
face_app = FaceAnalysis(
    name="buffalo_l",
    providers=["CPUExecutionProvider"]
)

TEMP_AUDIO_FILE = os.path.join(
    BASE_DIR,
    "temp_audio.webm"
)

face_app.prepare(
    ctx_id=0,
    det_size=(640, 640)
)
model = WhisperModel("base", device="cpu", compute_type="int8")


if not os.path.exists(DB_FILE):
    db_creation(DB_FILE)
else:
    print("Database già esistente, procedo con il riconoscimento del paziente ...")
    
patient_id = None


def reload_embeddings():
    global DB
    DB = np.load(EMBEDDINGS_FILE)
    print("Embeddings reloaded")

def nightly_job():
    nightly_refresh()
    reload_embeddings()
 
scheduler.add_job(
    nightly_job,
    trigger="cron",
    hour=2,
    minute=0
)
print("Nightly refresh scheduled at 02:00 Europe/Rome")
scheduler.start()
app = FastAPI()

# ─────────────────────────────────────────
# AUTENTICAZIONE
# ─────────────────────────────────────────
# Credenziali e chiave di sessione da variabili d'ambiente (file .env / docker compose).
APP_USERNAME = os.getenv("APP_USERNAME", "admin")
APP_PASSWORD = os.getenv("APP_PASSWORD")
SESSION_SECRET = os.getenv("SESSION_SECRET")
SESSION_HTTPS_ONLY = os.getenv("SESSION_HTTPS_ONLY", "false").lower() == "true"

if not APP_PASSWORD:
    raise RuntimeError("APP_PASSWORD non impostata: definiscila nell'ambiente o nel file .env")

if not SESSION_SECRET:
    # Senza una chiave fissa le sessioni vengono invalidate a ogni riavvio.
    SESSION_SECRET = secrets.token_urlsafe(32)
    print("ATTENZIONE: SESSION_SECRET non impostata, uso una chiave temporanea")

PUBLIC_PATHS = {"/login"}
PUBLIC_PREFIXES = ("/static/",)


@app.middleware("http")
async def require_login(request: Request, call_next):
    path = request.url.path
    if path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES):
        return await call_next(request)

    if not request.session.get("user"):
        if request.method == "GET":
            return RedirectResponse("/login", status_code=303)
        return JSONResponse({"detail": "Non autenticato"}, status_code=401)

    return await call_next(request)


# Aggiunto dopo il middleware di login così viene eseguito prima (request.session disponibile).
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="msr_session",
    max_age=60 * 60 * 12,
    same_site="lax",
    https_only=SESSION_HTTPS_ONLY,
)

print("API FILE LOADED")
STATIC_DIR = os.path.join(
    BASE_DIR,
    "static"
)

TEMPLATES_DIR = os.path.join(
    BASE_DIR,
    "templates"
)

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)

templates = Jinja2Templates(
    directory=TEMPLATES_DIR
)

def _check_credentials(username: str, password: str) -> bool:
    user_ok = hmac.compare_digest(username.encode(), APP_USERNAME.encode())
    pass_ok = hmac.compare_digest(password.encode(), APP_PASSWORD.encode())
    return user_ok and pass_ok


@app.get("/login")
def login_page(request: Request):
    if request.session.get("user"):
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": None, "username": ""}
    )


@app.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...)
):
    if _check_credentials(username, password):
        request.session.clear()
        request.session["user"] = username
        return RedirectResponse("/", status_code=303)

    await asyncio.sleep(1)  # rallenta i tentativi a forza bruta
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": "Credenziali non valide", "username": username},
        status_code=401
    )


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/")
def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )

@app.post("/identify")
async def identify(file: UploadFile = File(...)):

    global patient_id

    image_bytes = await file.read()

    image = Image.open(
        io.BytesIO(image_bytes)
    )

    image = np.array(image)

    print(f"Received image of shape: {image.shape}")
    print(f"Image dtype: {image.dtype}")
    
    result = identify_from_image(
        face_app,
        DB,
        image
    )
    print(f"Identification result: {result}")
    if result is not None:
        patient_id = result["patient_id"]
        name = result["name"]
        surname = result["surname"]
        print(f"Identified patient ID: {patient_id}, Name: {name}, Surname: {surname}")
    return result


@app.post("/checkin")
def checkin():

    global patient_id

    if patient_id is None:
        return {
            "success": False,
            "message": "Nessun paziente identificato"
        }

    return execute_fetch_and_update(
        patient_id
    )

@app.post("/reset")
def reset():

    global patient_id
    patient_id = None

    return {
        "success": True,
        "message": "Stato resettato"
    }   

@app.post("/voice-identify")
async def voice_identify(
    file: UploadFile = File(...)
):
    global patient_id
    audio_bytes = await file.read()

    with open(
        TEMP_AUDIO_FILE,
        "wb"
    ) as f:

        f.write(audio_bytes)
    t0 = time.time()
    patient_id, name, surname = execute_text_recognition(
        TEMP_AUDIO_FILE,
        model,
        DB_FILE
    )
    print(f"Tempo totale: {time.time()-t0:.2f}s")
    print(f"Identified patient ID: {patient_id}, Name: {name}, Surname: {surname}")
    return {
        "patient_id": patient_id,
        "name": name,
        "surname": surname
    }