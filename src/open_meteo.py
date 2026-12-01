"""Récupération des données Open-Meteo (gratuit, sans clé) pour Marseille."""
import logging
import time
from datetime import date, datetime, timedelta, timezone

import requests

log = logging.getLogger("etl")

CITY = "Marseille"
LATITUDE = 43.2965
LONGITUDE = 5.3698

AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
# Archive = historique consolidé (quelques jours de retard) -> pour les 12 mois.
WEATHER_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
# Forecast = données récentes (inclut les jours passés) -> pour la veille.
WEATHER_RECENT_URL = "https://api.open-meteo.com/v1/forecast"

AIR_VARS = ["pm10", "pm2_5", "nitrogen_dioxide"]
WEATHER_VARS = ["temperature_2m", "wind_speed_10m", "wind_direction_10m", "precipitation"]

TIMEOUT = 60


def _get_hourly(url: str, variables: list[str], start: date, end: date) -> list[tuple]:
    """Appelle l'API et renvoie des lignes (city, measured_at, var1, var2, ...)."""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "hourly": ",".join(variables),
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "timezone": "GMT",  # heures en UTC : pas de doublon au changement d'heure
    }
    # Jusqu'à 4 tentatives : l'API renvoie parfois des 5xx passagers.
    for attempt in range(1, 5):
        try:
            response = requests.get(url, params=params, timeout=TIMEOUT)
            response.raise_for_status()
            break
        except requests.RequestException as exc:
            status = getattr(exc.response, "status_code", None)
            if attempt == 4 or (status is not None and status < 500):
                raise
            log.warning("Tentative %d échouée (%s), nouvel essai...", attempt, exc)
            time.sleep(10 * attempt)
    hourly = response.json()["hourly"]

    rows = []
    for i, t in enumerate(hourly["time"]):
        values = [hourly[v][i] for v in variables]
        if all(v is None for v in values):
            continue  # heure pas encore disponible
        measured_at = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
        rows.append((CITY, measured_at, *values))
    return rows


def fetch_air(start: date, end: date) -> list[tuple]:
    return _get_hourly(AIR_URL, AIR_VARS, start, end)


def fetch_weather(start: date, end: date) -> list[tuple]:
    # L'archive a ~5 jours de retard : pour les jours récents on utilise forecast.
    recent_limit = date.today() - timedelta(days=7)
    if end <= recent_limit:
        return _get_hourly(WEATHER_ARCHIVE_URL, WEATHER_VARS, start, end)
    if start > recent_limit:
        return _get_hourly(WEATHER_RECENT_URL, WEATHER_VARS, start, end)
    return (_get_hourly(WEATHER_ARCHIVE_URL, WEATHER_VARS, start, recent_limit)
            + _get_hourly(WEATHER_RECENT_URL, WEATHER_VARS,
                          recent_limit + timedelta(days=1), end))
