"""End-to-end regression tests for the general CAD assistant."""
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from assistant import BASE, LIBRARY, read, plan, run, batch, validate, pack

def example(key):
    return read(BASE/'examples/recipes'/(key+'.json'))

class AssistantTests(unittest.TestCase):
    def test_chinese_requests(self):
        samples=['轴套外径60内径36长70','轴套装配，轴径30，轴长140，套外径58，套内径31，套长70',
            '请画一个L形支架，宽120，底长90，总高80，厚10，底孔直径12，孔距80，立孔直径32，孔高48',
            '阶梯轴 Φ28×42、Φ46×76、Φ34×50','长圆孔板160×90×12，槽长68，槽宽14，槽距46',
            '法兰，外径150，中心孔62，厚18，分布圆110，均布6个直径12的通孔，起始角0°',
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
        self.assertEqual(plan('双支座导轴总成')['state'],'DESIGN_REQUIRED')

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
                self.assertFalse(any('recipes.json' in k or '__pycache__' in k for k in z.namelist()))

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
