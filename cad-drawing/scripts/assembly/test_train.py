"""Numerical anchors for RD-012, independent of the drafting process."""
import unittest
from train import configure,analyse
from copy import deepcopy
from subprocess import run
from tempfile import TemporaryDirectory
from pathlib import Path
import sys

class Family(unittest.TestCase):
    def test_values(self):
        for rev,z,ratio,pitch,contact in [
          ('C1',[20,80,24,72],'12',[50,200,84,252],[1.691292,1.706752]),
          ('C2',[25,75,24,72],'9',[62.5,187.5,84,252],[1.714426,1.706752]),
          ('C3',[25,75,27,69],'23/3',[62.5,187.5,94.5,241.5],[1.714426,1.717633])]:
            params=deepcopy(configure())
            params['revision']=rev
            for i,stage in enumerate(params['stages']):
                stage['z']=z[i*2:i*2+2]
            result=analyse(params)
            self.assertEqual(result['ratio'],ratio)
            self.assertEqual([s['center'] for s in result['stages']],[125,168])
            self.assertEqual([v for s in result['stages'] for v in s['pitch']],pitch)
            for expected,stage in zip(contact,result['stages']):
                self.assertTrue(1 < stage['contact'] < 2)
                self.assertAlmostEqual(stage['contact'],expected,places=5)

    def test_refuse_invalid(self):
        for z,reason in [([20,81,24,72],'中心距'),([21,79,24,72],'尚无'),([17,83,24,72],'至少')]:
            with TemporaryDirectory() as temp:
                job=Path(temp)/'job'
                ret=run([sys.executable,str(Path(__file__).with_name('build.py')),str(job),
                         '--teeth',*map(str,z)],capture_output=True,text=True)
                self.assertEqual(ret.returncode,2)
                self.assertIn(reason,ret.stderr)
                self.assertFalse(job.exists())

    def test_interference(self):
        params=deepcopy(configure())
        params['gear_seats'][0]=50
        with self.assertRaisesRegex(ValueError,'键槽'):
            analyse(params)

if __name__=='__main__':unittest.main(verbosity=2)
