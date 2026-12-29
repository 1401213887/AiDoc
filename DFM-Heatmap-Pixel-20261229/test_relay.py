import unittest
import csv
import dfm_relay as r

class RelayTests(unittest.TestCase):
    def test_pixels(self):
        a,b=r.verify()['Memory']
        self.assertEqual((a['different_values'],a['different_colors']),(712,0))
        self.assertEqual((b['different_values'],b['different_colors']),(712,712))
        self.assertEqual(a['full'],[2415919104,'#FF0000FF'])
        self.assertEqual(b['first'],[1879048192,'#FFFF00FF'])

    def test_same_flat_distinct_png(self):
        got=r.compare_second_view(r.read('relay-collision.json'))
        self.assertEqual((got['direct'],got['filled'],got['changed']),(1,711,712))
        self.assertEqual(got['high'],[2415919104,'#FF0000FF'])
        self.assertEqual(got['low'],[1879048192,'#FFFF00FF'])
        self.assertTrue(got['same_flat_memory'])

    def test_control_other_readings(self):
        data=r.read('relay-collision.json')
        data['cases'][1]['input']['points'][3]['xy'][0]=120
        with self.assertRaisesRegex(ValueError,'仅允许改 B'):r.compare_second_view(data)

    def test_view_table(self):
        self.assertEqual(r.audit_view_table(),{'位置':60,'视角':84})

    def test_incomplete_flat(self):
        sample=r.read('relay-sample.json')['cases'][0]
        sample['projection'][2]['flat_memory']=2415919104
        with self.assertRaisesRegex(ValueError,'位置 2'):r.replay(sample)

    def test_wrong_view(self):
        sample=r.read('relay-sample.json')['cases'][1]
        sample['input']['points'][2]['views'].reverse()
        with self.assertRaisesRegex(ValueError,'位置 2'):r.replay(sample)

    def test_quality(self):
        for i in range(256):
            self.assertEqual(r.quality(i)[1],i if i<12 else 5)
            for c,q in [(0,0),(2,2),(4,4),(5,9),(6,5),(7,6),(9,8),(11,11),(12,5),(255,5)]:
                self.assertEqual(r.quality(i,c)[1],q)
        self.assertEqual(r.quality(256+2,260),(2,4))

    def test_feedback(self):
        for n in range(7):
            for ok in (True,False):
                for response in (True,False):
                    for success in (0,1,2,3):
                        got=r.feedback(ok,response,n,[success==i for i in range(1,4)])
                        expected=min(max(0,5-n),success or 3) if ok and response else 0
                        self.assertEqual(got['depths'],list(range(1,expected+1)))
                        self.assertFalse(got['pending'])
        self.assertEqual(r.feedback(True,True,4,[False])['counter'],6)
        self.assertTrue(r.feedback(True,True,0,[])['pending'])

    def test_limits(self):
        self.assertEqual(r.swatch(0,0),'#9500DAFF')
        self.assertEqual(r.swatch(0,0,'hd'),'#0000FFFF')
        self.assertEqual(r.swatch(0,10),'#00FF00FF')
        with self.assertRaises(ValueError):r.swatch(0,-1)

    def test_image_fields(self):
        with self.assertRaises(ValueError):r.image_fields('A','Lab',6,'a.png','20261229012345','demo')
        p,alias=r.image_fields('DC','Lab',1,'a.png','20261229012345','demo')
        self.assertEqual(alias,'Profile_1_Lab/DC/a.png')
        self.assertEqual(p['data']['pics'],[{'camera':'DC','worldname':'Profile_1_Lab','pic_name':'a.png'}])

    def test_historical_example(self):
        with (r.ROOT/'DFM-GDOC-2024.csv').open(encoding='utf-8-sig') as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),11)
        row=rows[2]
        self.assertEqual([int(row[i]) for i in ('低','中','高','超高','极高')],[140,140,200,300,390])
        colors=[r.palette([210],int(row[k]))[0].tobytes().hex() for k in ('高','超高')]
        self.assertEqual(colors,['ff0000ff','00ff00ff'])

if __name__=='__main__':unittest.main()
