"""Collecte quotidienne : récupère les données de la veille et les insère sans doublon.

Usage : python src/fetch_each_day.py             -> la veille
        python src/fetch_each_day.py 2026-11-28  -> un jour précis
"""
import sys
from datetime import date, timedelta

import etl


def main() -> int:
    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today() - timedelta(days=1)
    return 0 if etl.run("daily", day, day) else 1


if __name__ == "__main__":
    sys.exit(main())
