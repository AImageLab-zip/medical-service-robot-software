import os

# Cartella dei dati persistenti (DB pazienti, foto, embeddings).
# In Docker è un volume montato su /app/data; in locale, senza DATA_DIR, resta la cartella del progetto.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.getenv("DATA_DIR", BASE_DIR)

DB_FILE = os.path.join(DATA_DIR, "patient_data.db")
DB_IMGS_DIR = os.path.join(DATA_DIR, "db_imgs")
EMBEDDINGS_DIR = os.path.join(DATA_DIR, "db_local_embeddings")
EMBEDDINGS_FILE = os.path.join(EMBEDDINGS_DIR, "db_embeddings.npz")
