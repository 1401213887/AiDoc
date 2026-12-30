"""Tests include invalid conclusions. The CSVs describe a specific experiment, not a universal oracle."""
import unittest

import dfm_state5 as m

class State5Tests(unittest.TestCase):
    def test_01_real_experiment_tables(self):
        result=m.verify()
        self.assertEqual(result["admitted"],7680)
        self.assertEqual(result["timing_runs"],52)
    def test_02_decrement_not_transition(self):
        for x,y in [(2,1),(1,0),(0,-1),(-1,-2),(-2147483648,2147483647)]:
            s=m.tick5(x,6)
            self.assertEqual((s["counter"],s["cursor"],s["state"]),(y,6,5))
    def test_03_step(self):
        self.assertEqual(m.tick5(2,0,1,0,6)["objectWrites"],"464")
        self.assertEqual(m.tick5(2,0,1,-1,1)["cursor"],0)
        self.assertEqual(m.tick5(2,0,1,1,0)["counter"],1)
        self.assertEqual(m.tick5(2,0,2,0,0)["counter"],1)
    def test_04_pin_and_pre(self):
        self.assertEqual(m.tick5(1,7,0,0,0)["cursor"],7)
        self.assertEqual(m.tick5(0,7,0,0,3)["cursor"],3)
        self.assertEqual(m.tick5(2,pre=2)["counter"],2)
        self.assertEqual(m.tick5(2,pre=3)["counter"],1)
    def test_05_wrong_receiver(self):
        data=m.rows("chain")
        r=next(x for x in data if x["views"]=="1" and x["stimulus"]=="control")
        r["mainGPU"]=r["outerGPU"]
        with self.assertRaises(ValueError):
            m.check_chain(data)
    def test_06_tricked_by_command(self):
        data=m.rows("start")
        data[0]["cursor"]="1"
        with self.assertRaises(ValueError):
            m.check_start(data)
    def test_07_fake_exit(self):
        data=m.rows("order")
        next(x for x in data if x["prev"]=="5" and x["counter"]=="0")["state"]="6"
        with self.assertRaises(ValueError):
            m.check_order(data)
    def test_08_zero_vs_absent(self):
        data=m.rows("chain")
        next(x for x in data if x["views"]=="0")["mainDC"]="0"
        with self.assertRaises(ValueError):
            m.check_chain(data)
    def test_14_receipt_overwrite(self):
        observations=m.rows("pixroute")
        row=next(r for r in observations if r["request"]=="17" and r["timing"]=="overwrite")
        row["firstResult"]="5"
        with self.assertRaises(ValueError):
            m.check_receipts(observations)
    def test_09_hism(self):
        self.assertEqual(m.count_set([[0,7,5,"RocKsSide","a"],[1,3,2,"Leaf","Rocks"]])[:2],(1,12))
        self.assertEqual(m.count_set([[1,3,2,"Leaf","Rocks"]],True)[:2],(0,0))
        self.assertEqual(m.count_set([[0,0,0,"a",None],[1,4,-5,"b","x"]])[:2],(0,0))
    def test_10_null_mesh(self):
        item=[[0,None,0,0,2,10,0]]
        self.assertEqual(m.enumerate_objects(item)["instances"],0)
        self.assertEqual(m.enumerate_objects(item,True)["instances"],10)
    def test_11_flags(self):
        for f in range(256):
            self.assertEqual(m.enumerate_objects([[0,"tree",0,0,f,2,0]])["components"],int(bool(f&3)))
        for w,l in ((0,1),(1,0),(1,1)):
            self.assertEqual(m.enumerate_objects([[0,"tree",w,l,3,10,0]],True)["instances"],0)
    def test_12_class_sign(self):
        with self.assertRaises(ValueError):
            m.enumerate_objects([[8,"other",0,0,1,2,0]])
        with self.assertRaises(ValueError):
            m.enumerate_objects([[0,"other",0,0,511,2,0]])
    def test_13_raw_hism_input(self):
        from dfm_pixel import rawvalue
        test=m.read_json('example-map.json')['points'][-1]['position']['raw']
        self.assertEqual(rawvalue('HISMInstanceNum',test),20)
        test['hism_snapshot']['platform']='hd'
        self.assertEqual(rawvalue('HISMInstanceNum',test),22)
        self.assertEqual(rawvalue('HISMComponentNum',test),2)
        for k,v in [('Memory',test),('HISMInstanceNum',dict(test,accepted_components=[])),
                    ('HISMInstanceNum',{'hism_snapshot':{'objects':[]}})]:
            with self.assertRaises(ValueError):
                rawvalue(k,v)
if __name__=="__main__":
    unittest.main()
