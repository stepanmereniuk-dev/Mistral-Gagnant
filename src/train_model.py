"""Palier 3 : entraîne le modèle de prévision du PM10 et le sauvegarde avec joblib.

Deux modèles sont sauvegardés dans models/pm10_model.joblib :
- principal : forêt aléatoire + météo du lendemain (meilleur modèle du Palier 2),
  qui prédit la variation du PM10 (demain - aujourd'hui) ;
- secours : régression linéaire sans météo du lendemain, utilisée par l'API
  si la prévision météo Open-Meteo est indisponible.

Usage : python src/train_model.py
"""
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error

import db
from features import CIBLE, FEATURES, FEATURES_PLUS, SEUIL_PIC, charger_jours, construire_table

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "pm10_model.joblib"


def foret() -> RandomForestRegressor:
    return RandomForestRegressor(n_estimators=300, min_samples_leaf=5, random_state=42, n_jobs=-1)


def entrainer(table: pd.DataFrame):
    principal = foret().fit(table[FEATURES_PLUS], table[CIBLE] - table["pm10"])
    secours = LinearRegression().fit(table[FEATURES], table[CIBLE])
    return principal, secours


def main() -> None:
    conn = db.connect()
    table = construire_table(charger_jours(conn)).dropna()
    conn.close()

    # 1) Contrôle sur les 3 derniers mois (même découpage temporel que le notebook)
    debut_test = table.index.max() - pd.DateOffset(months=3)
    train, test = table[table.index <= debut_test], table[table.index > debut_test]
    principal, secours = entrainer(train)
    mae = {
        "baseline": mean_absolute_error(test[CIBLE], test["pm10"]),
        "principal": mean_absolute_error(test[CIBLE], test["pm10"] + principal.predict(test[FEATURES_PLUS])),
        "secours": mean_absolute_error(test[CIBLE], secours.predict(test[FEATURES])),
    }
    print(f"MAE sur {len(test)} jours de test : " + ", ".join(f"{k} {v:.2f}" for k, v in mae.items()))

    # 2) Modèle final : réentraîné sur tout l'historique disponible
    principal, secours = entrainer(table)
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({
        "principal": principal,
        "secours": secours,
        "features_principal": FEATURES_PLUS,
        "features_secours": FEATURES,
        "seuil_pic": SEUIL_PIC,
        "entraine_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "donnees_jusquau": table.index.max().date().isoformat(),
        "nb_jours": len(table),
        "mae_test": mae,
    }, MODEL_PATH, compress=3)
    print(f"Modèle sauvegardé : {MODEL_PATH} ({MODEL_PATH.stat().st_size // 1024} Ko, {len(table)} jours)")


if __name__ == "__main__":
    main()
