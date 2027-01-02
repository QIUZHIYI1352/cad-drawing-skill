"""End-to-end regression tests for the general CAD assistant."""
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from unittest.mock import patch
from subprocess import CompletedProcess
from assistant import BASE, LIBRARY, read, plan, run, batch, validate, pack

def example(key):
    return read(BASE/'examples/recipes'/(key+'.json'))

class AssistantTests(unittest.TestCase):
    def test_chinese_requests(self):
        samples=['轴套外径60内径36长70','轴套装配，轴径30，轴长140，套外径58，套内径31，套长70',
            '请画一个L形支架，宽120，底长90，总高80，厚10，底孔直径12，孔距80，立孔直径32，孔高48',
            '阶梯轴 Φ28×42、Φ46×76、Φ34×50','长圆孔板160×90×12，槽长68，槽宽14，槽距46',
            '法兰，外径150，中心孔62，厚18，分布圆110，均布6个直径12的通孔，起始角0°',
            '带槽导向座，总长160，总宽86，总高40，底厚10，槽宽50，孔距120，孔径10',
            '双支座导轴总成，底板长240，底板宽120，板厚16，座厚24，座距144，孔心距板面60，轴径38，座孔径40，座宽60，安装孔径12，横向孔距204，纵向孔距90，导轴全长276',
            '矩形孔板 180×110×12，4列3行，列距44，行距35，孔径12']
        names=set()
        for sample in samples:
            result=plan(sample)
            self.assertEqual(result['state'],'READY',sample)
            spec=result['recipe']
            names.add(spec['name'])
            self.assertEqual(spec,example(spec['name']))
        self.assertEqual(names,set(read(LIBRARY)))

    def test_incomplete(self):
        for sample in ['轴套外径20内径10','轴套外径20内径10长30外径40','轴套外径20cm内径10长30',
                       '轴套外径20内径10长30带油槽','轴套外径20内径10长30°']:
            self.assertEqual(plan(sample)['state'],'NEEDS_INPUT')
        self.assertEqual(plan('轴套内径10长30',override={'OD':20})['state'],'READY')
        self.assertEqual(plan('双支座导轴总成')['state'],'NEEDS_INPUT')
        self.assertEqual(plan('蜗轮箱')['state'],'DESIGN_REQUIRED')

    def test_unknown_params(self):
        with self.assertRaisesRegex(ValueError,'未知参数'):
            plan(spec=example('guide-fork'),override={'Length':400})
        with self.assertRaisesRegex(ValueError,'约束'):
            plan(spec=example('guide-fork'),override={'Pitch':200})

    def test_expressions(self):
        for expr in ['open("x")','D**2','__import__("os")','1e109','(1).__class__']:
            spec=example('guide-fork')
            spec['parts'][0]['features'][0]['size'][0]=expr
            with self.assertRaises(ValueError):
                validate(spec)

    def test_variant_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'jobs'
            path=Path(tmp)/'series.csv'
            for lines in ['../x,100','a,100\nA,120','a,180\nb,20']:
                path.write_text('id,L\n'+lines)
                with self.assertRaises(ValueError):
                    batch(example('guide-fork'),path,dest)
                self.assertFalse(dest.exists())

    def test_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec=example('twin-support')
            with ZipFile(pack(Path(tmp),spec)) as z:
                self.assertEqual(json.loads(z.read('cad-twin-support/assets/saved.json')),spec)
                self.assertIn('cad-twin-support/SKILL.md',z.namelist())
                self.assertIn('cad-twin-support/scripts/solid/signoff.py',z.namelist())
                self.assertNotIn('cad-twin-support/scripts/run_tests.py',z.namelist())
                self.assertFalse(any('recipes.json' in k or '__pycache__' in k for k in z.namelist()))

    def test_batch_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'work'
            src=BASE/'examples/recipes/variants.csv'
            result=batch(example('guide-fork'),src,dest,preview=True)
            self.assertEqual(result['state'],'READY')
            self.assertEqual([v['parameters']['L'] for v in result['results']],[150,200])
            self.assertFalse(dest.exists())
            path=Path(tmp)/'bad.csv'
            path.write_text('id,L\nA,18\nB,xxx\nC,50\n')
            with self.assertRaisesRegex(ValueError,'第 2 行.*第 3 行.*第 4 行'):
                batch(example('guide-fork'),path,dest)
            self.assertFalse(dest.exists())

    def test_missing_generator(self):
        result=CompletedProcess([],1,'',"ModuleNotFoundError: No module named 'shapely'")
        with tempfile.TemporaryDirectory() as tmp, patch('assistant.subprocess.run',return_value=result):
            dest=Path(tmp)/'work'
            with self.assertRaisesRegex(ValueError,'shapely'):
                run(example('flange'),dest)
            self.assertIn('shapely',read(dest/'gate.json')['reason'])
            self.assertFalse((dest/'pending').exists())

    def test_grid_witness(self):
        for key,index,value in [('guide-fork',2,30),('grid-plate',0,19),('slotted-plate',1,9)]:
            spec=example(key)
            spec['dimensions'][index][4]=value
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'未对准阵列'):
                validate(spec)

    def test_array_clearance(self):
        for key,params in [('flange',{'N':40}),('flange',{'N':6,'PCD':100,'OD':180,'ID':20,'D':50}),
                           ('grid-plate',{'PX':12}),('slotted-plate',{'P':14})]:
            spec=example(key)
            spec['params'].update(params)
            spec.pop('rules')
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'相切'):
                validate(spec)

    def test_bad_profile_plan(self):
        spec=example('guide-fork')
        spec['parts'][0]['features'][0].update(shape='profile',
            size=[[[0,0],['L','W'],[0,'W'],['L',0]],'H'])
        with self.assertRaisesRegex(ValueError,'自交'):
            plan(spec=spec)

    def test_interference(self):
        spec=example('shaft-sleeve')
        spec.pop('rules')
        spec['params']['D']=34
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)/'bad'
            with self.assertRaisesRegex(ValueError,'干涉'):
                run(spec,job)
            self.assertEqual(read(job/'gate.json')['state'],'BLOCKED')
            self.assertEqual(len(read(job/'interference.json')['clashes']),1)
            self.assertFalse((job/'pending').exists())
            self.assertFalse(any(job.rglob('*.zip')))

    def test_missing_dimensions(self):
        spec=example('guide-fork')
        spec['dimensions']=[]
        with self.assertRaisesRegex(ValueError,'漏标'):
            validate(spec)

    def test_offset_hole_label(self):
        spec=example('guide-fork')
        spec['dimensions'][-1][4]=30
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)/'offset'
            with self.assertRaisesRegex(ValueError,'引出基准'):
                run(spec,job)
            self.assertFalse((job/'delivery').exists())

    def test_fabricated_dimension(self):
        spec=example('guide-fork')
        spec['dimensions'].append(['front','h',0,53,0,''])
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)/'wrong'
            with self.assertRaisesRegex(ValueError,'回读偏差'):
                run(spec,job)
            self.assertFalse((job/'delivery').exists())

if __name__=='__main__':
    unittest.main(verbosity=2)
