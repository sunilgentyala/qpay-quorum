import json
import unittest
from pathlib import Path
from qpay.confirm import small, large
from qpay.generators import FAMILIES

OVERHEAD = json.loads((Path(__file__).resolve().parents[1] / "results" / "overhead.json").read_text())


class RuleTests(unittest.TestCase):
    def test_integer_programs_match_enumeration(self):
        for family in FAMILIES:
            for seed in range(20000, 20008):
                a = small(seed, family, OVERHEAD)
                b = large(seed, family, OVERHEAD, assets=12)
                for key in ("full", "best_tie", "worst_tie", "myopic_least_cost"):
                    self.assertAlmostEqual(a[key], b[key], 4, f"{family} {seed} {key}")
                for rule, value in b["rules"].items():
                    self.assertAlmostEqual(a["rules"][rule]["worst"], value["worst"], 4, f"{family} {seed} {rule}")

    def test_rules_stay_inside_the_tie_range(self):
        for seed in range(12):
            a = small(seed, "reference", OVERHEAD)
            for value in a["rules"].values():
                self.assertGreaterEqual(value["worst"], a["worst_tie"] - 1e-9)
                self.assertLessEqual(value["mean"], a["best_tie"] + 1e-9)


if __name__ == "__main__":
    unittest.main()
