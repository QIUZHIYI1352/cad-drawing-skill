"""Run from the skill folder with python scripts/test_cad.py."""
import tempfile,unittest
from pathlib import Path
import ezdxf
import cad
from parts import parameters,design
from checks import validate
from drawing import draw

class Gates(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.t=cad.read(cad.TEMPLATE)
        self.raw=cad.read(cad.BASE/'examples/plate.json')|{'formats':['DXF']}
        self.p=parameters(self.raw,self.t)

    def build(self,changes):
        path=self.root/'source.json'
        cad.write(path,self.raw|changes)
        job=self.root/'run'
        cad.build(path,job)
        return job

    def test_missing_and_invalid(self):
        raw=self.raw.copy()
        del raw['pitch_y']
        for values in [raw,self.raw|{'nx':True},self.raw|{'ny':1},self.raw|{'unit':'in'},
                       self.raw|{'formats':['DWG']},self.raw|{'length':4}]:
            with self.assertRaises(ValueError):
                parameters(values,self.t)

    def test_bad_holes(self):
        for changes in [{'pitch_y':12},{'pitch_x':62}]:
            with self.assertRaises(ValueError):
                design(self.p|changes)

    def test_block_before_generation(self):
        job=self.build({'pitch_x':62})
        self.assertEqual(cad.read(job/'gate.json')['state'],'BLOCKED')
        self.assertFalse(any(job.rglob('*.dxf')))

    def test_exhausted(self):
        job=self.build({'width':400,'scale':1})
        self.assertEqual(len(cad.read(job/'repairs.json')),4)
        self.assertFalse((job/'delivery').exists())
        self.assertFalse(any(job.rglob('*.dxf')))
        with self.assertRaises(ValueError):
            cad.release(job,'blocked test no delivery')

    def test_negative_review(self):
        job=self.build({})
        self.assertEqual(cad.read(job/'gate.json')['state'],'REVIEW')
        with self.assertRaisesRegex(ValueError,'签注'):
            cad.release(job,'复核不通过，本图缺少孔径与孔距，禁止交付')
        self.assertFalse((job/'delivery').exists())

    def test_retry_and_changed_file(self):
        job=self.build({'width':320})
        self.assertEqual(cad.read(job/'gate.json')['state'],'REVIEW')
        self.assertEqual(cad.read(job/'pending/repairs.json')[-1]['比例'],'1:2')
        (job/'pending/drawing.dxf').write_text('corrupt')
        with self.assertRaises(ValueError):
            cad.release(job,'tampered test no delivery')
        self.assertFalse((job/'delivery').exists())

    def test_step_hidden_projection(self):
        from step_projection import check_front
        from parts import solid
        for name, count in [('plate',8),('flange',10)]:
            p=parameters(cad.read(cad.BASE/f'examples/{name}.json')|{'formats':['STEP']},self.t)
            rec=cad.comparison([])
            project,_=solid(p,self.root,rec)
            path=self.root/'drawing.dxf'
            draw(p,self.t,1,14,project,path)
            fy=self.t['front_y']-self.t['origin'][1]
            doc=ezdxf.readfile(path)
            self.assertEqual(check_front(self.root/'model.step',doc,fy,rec)['独立通孔隐藏边'],count)
            edges=doc.modelspace().query('LINE[layer=="HIDDEN"]')
            edges[0].translate(.002,0,0)
            with self.assertRaises(ValueError):
                check_front(self.root/'model.step',doc,fy,rec)
            doc.modelspace().delete_entity(edges[-1])
            with self.assertRaises(ValueError):
                check_front(self.root/'model.step',doc,fy,rec)

    def test_invisible_or_misplaced_entities(self):
        def corrupt(doc,fault):
            ms=doc.modelspace()
            dim=ms.query('DIMENSION')[0]
            if fault=='hole':ms.query('CIRCLE')[0].dxf.invisible=1
            if fault=='plot':doc.layers.get('OUTLINE').dxf.plot=0
            if fault=='center':ms.query('LINE[layer=="CENTER"]')[0].translate(0,1,0)
            if fault=='override':dim.dxf.text='999'
            if fault=='extra':ms.add_circle((0,0),3,dxfattribs={'layer':'HIDDEN'})
            if fault=='dimtext':dim.get_geometry_block().query('MTEXT')[0].dxf.invisible=1
        path=self.root/'drawing.dxf'
        for fault in ['hole','plot','center','override','extra','dimtext']:
            with self.subTest(fault=fault):
                draw(self.p,self.t,1,14,None,path)
                doc=ezdxf.readfile(path)
                corrupt(doc,fault)
                doc.saveas(path)
                with self.assertRaises(ValueError):
                    validate(self.root,self.p,self.t,1,cad.comparison([]))

    def test_corrupted_entities(self):
        for fault in ['open','duplicate','label','diameter','dim','style','overlap','outside']:
            with self.subTest(fault=fault):
                path=self.root/'drawing.dxf'
                draw(self.p,self.t,1,14,None,path)
                doc=ezdxf.readfile(path)
                ms=doc.modelspace()
                if fault=='open': ms.query('LWPOLYLINE[layer=="OUTLINE"]')[0].closed=False
                if fault=='duplicate': ms.add_entity(ms.query('CIRCLE')[0].copy())
                if fault=='label': ms.query('TEXT')[0].dxf.text='WRONG'
                if fault=='diameter': ms.query('CIRCLE')[0].dxf.radius+=0.001
                if fault=='dim': ms.delete_entity(ms.query('DIMENSION')[0])
                if fault=='style': doc.layers.get('OUTLINE').dxf.color=1
                if fault=='overlap': ms.add_entity(ms.query('LINE[layer=="CENTER"]')[0].copy())
                if fault=='outside': ms.query('TEXT')[0].translate(1111,0,0)
                doc.saveas(path)
                with self.assertRaises(ValueError):
                    validate(self.root,self.p,self.t,1,cad.comparison([]))

if __name__=='__main__':
    unittest.main(verbosity=2)
