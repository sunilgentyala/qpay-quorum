import unittest
import itertools
import math
import numpy as np
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa,mlkem
from qpay.model import (make_instance, masks, quantum_cdf, build_tables, optimal,
                         greedy, evaluate, feasible, MEANS)
from qpay.evidence import digest, claim, attest, new_keys, authorized, admission
from qpay.bom import inventories
from qpay.experiment import adversarial, bootstrap_ci
from qpay.crypto_bench import benchmark,overhead
from qpay.milp import solve

DELTA={"sig":(40.,3245.),"kem":(.2,10.24)}

class MathTests(unittest.TestCase):
    def test_cdf(self):
        self.assertEqual(quantum_cdf(0,8),0)
        self.assertAlmostEqual(quantum_cdf(8,8),1-math.exp(-1))
        self.assertGreater(quantum_cdf(8,8),quantum_cdf(8,30))
        with self.assertRaises(ValueError): quantum_cdf(-1,8)
        with self.assertRaises(ValueError): quantum_cdf(1,0)

    def test_masks_bijection(self):
        self.assertEqual(len({tuple(x) for x in masks(5)}),32)
        self.assertEqual(tuple(masks(3)[5]),(True,False,True))

    def test_closed_form(self):
        i={"assets":[{"id":"a","kind":"kem","cost":2},{"id":"b","kind":"kem","cost":3}],
           "flows":[{"assets":[0,1],"static_assets":[0],"conf_years":8,"auth_years":1,
                     "conf_impact":7,"auth_impact":0,"headroom_us":1000,"headroom_bytes":1000}]}
        data=build_tables(i,DELTA)
        for j in (0,1,2):
            self.assertAlmostEqual(data[2][j,0],7*(1-math.exp(-1)))
        self.assertEqual(data[2][3,0],0)
        self.assertAlmostEqual(data[4][3,0],2*(.2+8*10.24/100))

    def test_monotone_risk(self):
        table=build_tables(make_instance(4),DELTA)
        for j in range(len(table[0])):
            for i in range(12):
                if not table[0][j,i]:
                    self.assertTrue(np.all(table[2][j | (1<<i)]<=table[2][j]+1e-12))

    def test_independent_scalar_oracle(self):
        instance=make_instance(9); gate=[a["ready"] for a in instance["assets"]]
        table=build_tables(instance,DELTA); budget=15
        def scalar(bits):
            cost=sum(a["cost"]*b for a,b in zip(instance["assets"],bits))
            if cost>budget or any(b and not g for b,g in zip(bits,gate)): return None
            for f in instance["flows"]:
                payload=sum(DELTA[instance["assets"][i]["kind"]][1]*bits[i] for i in f["assets"])
                delay=sum((DELTA[instance["assets"][i]["kind"]][0]+8*DELTA[instance["assets"][i]["kind"]][1]/100)*bits[i] for i in f["assets"])
                if payload>f["headroom_bytes"]+1e-9 or delay>f["headroom_us"]+1e-9: return None
            risk=[]
            for mean in MEANS:
                r=0
                for f in instance["flows"]:
                    for kind,h,w in [("kem","conf_years","conf_impact"),("sig","auth_years","auth_impact")]:
                        if any(not bits[i] and instance["assets"][i]["kind"]==kind for i in f["assets"]):
                            r+=f[w]*(1-math.exp(-f[h]/mean))
                risk.append(r)
            return max(risk)
        expected=min(r for bits in itertools.product((0,1),repeat=12) if (r:=scalar(bits)) is not None)
        self.assertAlmostEqual(evaluate(table,optimal(table,budget,gate))["worst_residual"],expected)

    def test_cost_and_constraints(self):
        for seed in range(6):
            ins=make_instance(seed);table=build_tables(ins,DELTA)
            gate=[a["ready"] for a in ins["assets"]]
            for budget in (0,10,20):
                o=optimal(table,budget,gate);g=greedy(table,budget,gate)
                self.assertTrue(feasible(table,budget,gate)[o])
                self.assertTrue(feasible(table,budget,gate)[g])
                self.assertLessEqual(evaluate(table,o)["worst_residual"],evaluate(table,g)["worst_residual"]+1e-9)

    def test_worst_case_is_shortest_mean(self):
        data=build_tables(make_instance(10),DELTA)[2]
        np.testing.assert_allclose(data.max(axis=1),data[:,0])

    def test_greedy_bundle_trap(self):
        i={"assets":[{"id":"a","kind":"kem","cost":1},{"id":"b","kind":"kem","cost":1}],
           "flows":[{"assets":[0,1],"static_assets":[0,1],"conf_years":8,"auth_years":1,
                     "conf_impact":7,"auth_impact":0,"headroom_us":1000,"headroom_bytes":1000}]}
        t=build_tables(i,DELTA)
        self.assertEqual(greedy(t,2,[True,True]),0)
        self.assertEqual(optimal(t,2,[True,True]),3)

    def test_milp_equivalence(self):
        ins=make_instance(7);gate=[a["ready"] for a in ins["assets"]]
        t=build_tables(ins,DELTA);m=solve(ins,DELTA,18,gate)
        self.assertTrue(feasible(t,18,gate)[m["mask"]])
        self.assertAlmostEqual(m["worst_residual"],evaluate(t,optimal(t,18,gate))["worst_residual"],places=7)

    def test_bootstrap_constant(self):
        self.assertEqual(bootstrap_ci([5]*10),[5.,5.])

class IntegrationTests(unittest.TestCase):
    def test_mlkem_roundtrip_tamper(self):
        key=mlkem.MLKEM768PrivateKey.generate()
        secret,ct=key.public_key().encapsulate()
        self.assertEqual(len(ct),1088); self.assertEqual(len(secret),32)
        self.assertEqual(secret,key.decapsulate(ct))
        corrupt=bytes([ct[0]^1])+ct[1:]
        self.assertNotEqual(secret,key.decapsulate(corrupt))

    def test_mldsa_tamper(self):
        key=mldsa.MLDSA65PrivateKey.generate()
        sig=key.sign(b"synthetic")
        self.assertEqual(len(sig),3309)
        key.public_key().verify(sig,b"synthetic")
        with self.assertRaises(InvalidSignature):
            key.public_key().verify(sig,b"modified")

    def test_all_adversarial_cases(self):
        self.assertTrue(all(r["pass"] for r in adversarial()))

    def test_bom_crosslink(self):
        ai,pq=inventories(make_instance(1))
        self.assertEqual(pq["aibom_sha256"],digest(ai))
        self.assertEqual(len(pq["assets"]),12)

    def test_evidence_gate(self):
        ins=make_instance(0);ai,pq=inventories(ins)
        self.assertEqual(admission(ins["assets"],digest(pq),"epoch-0"),[a["ready"] for a in ins["assets"]])

    def test_benchmark_smoke(self):
        b=benchmark(10)
        self.assertEqual(len(b["timing"]),7)
        self.assertEqual(b["sizes"]["mlkem768_public_key"],1184)
        self.assertEqual(b["sizes"]["mldsa65_signature"],3309)
        self.assertGreater(overhead(b)["sig"][1],0)

if __name__=="__main__":
    unittest.main()
