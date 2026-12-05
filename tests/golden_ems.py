"""Golden reproducibility test for the EMS algorithm.

The archived result ``2CV/2CV_EMS_full/2_42_1.xlsx`` is used as a fixed
item sequence.  The current code must reproduce it item by item.  Any
refactor that changes the default configuration must leave this test
green; otherwise the decision path has changed and the cause must be
located before continuing.

Usage:
    python tests/golden_ems.py --write   # write golden JSON from current code
    python tests/golden_ems.py --check   # compare current code with golden JSON
"""

import argparse
import json
import os
import sys

import pandas as pd

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.bpp.algorithms.ems.Empty_Maximal_Spaces import empty_maximal_spaces
from src.bpp.core.Class_3D_BPP import Bin, Item

ARCHIVED_RESULT = os.path.join(
    PROJECT_ROOT,
    "outputs",
    "experiment_data",
    "experiment_results",
    "2CV",
    "2CV_EMS_full",
    "2_42_1.xlsx",
)
GOLDEN_PATH = os.path.join(PROJECT_ROOT, "tests", "golden", "ems_full_2cv_1.json")


def load_sequence():
    """Rebuild the item arrival sequence from the archived item log."""
    frame = pd.read_excel(ARCHIVED_RESULT, sheet_name="Item明细")
    frame = frame.sort_values("Item")
    dimensions = []
    for _, row in frame.iterrows():
        parts = str(row["尺寸(cm)"]).replace("×", "x").split("x")
        dimensions.append(tuple(int(part) for part in parts))
    return dimensions


def run_default():
    """Run the current default EMS configuration on the fixed sequence."""
    Bin.bin_id = 1
    Item.item_id = 1
    items = [Item(*dims) for dims in load_sequence()]
    bins = empty_maximal_spaces((100, 100, 100), items)
    return [
        {
            "bin_id": bin_.id,
            "utilization": round(bin_.get_utilization(), 6),
            "items": [
                {
                    "item_id": item.id,
                    "position": list(item.get_position()),
                    "orientation": list(item.get_orientation()),
                }
                for item in bin_.placed_items
            ],
        }
        for bin_ in bins
    ]


def write_golden():
    payload = run_default()
    os.makedirs(os.path.dirname(GOLDEN_PATH), exist_ok=True)
    with open(GOLDEN_PATH, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    bins = len(payload)
    items = sum(len(entry["items"]) for entry in payload)
    print(f"golden written: {GOLDEN_PATH} ({bins} bins, {items} items)")


def check_golden():
    if not os.path.exists(GOLDEN_PATH):
        raise SystemExit(f"golden file missing: {GOLDEN_PATH}; run --write first")
    with open(GOLDEN_PATH, "r", encoding="utf-8") as handle:
        expected = json.load(handle)
    actual = run_default()

    problems = []
    if len(expected) != len(actual):
        problems.append(f"bin count {len(actual)} != golden {len(expected)}")
    else:
        for bin_pos, (exp_bin, act_bin) in enumerate(zip(expected, actual)):
            if exp_bin["items"] != act_bin["items"]:
                if len(exp_bin["items"]) != len(act_bin["items"]):
                    problems.append(
                        f"bin {bin_pos + 1}: item count {len(act_bin['items'])} "
                        f"!= golden {len(exp_bin['items'])}"
                    )
                else:
                    for index, (exp_item, act_item) in enumerate(
                        zip(exp_bin["items"], act_bin["items"])
                    ):
                        if exp_item != act_item:
                            problems.append(
                                f"bin {bin_pos + 1}, slot {index + 1}: "
                                f"{act_item} != golden {exp_item}"
                            )
                            break
            if abs(exp_bin["utilization"] - act_bin["utilization"]) > 1e-6:
                problems.append(
                    f"bin {bin_pos + 1}: utilization {act_bin['utilization']} "
                    f"!= golden {exp_bin['utilization']}"
                )

    if problems:
        print("GOLDEN CHECK FAILED")
        for problem in problems:
            print("  -", problem)
        raise SystemExit(1)
    print(
        f"GOLDEN CHECK PASSED ({len(actual)} bins, "
        f"{sum(len(entry['items']) for entry in actual)} items)"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="write golden JSON")
    group.add_argument("--check", action="store_true", help="check current code")
    args = parser.parse_args()
    if args.write:
        write_golden()
    else:
        check_golden()


if __name__ == "__main__":
    main()