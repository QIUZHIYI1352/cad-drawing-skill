"""Check the import path with external STEP data and a real failing assembly."""
import unittest, tempfile, subprocess
from core import *
from projection import cut, project

class SolidTests(unittest.TestCase):
    def test_fresh_freecad_report(self):
        from unittest.mock import patch
        from build import fc
        with tempfile.TemporaryDirectory() as tmp, patch('build.shutil.which',return_value='freecadcmd'), \
                patch('build.subprocess.run') as run:
            root=Path(tmp)
            report=root/'freecad.json'
            good=dict(ok=True,DXF_shapes=10,STEP_solids=1)
            write(report,good)
            run.return_value.returncode=0
            with self.assertRaisesRegex(ValueError,'本次报告'):fc(root,1)
            def simulate(*args,**kwargs):
                write(report,good)
                return subprocess.CompletedProcess(args,code)
            run.side_effect=simulate
            code=1
            with self.assertRaisesRegex(ValueError,'运行失败'):fc(root,1)
            code=0
            self.assertIn('10 个形状',fc(root,1))

    def test_empty_hatching_blocked(self):
        from unittest.mock import patch
        from linework import expand
        import ezdxf
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            doc=ezdxf.new('R2010')
            hatch=doc.modelspace().add_hatch()
            hatch.paths.add_polyline_path([(0,0),(10,0),(10,10),(0,10)],is_closed=True)
            doc.saveas(root/'assembly.dxf')
            with patch('linework.hatch_entity',return_value=[]):
                with self.assertRaisesRegex(ValueError,'有效线段'):expand(root)
            self.assertFalse((root/'assembly-lines.dxf').exists())

    def test_blocked_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            assembly=cq.Assembly(name='BearingBlock')
            assembly.add(cq.Workplane().box(125,45,72).cut(cq.Workplane('XZ').circle(20).extrude(60,both=True)),name='block')
            assembly.add(cq.Workplane('XZ').circle(19).circle(12.5).extrude(38,both=True).translate((3,0,0)),name='bush')
            assembly.add(cq.Workplane('XZ').circle(12).extrude(63,both=True),name='axle')
            bad=root/'fault.step';assembly.export(str(bad))
            job=root/'job'
            result=subprocess.run([sys.executable,str(Path(__file__).with_name('build.py')),str(job),'--step',str(bad)],capture_output=True)
            self.assertEqual(result.returncode,2)
            self.assertEqual(read(job/'gate.json')['state'],'BLOCKED')
            self.assertEqual(len(read(job/'interference.json')['clashes']),2)
            self.assertFalse(any(job.rglob('*.dxf')))
            self.assertFalse((job/'delivery').exists())
    def test_hole(self):
        part=cq.Workplane('XY').circle(25).circle(13).extrude(10).val()
        _,zones=cut({'ring':part},'plan',5,False)
        self.assertEqual(len(zones),1)
        self.assertEqual(len(zones[0][2]),2)
        self.assertAlmostEqual(zones[0][1],math.pi*(25**2-13**2),places=5)
    def test_auto_cut(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=cq.Solid.makeBox(30,25,10)
            items={'lo':a,'hi':a.translate((0,0,30))}
            result=project(items,Path(tmp),False)
            self.assertIn(result['z'],[5,35])
            with self.assertRaisesRegex(ValueError,'剖面未切中'):cut(items,'plan',20,False)
    def test_noncollision(self):
        a=cq.Solid.makeBox(10,10,10)
        for delta in [10.,10.5]:
            self.assertFalse(clash({'a':a,'b':a.translate((delta,0,0))})['clashes'])
        with self.assertRaisesRegex(ValueError,'干涉'):
            clash({'a':a,'b':a.translate((9.9,0,0))})
if __name__=='__main__':unittest.main(verbosity=2)
