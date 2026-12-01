"""Logique commune : récupérer une période, l'insérer, journaliser le résultat."""
import logging
import sys
from datetime import date
from pathlib import Path

import db
import open_meteo

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"


def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / "etl.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger("etl")


def run(run_type: str, start: date, end: date) -> bool:
    log = setup_logging()
    log.info("Début %s : %s -> %s (%s)", run_type, start, end, open_meteo.CITY)

    try:
        conn = db.connect()
        db.create_tables(conn)
    except Exception:
        log.exception("Connexion à la base impossible")
        return False

    run_id = db.start_run(conn, run_type, start, end)
    air_rows = weather_rows = None
    try:
        air = open_meteo.fetch_air(start, end)
        air_rows = db.upsert_air(conn, air)
        log.info("Air : %d lignes insérées/mises à jour", air_rows)

        weather = open_meteo.fetch_weather(start, end)
        weather_rows = db.upsert_weather(conn, weather)
        log.info("Météo : %d lignes insérées/mises à jour", weather_rows)

        db.finish_run(conn, run_id, "success", air_rows, weather_rows)
        log.info("Fin OK (run #%d)", run_id)
        return True
    except Exception as exc:
        log.exception("Erreur pendant l'exécution (run #%d)", run_id)
        db.finish_run(conn, run_id, "error", air_rows, weather_rows, repr(exc)[:1000])
        return False
    finally:
        conn.close()
