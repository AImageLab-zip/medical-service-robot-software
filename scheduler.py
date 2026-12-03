from apscheduler.schedulers.background import BackgroundScheduler
from local_db_builder import db_creation
from collect_imgs_from_alfadocs import collect_imgs_from_alfadocs
from img_db_builder import build_embedding_database
from paths import DB_FILE, DB_IMGS_DIR, EMBEDDINGS_DIR as DB_DESTINATION_DIR
def nightly_refresh():

    print("=== NIGHTLY REFRESH STARTED ===")

    try:

        db_creation(DB_FILE)

        collect_imgs_from_alfadocs(DB_IMGS_DIR)

        build_embedding_database(DB_IMGS_DIR, DB_DESTINATION_DIR)

        print("=== NIGHTLY REFRESH COMPLETED ===")
        return True

    except Exception as e:

        print(
            f"Nightly refresh failed: {e}"
        )
        return False


scheduler = BackgroundScheduler(
    timezone="Europe/Rome"
)
