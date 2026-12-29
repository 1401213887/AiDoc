import unittest,json
from dfm_pixel import *
def load(n):return json.loads((HERE/n).read_text(encoding='utf-8-sig'))
class TestDFM(unittest.TestCase):
    def test_drawcall(self):
        s,v,d,rgba=calculate(load('example.json'))
        self.assertEqual((s['size'],s['source_pixels'],s['filled']),([1024,1024],4,2661))
        self.assertEqual([x['RGBA'] for x in s['pixels']],['#FF0000FF','#FF0000FF','#9500DAFF','#9500DAFF','#FFFF00FF','#00FF00FF','#9500DAFF','#00000000','#00000000'])
        self.assertEqual([x['ring'] for x in s['pixels']],[0,1,4,0,0,0,20,-1,-1])
        self.assertEqual(s['pixels'][0]['index'],205000)
        self.assertTrue(all(s['events'][i].get('excluded') for i in [0,1,7]))
    def test_memory(self):
        s,v,d,rgba=calculate(load('memory.json'))
        self.assertEqual((v[200,200],s['pixels'][0]['ratio'],s['filled']),(2415919104,1.125,2007))
        self.assertEqual(v[200,204],2684354560)
        self.assertEqual(rawvalue('AvailablePhysical',dict(MemAvailable_kB=0,MemFree_kB=29,Cached_kB=10,physical_cap_bytes=30000)),30000)
        self.assertEqual(rawvalue('UsedPhysical',{'ue4.getUsedMemory':6,'VmRSS_kB':13}),6144)
        self.assertEqual(rawvalue('MeshMemorySize',dict(accumulated_bytes=3071)),2)
    def test_position(self):
        self.assertEqual(rawvalue('StreamingTime',dict(load_begin=1.25,first_visible_ready=2.75)),1.5)
        self.assertEqual(getvalue({'position':{'raw':dict(load_begin=10000000,first_visible_ready=10000000.125)}},'StreamingTime'),0)
        self.assertEqual(getvalue(dict(views=[]),'GPUTime'),0)
        self.assertEqual(getvalue(dict(views=[dict(GPUTime=-1),dict(GPUTime=-2)]),'GPUTime'),0)
        for n in special:self.assertEqual(getvalue({},n),0)
        with self.assertRaises(KeyError):getvalue({'views':[{}]},'BasePassDrawCallNum')
    def test_thresholds(self):
        cases=[('mobile',False,['00ff00','ffff00','ffff00','ff0000','9500da','9500da','9500da','9500da']),
               ('hd',False,['00ff00','00ff00','00ff00','ffff00','ff0000','ff00ff','0000ff','0000ff'])]
        for kind,g,expected in cases:
            colors,_=palette([0,240,270,300,360,420,600,30001],300,kind,g)
            self.assertEqual([c[:3].tobytes().hex() for c in colors],expected)
        self.assertEqual(palette([270],300,gradient=True)[0][0].tobytes().hex(),'feff00ff')
        self.assertTrue((palette([0,2],0)[0]==[149,0,218,255]).all())
        with self.assertRaises(ValueError):palette([1],-1)
    def test_geometry(self):
        for dim in [(1025,1025),(0,100),(0.5,20)]:
            with self.assertRaises(ValueError):geometry(np.array([[0,0],dim],'f4'))
        g=geometry(np.array([[-5,-10],[507,502]],'f4'))
        for p in [(-5,0),(507,0),(0,-10),(0,502)]:self.assertIsNone(project(np.array(p,'f4'),g))
        self.assertEqual(project(np.array([0,0],'f4'),g),(20,10))
        self.assertEqual(to_f32((1<<63)+(1<<39)+1),np.nextafter(F(1<<63),F(np.inf)))
    def test_all(self):
        self.assertEqual(len(fields),144)
        for name,(scope,t) in fields.items():
            self.assertEqual(getvalue(dict(position={name:1},views=[{name:3},{name:2}]),name),1 if scope=='位置' else 3)
    def test_fill(self):
        rng=np.random.default_rng(4)
        for r in [0,1,4,20]:
            a=rng.integers(-20,3,size=(9,12)).astype('f4');a[a<0]=-1
            arr,ring=propagate(a,r)
            for y,x in np.ndindex(arr.shape):
                q,z=max([(-max(abs(i-y),abs(j-x)),a[i,j]) for i,j in np.argwhere(a>=0) if max(abs(i-y),abs(j-x))<=r],default=(1,-1))
                self.assertEqual((arr[y,x],ring[y,x]),(z,-q))
    def test_producer_inputs(self):
        source={'SP+'+str(i):i+500 for i in range(0,1500,4)}
        for a,b in counts.values():source['SP+'+str(a)]=b+710
        source.update({'w20':25,'GNumPVSCulledInvisibleLevels':35,'GNumPVSCulledUnloadedLevels':22,
           'accepted_components':[[8,0],[1,1],[0,0]],'lod_inputs':[258,3],'MemAvailable_kB':1000,
           'VmRSS_kB':44,'load_begin':12,'first_visible_ready':13,'accumulated_texels':2<<20,'accumulated_bytes':2<<20})
        for block,k in stream_offsets.values():source[f'block{block}+{k}']=2**32+97
        with (HERE/'DFM-metrics.csv').open(encoding='utf-8-sig') as f:
            prod={r[1] for r in list(csv.reader(f))[1:] if r[4]}
        self.assertEqual(len(prod),52)
        for n in prod:
            self.assertIsNotNone(reading(rawvalue(n,source),fields[n][1]))
        for name,expected in {'HISMComponentNum':1,'HISMInstanceNum':9,'LoadedLevelNum':210,'MeshLODCount':5,
            'LevelPVSCullingCount':57,'PhysicsNumActors':1216,'PhysicsNumShapes':1376,'RequiredTexturePool':97,
            'ResidentMeshMem':2**32+97}.items():self.assertEqual(rawvalue(name,source),expected)
        self.assertEqual(rawvalue('PhysicsNumShapes',{'empty_actor_list':True}),0)
    def test_status_line(self):
        c=load('memory.json')
        for p in c['points']:
            for v in p.get('views',[]):
                n=v['raw']['VmRSS_kB']
                v['raw']={'status':f'Name: sample\nVmRSS:\t {n:8d} kB\n'}
        self.assertEqual(calculate(c)[0],calculate(load('memory.json'))[0])
        self.assertEqual(vmrss_status('VmRSS: 3 kB'),0)
    def test_overlay(self):
        from dfm_overlay import crop_bounds,overlay
        self.assertEqual(crop_bounds([[0,0],[100,100]],[[40,40],[60,60]],[200,200]),(60,60,140,140))
        heat=np.array([[[255,0,0,255],[0,0,0,0]]],dtype='u1')
        bg=np.array([[[0,0,255,255],[70,80,90,20]]],dtype='u1')
        self.assertEqual(overlay(heat,bg,.5).tolist(),[[[188,0,188,255],[70,80,90,20]]])
        self.assertEqual(overlay(heat,[[40,56]],0).tolist(),[[[255,0,0,255],[56,56,56,255]]])
    def test_scope(self):
        c=load('producer_inputs.json')
        self.assertEqual(rawvalue('LoadedLevelNum',c['LoadedLevelNum']['raw']),3)
        self.assertEqual(rawvalue('LightMapNum',c['LightMapNum']['raw']),2)
        self.assertEqual(rawvalue('LightMapSize',c['LightMapSize']['raw']),2)
        for n in ['TotleMemorySize','MeshMemorySize','MeshLODCount']:
            self.assertEqual(rawvalue(n,{'hd_collect_fresh':True}),0)
    def test_actor_shapes(self):
        src=load('physics-input.json')
        self.assertEqual(physics_counts(src['raw']),src['fields'])
        sc=src['raw']
        for actor in sc['static_actors']+sc['dynamic_actors']:
            for sh in actor:
                if sh['type'] in (4,5):sh['scale']=[-1,1,1]
        p=physics_counts(sc)
        self.assertEqual((p['PhysicsNumConvexFaces'],p['PhysicsNumTriangleFaces']),(0,105))
    def test_report(self):
        from dfm_report import single_view,point
        c=load('report-example.json')
        self.assertEqual(single_view(c['nested']),c['flat'])
        name='BasePassDrawCallNum'
        self.assertEqual(getvalue(point(c['nested']),name),330)
        self.assertEqual(getvalue(point(c['flat'],[100,100]),name),210)
        with self.assertRaises(ValueError):point(c['flat'])
        self.assertEqual(single_view(dict(DetailInfos=[])),{})
    def test_matrix(self):
        c=load('producer_inputs.json')
        with (HERE/'DFM-pixel-cases.csv').open(encoding='utf-8-sig') as f:
            matrix=list(csv.reader(f))[1:]
        self.assertEqual(len(matrix),52)
        self.assertEqual({r[0] for r in matrix},set(c))
        for n,scope,word,value,reference,kind,q,ratio,color,*rest in matrix:
            v=rawvalue(n,c[n]['raw'])
            self.assertEqual(v,c[n]['value'],n)
            self.assertEqual(float(word),v,n)
            self.assertEqual(to_f32(v),float(value),n)
            rgba,r=palette([v],float(reference),kind)
            self.assertEqual(r[0],float(ratio),n)
            self.assertEqual('#'+bytes(rgba[0]).hex().upper(),color,n)
if __name__=='__main__':unittest.main()

