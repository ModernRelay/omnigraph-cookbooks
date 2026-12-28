"""Project one quantity from measurements or sample_measurements JSON into a common unit."""

import argparse
from decimal import Decimal
import json
import sys

# Only positive powers-of-ten scale factors. Keep symbols case-sensitive.
SCALES = {
    "length": {"m": 0, "cm": -2, "mm": -3, "um": -6, "nm": -9},
    "mass": {"kg": 3, "g": 0, "mg": -3, "ug": -6, "ng": -9},
    "volume": {"L": 0, "mL": -3, "uL": -6, "nL": -9},
    "time": {"s": 0, "ms": -3, "us": -6, "ns": -9},
    "image": {"px": 0},
}


def scale(unit):
    symbol = unit.replace("µ", "u").replace("μ", "u")
    for dimension, units in SCALES.items():
        if symbol in units:
            return dimension, units[symbol]
    raise ValueError(f"Unsupported unit {unit!r}")


def project(row, target):
    dimension, exponent = scale(row["unit"])
    target_dimension, target_exponent = scale(target)
    if dimension != target_dimension:
        raise ValueError(f"{row['observation']}: cannot convert {row['unit']} to {target}")
    converted = {"unit": target, "comparator": row.get("comparator")}
    for key in ("value", "standard_uncertainty"):
        if key == "standard_uncertainty" and row.get(key) is None:
            continue
        number = Decimal(str(row[key]))
        if not number.is_finite() or (key == "standard_uncertainty" and number < 0):
            raise ValueError(f"{row['observation']}: invalid {key}")
        converted[key] = str(number.scaleb(exponent - target_exponent))
    return dict(row, converted=converted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quantity", required=True)
    parser.add_argument("--unit", required=True)
    args = parser.parse_args()
    try:
        data = json.load(sys.stdin)
        scale(args.unit)
        rows = [project(row, args.unit) for row in data["rows"] if row["quantity"] == args.quantity]
        print(json.dumps({"graph_commit_id": data["graph_commit_id"], "rows": rows}, allow_nan=False))
    except (ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
