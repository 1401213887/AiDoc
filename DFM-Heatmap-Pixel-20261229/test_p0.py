from dfm_p0 import *
import unittest

def load(s):
    return json.loads((HERE/s).read_text('utf-8-sig'))

class TestP0(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(report(load('p0-input.json')),load('p0-output.json'))
    def test_rt(self):
        self.assertEqual(rt_time(0,14000,17000,[100,200,700])['ms'],13)
        self.assertEqual(rt_time(0,4000,9000,[2000,2000,0])['ticks'],9000)
        self.assertEqual(rt_time(2**32-4000,4000,8000,[2,3,4])['ticks'],7991)
    def test_query(self):
        src=load('p0-input.json')['gl']
        self.assertEqual(gl_time(**src),dict(path=[0,3],chosen=3,delta=12000340,ticks=12000,ms=12.))
        src['issued']=1
        self.assertIsNone(gl_time(**src)['chosen'])
        src['issued']=4
        src['slots'][3]=[9999,1000]
        self.assertEqual(gl_time(**src)['ms'],19.)
    def test_overlap(self):
        v=list(classes(load('p0-input.json')['counts']).values())
        self.assertEqual(v,[19,5,0,0,0,5,11,0,0,0,8,0,12,0,2])
        self.assertEqual(stat_value({'ABC':12,'aB':4,'xA':7},['A','AB',''],False),16)
        self.assertEqual(stat_value({'A':20,'B':3},['A','B','Z'],True),3)
        self.assertEqual(stat_value({'a':2**63-1,'a1':2},['a'],False),1-2**63)
    def test_pause(self):
        self.assertEqual(state5(2,96)['counter'],-94)
        self.assertEqual(state5(2,9,stop=1,capture=2)['cursor'],7)
        self.assertEqual(state5(2,9,stop=1,step=1,capture=8),
                         dict(state=5,counter=-7,cursor=8,admitted=9,step=1,first=[2,1,0,-1,-2]))
        self.assertEqual(state5(-2**31,1)['counter'],2**31-1)
    def test_ordinary(self):
        self.assertEqual(pixel(0,10)['RGBA'],'#00FF00FF')
        self.assertEqual(pixel(12,10)['RGBA'],'#9500DAFF')
        self.assertEqual(pixel(12,10,'hd')['RGBA'],'#FF0000FF')
        self.assertFalse(ratios(0,0)['reached'])
        self.assertTrue(ratios(10,10)['reached'])
        r=ratios(12,10)
        self.assertEqual(r['exceeded'],float(F(.2)))
        self.assertNotEqual(r['exceeded'],float(F(r['ratio']-1)))
    def test_special(self):
        ps=[[18,14],[9,11]]
        for p,k,x,y in [(ps,'mobile','#FEFF00FF','#FF0000FF'),(ps[::-1],'mobile','#FE0001FF','#FE0000FF'),
                        (ps,'hd','#00FF00FF','#FFFF00FF'),(ps[::-1],'hd','#FF00FDFF','#FF0000FF')]:
            results=supplied_pair(p,10,k)
            self.assertEqual([v['RGBA'] for v in results.values()],[x,y])
if __name__=='__main__':
    unittest.main()

