import sys
from datetime import date, timedelta

import etl


def main() -> int:
    end = date.today() - timedelta(days=1)
    start = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else end - timedelta(days=365)
    return 0 if etl.run("backfill", start, end) else 1


if __name__ == "__main__":
    sys.exit(main())
