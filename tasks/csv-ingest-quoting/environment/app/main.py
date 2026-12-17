"""Turn a nursery shipment from standard input into an intake document."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from intake import ShipmentError, read_shipment  # noqa: E402


def main() -> int:
    """Process one complete delivery before writing the receiving slip."""
    try:
        shipment = read_shipment(sys.stdin.buffer.read())
    except ShipmentError as error:
        print(json.dumps(error.details()), file=sys.stderr)
        return 2
    print(json.dumps(shipment, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
