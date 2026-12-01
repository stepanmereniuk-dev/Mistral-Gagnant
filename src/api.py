
import logging
from datetime import date, timedelta
from pathlib import Path

import joblib
import pandas as pd
import psycopg2
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import db
from features import charger_jours, construire_table, prevision_meteo

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "pm10_model.joblib"

log = logging.getLogger("api")
app = FastAPI(
    title="Mistral Gagnant — alerte PM10 Marseille",
    description="Prévision du PM10 de demain à partir des données collectées (Open-Meteo / PostgreSQL).",
    version="1.0",
)


try:
    MODELE = joblib.load(MODEL_PATH)
except FileNotFoundError:
    MODELE = None
    log.error("Modèle introuvable : %s (lancer python src/train_model.py)", MODEL_PATH)


def erreur(status: int, message: str, detail: str | None = None) -> JSONResponse:
    """Réponse d'erreur claire en JSON (jamais une page plantée)."""
    contenu = {"erreur": message}
    if detail:
        contenu["detail"] = detail
    return JSONResponse(status_code=status, content=contenu)


@app.exception_handler(Exception)
async def erreur_inattendue(request: Request, exc: Exception):
    log.exception("Erreur inattendue sur %s", request.url.path)
    return erreur(500, "Erreur interne du serveur", type(exc).__name__)


@app.get("/alerte")
def alerte():
    if MODELE is None:
        return erreur(500, "Modèle de prévision introuvable",
                      "Lancer « python src/train_model.py » pour le créer.")

    try:
        conn = db.connect()
        try:
            jours = charger_jours(conn, depuis=date.today() - timedelta(days=7))
        finally:
            conn.close()
    except (psycopg2.Error, RuntimeError) as exc:
        log.error("Base indisponible : %s", exc)
        return erreur(503, "Base de données indisponible, réessayez plus tard.", type(exc).__name__)

    jours = jours.dropna(subset=["pm10"])
    if len(jours) < 2:
        return erreur(503, "Pas assez de données récentes en base pour prévoir demain.",
                      "La collecte quotidienne a-t-elle tourné ces derniers jours ?")

    table = construire_table(jours)
    dernier_jour = table.index.max()
    ligne = table.loc[[dernier_jour]]
    jour_prevu = (dernier_jour + pd.Timedelta(days=1)).date()

    try:
        for col, valeur in prevision_meteo(jour_prevu).items():
            ligne[col] = valeur
        X = ligne[MODELE["features_principal"]]
        pm10_prevu = float(X["pm10"].iloc[0] + MODELE["principal"].predict(X)[0])
    except Exception as exc:
        log.warning("Prévision météo indisponible (%s) : modèle de secours", exc)
        X = ligne[MODELE["features_secours"]]
        pm10_prevu = float(MODELE["secours"].predict(X)[0])

    if jour_prevu <= date.today():
        log.warning("Collecte en retard : dernières données du %s", dernier_jour.date())

    # Réponse : date prévue, PM10 moyen prévu (µg/m³), pic si > seuil (30 µg/m³)
    return {
        "date": jour_prevu.isoformat(),
        "pm10_prevu": round(pm10_prevu, 1),
        "pic": pm10_prevu > MODELE["seuil_pic"],
    }
