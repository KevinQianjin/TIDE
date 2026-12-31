"""Small deterministic checks, usable offline without challenge evidence."""
import copy
import inspect
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))

import nine_forecast
from nine_observer import Drainage, Controller
from eight_metric import Resolved
from seven_release import Controller as Original
from nine_evidence import quantiles, combine, log_readout, one_visit, Evidence
from nine_contrast import separation, amplitudes, test_cover as choose_subset


class PolicyTest(unittest.TestCase):
    def test_no_new_dispatch_path(self):
        for name in ("accept", "dispatch", "recompute", "supported"):
            self.assertIs(getattr(Drainage,name),getattr(Resolved,name))
        self.assertEqual({k for k,v in vars(Drainage).items() if callable(v)},{"__init__","report"})
        self.assertEqual({k for k in vars(Drainage) if not k.startswith("__")},{"report"})

    def test_public_constructor(self):
        self.assertEqual(list(inspect.signature(Controller).parameters),["mode"])
        self.assertEqual(list(inspect.signature(Drainage).parameters),[])
        with self.assertRaises(ValueError):
            Controller("answers")

    def test_supply(self):
        self.assertIs(type(Controller("supply")),Original)

    def test_no_unfinished_analysis(self):
        for mode,pending,interrupted,use in [("drain",{"site":1},False,True),("drain",None,True,True),
                                              ("supply",None,False,True),("drain",None,False,False)]:
            with self.assertRaises(ValueError):
                Evidence(SimpleNamespace(pending=pending,interrupted=interrupted,mode=mode,use_pulse=use))


class SeparationTest(unittest.TestCase):
    def test_a_healthy_signal_can_hide_location(self):
        a=np.array([[100.,100.],[100.,100.]])
        direct,closest,rivals=separation(a,np.zeros(2),[100])
        self.assertTrue((direct==100).all() and (closest==0).all())
        self.assertEqual(rivals.tolist(),[[1,0]])

    def test_negative_alignment_never_improves(self):
        a=np.array([[36.,-36.],[-36.,36.]])
        direct,closest,rivals=separation(a,np.zeros(2),[100])
        self.assertTrue((closest==direct).all())
        self.assertEqual(rivals.tolist(),[[-1,-1]])

    def test_known_analytic_endpoint(self):
        a=np.array([[100.,20.],[20.,4.]])
        h,c,_=separation(a,np.zeros(2),[50,100])
        np.testing.assert_allclose(h[:,0],[25.,100.])
        np.testing.assert_allclose(c[:,0],[9.,64.])
        np.testing.assert_allclose(c[:,1],0.,atol=1.e-12)

    def test_drive_budget(self):
        # A strong common row has no localisation; two weaker rows separate.
        rows=np.array([[20.,20.],[6.,0.],[0.,6.]])
        gram=np.einsum("ki,kj->kij",rows,rows)
        res=choose_subset(gram,np.zeros(2),2,[100])
        self.assertEqual(res["tested"],3)
        self.assertEqual(res["optimal"],2)
        for q in (0,4):
            with self.assertRaises(ValueError):
                choose_subset(gram,np.zeros(2),q)

    def test_physical_limits(self):
        for strength in (0,-10,101):
            with self.assertRaises(ValueError):
                amplitudes(np.array([.1]),[strength])
        with self.assertRaises(ValueError):
            amplitudes(np.array([1.]),[1])

    def test_monotone_budget(self):
        rng=np.random.default_rng(8104)
        a=rng.normal(size=(4,3,7))
        gram=np.einsum("ick,idk->icd",a,a)
        values=[choose_subset(gram,np.array([.05,.15,.3]),n)["optimal"] for n in range(1,5)]
        self.assertEqual(sorted(values),values)


class EvidenceTest(unittest.TestCase):
    def test_quantiles(self):
        for k in [0,1,9,99]:
            self.assertEqual(quantiles(np.eye(100)[k]),[k+1]*3)
        for row in [np.zeros(99),np.ones(100),-np.ones(100),np.full(100,np.nan)]:
            with self.assertRaises(ValueError):
                quantiles(row)

    def test_rank_zero(self):
        f=SimpleNamespace(k=np.zeros((1,1)),t=np.zeros((1,4,3)))
        np.testing.assert_array_equal(log_readout(f),np.zeros(100))

    def test_contradiction_and_no_signal_revert(self):
        a=np.eye(100)[4]
        for ll in (np.zeros(100),np.eye(100)[53]*100.):
            b,fit=combine(a,ll)
            self.assertIs(b,a)
            self.assertFalse(fit)

    def test_shared_likelihood_applied_once(self):
        local=np.zeros(100)
        local[3:6]=[.2,.5,.3]
        ll=np.full(100,-80.)
        ll[3:6]=np.log([.1,.3,.6])
        b,fit=combine(local,ll)
        self.assertTrue(fit)
        expected=local*np.exp(ll)
        np.testing.assert_allclose(b,expected/expected.sum(),atol=1.e-13)

    def test_power_envelope(self):
        p=[one_visit(.87,n) for n in (1.,1.5,2.)]
        for v in p:
            self.assertTrue(np.isfinite(v).all() and (v>=0).all() and (v<=1).all())
            self.assertGreater(v[-1],v[0])
        self.assertGreaterEqual(p[0].mean(),p[2].mean())


class ProjectionTest(unittest.TestCase):
    def setUp(self):
        self.site=dict(i=1,level=10.56,p=.9995,lo=9,hi=12,visits=1,point=[114.,22.])
        self.fit=dict(link=1,estimate=11,measured=10.56,interval=[10,12])
        self.mobile=dict(self.site,mu=10.56,mobile=True,positive=True,z=5.,verdict="confirmed")
        self.v9=dict(version=9,scope="locked-forecast-and-analysis",additionalReadings=0,
                     severity=[self.fit],priority=[0,2])
        self.state=dict(points=[1],pending=None,evidence=[self.mobile,dict(i=2,positive=False)],
               selection=dict(hydraulicSearch=dict(route="M",analysis=dict(v9=self.v9))))
        self.paid={1:1}
        self.live=[True,False,False]

    def call(self):
        return nine_forecast.project(self.state,[self.site],self.paid,self.live)

    def test_only_central_value_changes(self):
        before=copy.deepcopy((self.state,self.site))
        s=self.call()
        self.assertEqual(s["evidence"][0]["mu"],11)
        self.assertEqual(s["evidence"][1],self.state["evidence"][1])
        self.assertEqual(s["points"],[1])
        self.assertEqual((self.state,self.site),before)

    def test_no_new_confirmation(self):
        for table,key,value in [
            (self.fit,"estimate",13),(self.fit,"estimate",True),(self.fit,"link",2),
            (self.fit,"measured",10.),(self.mobile,"p",.97),(self.mobile,"z",4.74),
            (self.mobile,"mobile",False),(self.mobile,"verdict","ambiguous"),
            (self.mobile,"positive",False),(self.paid,1,0),(self.paid,1,2),
            (self.v9,"severity",[self.fit]*2),(self.v9,"additionalReadings",1),
            (self.state,"pending",{"site":1})]:
            with self.subTest(key=key),patch.dict(table,{key:value}):
                with self.assertRaises(ValueError):
                    self.call()
        self.live[1]=True
        with self.assertRaises(ValueError):
            self.call()

    def test_no_projection_outside_scope(self):
        for m,h in (("supply","adaptive"),("drain","sparse"),("drain","standard")):
            with patch.object(nine_forecast,"original",return_value=self.state):
                r=nine_forecast.measurements(m,h,[],[],[])
                self.assertIs(r,self.state)

    def test_legacy_decision(self):
        self.state.pop("selection")
        self.assertIs(self.call(),self.state)

    def test_monitor_keeps_only_the_active_survey(self):
        packets=[dict(request=dict(site=i),values=[j]) for j,i in enumerate((-1,-5,1))]
        events=[dict(valid=True) for _ in packets]
        for replaced in (False,True):
            self.state["stability"]=dict(detected=replaced)
            expected=packets[int(replaced)]["values"]
            def channels(mode,n,raw):
                self.assertIs(raw,expected)
                return np.array([0]),None,None
            def network(name):
                return dict(pairs=np.array([[0,2]])) if name=="drain_survey" else dict(a=[0,1,2])
            with (patch.object(nine_forecast,"original",return_value=self.state),
                  patch("station_feed.split",side_effect=channels),
                  patch("city_map.arrays",side_effect=network)):
                result=nine_forecast.measurements("drain","adaptive",packets,events,[self.site])
                self.assertEqual(result["evidence"][0]["mu"],11)

    def test_reject_wrong_replacement_survey(self):
        self.state["stability"]=dict(detected=True)
        with patch.object(nine_forecast,"original",return_value=self.state):
            with self.assertRaises(ValueError):
                nine_forecast.measurements("drain","adaptive",[{},dict(request=dict(site=-1))],
                                           [{},{}],[self.site])


if __name__=="__main__":
    unittest.main()
