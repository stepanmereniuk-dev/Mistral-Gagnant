"""Palier 3 : API REST d'alerte pollution PM10 à Marseille.

Un seul endpoint : GET /alerte
  -> lit en base les dernières données, prévoit le PM10 de demain,
     répond en JSON : date, PM10 prévu, booléen « pic ».

Lancement : uvicorn api:app --app-dir src --reload
Puis       : http://127.0.0.1:8000/alerte   (documentation : http://127.0.0.1:8000/docs)
"""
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

# Le modèle est chargé une seule fois, au démarrage de l'API.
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

    # 1) Dernières données en base (aujourd'hui et la veille suffisent)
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

    # 2) Prévision : modèle principal si la météo de demain est disponible, sinon secours
    try:
        for col, valeur in prevision_meteo(jour_prevu).items():
            ligne[col] = valeur
        X = ligne[MODELE["features_principal"]]
        pm10_prevu = float(X["pm10"].iloc[0] + MODELE["principal"].predict(X)[0])
        modele = "forêt aléatoire + prévision météo du lendemain"
    except Exception as exc:
        log.warning("Prévision météo indisponible (%s) : modèle de secours", exc)
        X = ligne[MODELE["features_secours"]]
        pm10_prevu = float(MODELE["secours"].predict(X)[0])
        modele = "régression linéaire (secours : prévision météo indisponible)"

    seuil = MODELE["seuil_pic"]
    reponse = {
        "date": jour_prevu.isoformat(),
        "pm10_prevu": round(pm10_prevu, 1),
        "pic": pm10_prevu > seuil,
        "seuil_pic": seuil,
        "unite": "µg/m³",
        "ville": "Marseille",
        "donnees_du": dernier_jour.date().isoformat(),
        "modele": modele,
    }
    if jour_prevu <= date.today():
        reponse["avertissement"] = (f"Dernières données en base : {reponse['donnees_du']}. "
                                    "La prévision ne porte pas sur demain : la collecte est en retard.")
    return reponse
