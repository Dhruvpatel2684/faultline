"""Convert an invoice on standard input to a journal document."""

import json
import sys
from pathlib import Path

# The standalone entry point also runs under Python's isolated mode.
sys.path.insert(0, str(Path(__file__).parent))

from journal import journal
from orders import parse_invoice


def main() -> int:
    try:
        invoice = parse_invoice(json.load(sys.stdin))
    except ValueError as exc:
        print(f"Invoice rejected: {exc}", file=sys.stderr)
        return 2
    json.dump(journal(invoice), sys.stdout, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
