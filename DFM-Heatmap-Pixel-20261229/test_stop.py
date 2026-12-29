import unittest
from datetime import datetime
from dfm_stop import verify, outcome, path_name, select_type

class StopTests(unittest.TestCase):
    def test_entries(self):
        self.assertEqual([select_type(True,t) for t in [None,0,1,2,3,4,5,6]],
                         [(None,None)]*4+[(3,2),(4,3),(5,4),(None,None)])
        self.assertEqual(select_type(False,5),(1,0))

    def test_normal_update(self):
        self.assertEqual(outcome('tick',0,1,1,1,1,0,6),[5,4,-1,1,0,'decrement'])

    def test_stop(self):
        self.assertEqual(outcome('stop',0,1,1,1,1,2,6),[7,4,2,0,1,'stop,end,save,image,transition,destructor,free'])
        self.assertEqual(outcome('stop',0,1,1,0,1,0,6),[5,4,0,0,0,'stop,destructor,free'])

    def test_area(self):
        self.assertEqual(outcome('last',2,1,1,1,2,-4,6),[0,4,-4,1,0,'end,save,image,area,transition,print'])
        with self.assertRaises(ValueError):outcome('stop',3,1,1,1,0,0,6)

    def test_hour(self):
        a,b,c=[path_name('Lab',2,datetime.fromisoformat('2026-12-29T'+t)) for t in ['01:00:00','01:59:59','02:00:00']]
        self.assertEqual(a,b)
        self.assertNotEqual(b,c)

    def test_whole_matrix(self):
        x=verify()
        self.assertEqual(x['counts'],dict(counter=720,log=1440,success=120,success_without_image=102))
        self.assertEqual(x['image_entries'],dict(tick=0,last=36,stop=18))
        self.assertEqual(x['pixel_200_200'],[2415919104,'#FF0000FF'])

