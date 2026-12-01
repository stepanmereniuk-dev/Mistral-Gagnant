"""Chargement initial : 12 mois d'historique (start_date / end_date).

Usage : python src/fetch_services.py            -> 365 derniers jours
        python src/fetch_services.py 2025-01-01  -> depuis une date donnée
"""
import sys
from datetime import date, timedelta

import etl


def main() -> int:
    end = date.today() - timedelta(days=1)
    start = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else end - timedelta(days=365)
    return 0 if etl.run("backfill", start, end) else 1


if __name__ == "__main__":
    sys.exit(main())
