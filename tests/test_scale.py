import unittest
from qpay.staged import instance
from qpay.exact3 import analyse as exhaustive
from qpay.scale import network, analyse

O = {"kem": (0.0, 10.24), "sig": (5164.45, 3245.0)}


class ScaleTests(unittest.TestCase):
    def test_tie_range_matches_enumeration(self):
        for seed in range(4):
            row = analyse(instance(seed), O)
            ref = exhaustive(instance(seed), O)
            self.assertAlmostEqual(row["full"], ref["joint_lookahead"]["reduction_pct"], places=4)
            self.assertAlmostEqual(row["best_tie"], ref["partial_lookahead"]["best_tie_pct"], places=4)
            self.assertAlmostEqual(row["myopic"], ref["joint_myopic"]["reduction_pct"], places=4)
            self.assertAlmostEqual(row["worst_tie"], ref["partial_lookahead"]["worst_tie_pct"], places=4)

    def test_larger_network_shape(self):
        ins = network(3, 3)
        self.assertEqual((len(ins["assets"]), len(ins["flows"])), (36, 24))
        for f in ins["flows"]:
            self.assertTrue(set(f["static_assets"]) <= set(f["assets"]))


if __name__ == "__main__":
    unittest.main()
