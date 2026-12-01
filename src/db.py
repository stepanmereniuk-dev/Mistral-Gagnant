"""Connexion PostgreSQL (Neon), création des tables et insertion sans doublon."""
import os
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"


def connect():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL manquant (fichier .env ou secret GitHub)")
    return psycopg2.connect(url)


def create_tables(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.commit()


def upsert_air(conn, rows: list[tuple]) -> int:
    """INSERT ... ON CONFLICT : une heure déjà présente est mise à jour, jamais dupliquée."""
    if not rows:
        return 0
    with conn.cursor() as cur:
        execute_values(cur, """
            INSERT INTO air_quality (city, measured_at, pm10, pm2_5, nitrogen_dioxide)
            VALUES %s
            ON CONFLICT (city, measured_at) DO UPDATE SET
                pm10 = EXCLUDED.pm10,
                pm2_5 = EXCLUDED.pm2_5,
                nitrogen_dioxide = EXCLUDED.nitrogen_dioxide,
                fetched_at = now()
        """, rows, page_size=1000)
    conn.commit()
    return len(rows)


def upsert_weather(conn, rows: list[tuple]) -> int:
    if not rows:
        return 0
    with conn.cursor() as cur:
        execute_values(cur, """
            INSERT INTO weather (city, measured_at, temperature_2m, wind_speed_10m,
                                 wind_direction_10m, precipitation)
            VALUES %s
            ON CONFLICT (city, measured_at) DO UPDATE SET
                temperature_2m = EXCLUDED.temperature_2m,
                wind_speed_10m = EXCLUDED.wind_speed_10m,
                wind_direction_10m = EXCLUDED.wind_direction_10m,
                precipitation = EXCLUDED.precipitation,
                fetched_at = now()
        """, rows, page_size=1000)
    conn.commit()
    return len(rows)


def start_run(conn, run_type: str, start, end) -> int:
    triggered_by = "github-actions" if os.getenv("GITHUB_ACTIONS") else "local"
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO etl_runs (run_type, target_start, target_end, triggered_by)
            VALUES (%s, %s, %s, %s) RETURNING id
        """, (run_type, start, end, triggered_by))
        run_id = cur.fetchone()[0]
    conn.commit()
    return run_id


def finish_run(conn, run_id: int, status: str, air_rows=None, weather_rows=None,
               error_message=None) -> None:
    conn.rollback()  # au cas où une transaction aurait échoué
    with conn.cursor() as cur:
        cur.execute("""
            UPDATE etl_runs SET finished_at = now(), status = %s,
                   air_rows = %s, weather_rows = %s, error_message = %s
            WHERE id = %s
        """, (status, air_rows, weather_rows, error_message, run_id))
    conn.commit()
