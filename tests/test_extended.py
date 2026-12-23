import unittest
import numpy as np
from qpay.staged import instance,tables,solve,myopic,evaluate,brute_small
from qpay.quorum3 import tail,rates,experiment,checks
from qpay.workflow import benchmark,summarize,checks as workflow_checks,queue,Harness
from qpay.model import make_instance
O={"kem":(.3,10.24),"sig":(80.,3245.)}
class StageTests(unittest.TestCase):
    def test_independent_staging_oracle(self):
        i={"assets":[{"kind":"kem","cost":1},{"kind":"kem","cost":1},{"kind":"sig","cost":1}],
           "release":[0,1,0],"budgets":[1,1,1],
           "flows":[{"assets":[0,1,2],"static_assets":[0,2],"conf_years":8,"auth_years":3,
                     "conf_impact":8,"auth_impact":5,"headroom_us":10000,"headroom_bytes":10000}]}
        actual=evaluate(i,O,solve(i,O))["mean_exposure"]
        self.assertAlmostEqual(actual,brute_small(i,O),places=7)
    def test_lookahead_dominates(self):
        for seed in range(4):
            i=instance(seed)
            joint=evaluate(i,O,solve(i,O))["mean_exposure"]
            for plan in (myopic(i,O),solve(i,O,True)):
                self.assertLessEqual(joint,evaluate(i,O,plan)["mean_exposure"]+1e-6)
    def test_release_and_budget(self):
        i=instance(2)
        bad=[(1<<len(i["assets"]))-1]*3
        with self.assertRaises(AssertionError):evaluate(i,O,bad)
    def test_non_ordered_scenarios(self):
        i={"assets":[{"kind":"kem","cost":1},{"kind":"sig","cost":1}],
           "flows":[{"assets":[0,1],"static_assets":[0,1],"conf_years":5,"auth_years":5,
                     "conf_impact":5,"auth_impact":5,"headroom_us":10000,"headroom_bytes":10000}]}
        _,_,r,_=tables(i,O)
        self.assertEqual(np.argmax(r[1]),1)
        self.assertEqual(np.argmax(r[2]),0)
    def test_graph_varies(self):
        a=instance(2);b=instance(3)
        self.assertNotEqual([f["assets"] for f in a["flows"]],[f["assets"] for f in b["flows"]])

class EvidenceTests(unittest.TestCase):
    def test_binomial(self):
        self.assertAlmostEqual(tail(.08,2),3*.08**2*(1-.08)+.08**3)
        self.assertAlmostEqual(tail(.08,3),.08**3)
        self.assertEqual(tail(0,2),0);self.assertEqual(tail(1,2),1)
    def test_common_mode_floor(self):
        for k in (1,2,3):
            self.assertGreaterEqual(rates(.08,.92,.1,k)["false_admission"],.1)
    def test_scripted_signatures(self):
        self.assertEqual(len(checks()),11)
    def test_monte_carlo(self):
        self.assertEqual(len(experiment(10000)),12)

class WorkflowTests(unittest.TestCase):
    def test_workflow_guards(self):
        self.assertEqual(len(workflow_checks()),8)
    def test_measured_workflow_smoke(self):
        raw=benchmark(10,1);s,q=summarize(raw)
        self.assertEqual(raw["total_records"],60)
        self.assertEqual(len(s),6);self.assertEqual(len(q),72)
        self.assertTrue(all(r["mean_bytes"]>0 for r in s))
    def test_queue_formula(self):
        q=queue([1000.]*100,100,n=10000,seed=1)
        self.assertAlmostEqual(q["utilization"],.1)
        self.assertAlmostEqual(q["analytic_mean_wait_ms"],.1/(2*.9))
        self.assertIsNone(queue([1000.],2000,n=1000)["analytic_mean_wait_ms"])
    def test_invalid_mode(self):
        with self.assertRaises(ValueError):Harness("other")
if __name__=="__main__":unittest.main()

class InventoryTests(unittest.TestCase):
    def test_signed_cross_link(self):
        from qpay.bom2 import build,make_evidence,verify_example,read_keys
        a,p=build();e=make_evidence(p);keys=read_keys(e)
        self.assertTrue(verify_example(a,p,e,keys))
        self.assertFalse(verify_example({**a,"scope":"changed"},p,e,keys))
        self.assertFalse(verify_example(a,{**p,"seed":22},e,keys))
    def test_unknown_asset_link(self):
        from qpay.bom2 import build,validate
        a,p=build();p["flows"][0]["assets"].append("unknown")
        self.assertFalse(validate(a,p))
