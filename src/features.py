"""Variables du modèle, partagées par l'entraînement (train_model.py) et l'API (api.py).

Même construction que dans notebooks/palier2_mistral.ipynb : une ligne par jour J,
cible = PM10 moyen du jour J+1.
"""
from datetime import date

import pandas as pd
import requests

import open_meteo

SEUIL_PIC = 30  # µg/m³ (aucun jour > 50 dans les données CAMS, voir Palier 2)

FEATURES = ["pm10", "vent", "temperature", "precipitations", "pm10_veille", "heures_mistral"]
METEO_DEMAIN = ["vent_demain", "temperature_demain", "precipitations_demain", "heures_mistral_demain"]
FEATURES_PLUS = FEATURES + METEO_DEMAIN
CIBLE = "pm10_demain"


def charger_jours(conn, depuis: date | None = None) -> pd.DataFrame:
    """Lit la vue daily_marseille (sql/views.sql) et renvoie un DataFrame indexé par jour."""
    query = "SELECT jour, pm10, vent, temperature, precipitations, heures_mistral FROM daily_marseille"
    params = ()
    if depuis is not None:
        query += " WHERE jour >= %s"
        params = (depuis,)
    with conn.cursor() as cur:
        cur.execute(query + " ORDER BY jour", params)
        rows = cur.fetchall()
    df = pd.DataFrame(rows, columns=["jour", "pm10", "vent", "temperature", "precipitations", "heures_mistral"])
    df["jour"] = pd.to_datetime(df["jour"])
    return df.set_index("jour").astype(float).asfreq("D")


def construire_table(jours: pd.DataFrame) -> pd.DataFrame:
    """Ajoute PM10 de la veille, météo du lendemain et la cible (PM10 du lendemain)."""
    df = jours.copy()
    df["pm10_veille"] = df["pm10"].shift(1)
    for col in ["vent", "temperature", "precipitations", "heures_mistral"]:
        df[col + "_demain"] = df[col].shift(-1)
    df[CIBLE] = df["pm10"].shift(-1)
    return df


def prevision_meteo(jour: date) -> dict:
    """Prévision météo Open-Meteo pour `jour`, agrégée comme dans la vue daily_marseille."""
    params = {
        "latitude": open_meteo.LATITUDE,
        "longitude": open_meteo.LONGITUDE,
        "hourly": ",".join(open_meteo.WEATHER_VARS),
        "start_date": jour.isoformat(),
        "end_date": jour.isoformat(),
        "timezone": "Europe/Paris",
    }
    r = requests.get(open_meteo.WEATHER_RECENT_URL, params=params, timeout=10)
    r.raise_for_status()
    h = pd.DataFrame(r.json()["hourly"]).dropna()
    if len(h) < 20:
        raise ValueError(f"Prévision météo incomplète pour {jour} ({len(h)} heures)")
    return {
        "vent_demain": h["wind_speed_10m"].mean(),
        "temperature_demain": h["temperature_2m"].mean(),
        "precipitations_demain": h["precipitation"].sum(),
        # même définition que la vue : secteur 290°-360° et vent >= 25 km/h
        "heures_mistral_demain": float(((h["wind_direction_10m"] >= 290)
                                        & (h["wind_speed_10m"] >= 25)).sum()),
    }
