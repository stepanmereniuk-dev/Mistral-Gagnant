# Mistral Gagnant — pollution PM10 à Marseille

Collecte quotidienne de la qualité de l'air et de la météo à Marseille (Open-Meteo),
stockage PostgreSQL (Neon), analyse de l'effet du mistral et API d'alerte PM10.

## Installation

```bash
pip install -r requirements-api.txt        # collecte + API
pip install -r requirements-notebook.txt   # notebook (Palier 2)
```

Créer un fichier `.env` à la racine :

```
DATABASE_URL=postgresql://utilisateur:motdepasse@hote/base?sslmode=require
```

## Palier 1 — Collecter et stocker

| Fichier | Rôle |
|---|---|
| `sql/schema.sql` | tables `air_quality`, `weather` (clé primaire `city, measured_at`) et journal `etl_runs` |
| `src/fetch_services.py` | chargement initial de 12 mois d'historique |
| `src/fetch_each_day.py` | collecte de la veille (+ aujourd'hui), `INSERT ... ON CONFLICT`, logs dans `logs/etl.log` |
| `.github/workflows/daily.yml` | exécution planifiée par GitHub Actions |
| `scripts/run_daily.bat` | exécution planifiée par le Planificateur de tâches Windows |

```bash
python src/fetch_services.py     # historique
python src/fetch_each_day.py     # collecte du jour
```

## Palier 2 — Explorer et prévoir

- `sql/views.sql` : vue `daily_marseille` (une ligne par jour)
- `sql/exploration.sql` : 9 requêtes commentées
- `notebooks/palier2_mistral.ipynb` : analyse du mistral, modèles, alertes

## Palier 3 — Alerter

```bash
python src/train_model.py                        # entraîne et sauvegarde models/pm10_model.joblib
uvicorn api:app --app-dir src --port 8000        # lance l'API
```

`GET http://127.0.0.1:8000/alerte`

```json
{
  "date": "2026-12-02",
  "pm10_prevu": 15.9,
  "pic": false,
  "seuil_pic": 30,
  "unite": "µg/m³",
  "ville": "Marseille",
  "donnees_du": "2026-12-01",
  "modele": "forêt aléatoire + prévision météo du lendemain"
}
```

- **Modèle principal** : forêt aléatoire avec la prévision météo Open-Meteo du lendemain.
- **Modèle de secours** : régression linéaire, si la prévision météo est indisponible.
- **Base indisponible** : réponse `503` avec un message JSON clair, par exemple
  `{"erreur": "Base de données indisponible, réessayez plus tard.", "detail": "OperationalError"}`.
