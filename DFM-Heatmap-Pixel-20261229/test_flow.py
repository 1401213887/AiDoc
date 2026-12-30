import copy, unittest
import dfm_flow as f

class TestFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.rows=f.read()
    def mutate(self,name,key,value,row=0):
        data=copy.deepcopy(self.rows)
        self.assertNotEqual(data[name][row][key],value)
        data[name][row][key]=value
        with self.assertRaises(ValueError):f.verify(data)
    def test_valid(self):
        result=f.verify(self.rows)
        self.assertEqual((result['admitted'],result['started'],result['requested']),(3072,82,42))
        self.assertEqual(result['stage_timers'],28)
    def test_map_index_is_separate(self):self.mutate('flow','cursor','4')
    def test_stale_player_falls_back(self):self.mutate('flow','sink','player',1)
    def test_reissue_ignored(self):self.mutate('flow-apply','finalKind','0',1)
    def test_detail_absent(self):self.mutate('flow-apply','views','1',1)
    def test_default_not_capture(self):self.mutate('flow-lists','merged','Iris_SceneProfile',12)
    def test_map_filter(self):self.mutate('flow-trigger','requested','Dam_Iris',1)
    def test_stage_is_live(self):self.mutate('pso-end','replayValue','0',2)
    def test_second_is_conditional(self):self.mutate('pso-order','state','6',0)
    def test_split_text(self):
        row=next(i for i,r in enumerate(self.rows['literal']) if r['instruction']=='0x15f82bc8')
        self.mutate('literal','literal','eState 1',row)
    def test_missing_record(self):
        smaller=copy.deepcopy(self.rows);smaller['flow'].pop()
        with self.assertRaises(ValueError):f.verify(smaller)

if __name__=='__main__':unittest.main()
