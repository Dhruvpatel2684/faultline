"""Apply a directory of museum loan system upgrades to a local database."""

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from upgrades import UpgradeError, connect, discover, upgrade  # noqa: E402


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Path to the SQLite loan database")
    parser.add_argument("directory", type=Path, help="Directory of numbered SQL files")
    return parser.parse_args()


def main() -> int:
    args = arguments()
    migrations = discover(args.directory)
    with closing(connect(args.database)) as connection:
        try:
            applied = upgrade(connection, migrations)
        except UpgradeError as error:
            print(json.dumps({"failed": error.version}), file=sys.stderr)
            return 2
    print(json.dumps({"applied": applied}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
