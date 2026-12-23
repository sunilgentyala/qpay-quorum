import json
import unittest
from pathlib import Path
from qpay.staged import instance, solve, tables, evaluate
from qpay.exact3 import variant, analyse, chains

O = {"kem": (.3, 10.24), "sig": (80., 3245.)}


class ExactTests(unittest.TestCase):
    def test_variant_reproduces_reference(self):
        for seed in range(10):
            self.assertEqual(variant(seed), instance(seed))

    def test_milp_matches_enumeration(self):
        for seed in range(4):
            row = analyse(instance(seed), O)
            r = tables(instance(seed), O)[2]
            seq = solve(instance(seed), O)
            self.assertAlmostEqual(float(r[seq].mean(axis=0).max()), row["exhaustive_objective"], places=7)

    def test_every_chain_is_feasible(self):
        ins = instance(5)
        ch, _ = chains(ins, O)
        for row in ch[::97]:
            evaluate(ins, O, [int(m) for m in row])

    def test_tie_bounds_and_full_visibility(self):
        for seed in range(6):
            row = analyse(variant(seed, omit=0.0), O)
            p = row["partial_lookahead"]
            self.assertLessEqual(p["worst_tie_pct"], p["reduction_pct"] + 1e-9)
            self.assertLessEqual(p["reduction_pct"], p["best_tie_pct"] + 1e-9)
            self.assertAlmostEqual(p["reduction_pct"], row["joint_lookahead"]["reduction_pct"])


if __name__ == "__main__":
    unittest.main()
