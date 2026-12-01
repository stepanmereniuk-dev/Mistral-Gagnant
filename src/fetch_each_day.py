
import sys
from datetime import date, timedelta

import etl


def main() -> int:
    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today() - timedelta(days=1)
    return 0 if etl.run("daily", day, day) else 1


if __name__ == "__main__":
    sys.exit(main())
