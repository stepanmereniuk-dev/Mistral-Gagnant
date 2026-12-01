
import sys
from datetime import date, timedelta

import etl


def main() -> int:
    if len(sys.argv) > 1:  # un jour précis
        day = date.fromisoformat(sys.argv[1])
        return 0 if etl.run("daily", day, day) else 1
    # Par défaut : la veille (données définitives) + aujourd'hui (heures déjà passées
    # et prévision CAMS pour la suite). Aujourd'hui sert à l'API pour prévoir demain ;
    # ses valeurs sont remplacées (ON CONFLICT) au passage suivant.
    today = date.today()
    return 0 if etl.run("daily", today - timedelta(days=1), today) else 1


if __name__ == "__main__":
    sys.exit(main())
