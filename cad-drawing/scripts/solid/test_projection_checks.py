"""Regression fixtures for drawing defects found in the RD-012 review."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import ezdxf

from projection_checks import check_plot, projected_edges, remove_retraced_curves


class ProjectionChecks(unittest.TestCase):
    def setUp(self):
        self.doc = ezdxf.new()
        self.ms = self.doc.modelspace()
        self.views = {name: {'edges': []} for name in ('front','plan','side')}
        self.style = {'views': {name: (0,0) for name in self.views}, 'scale': 1}
        self.layer = {'layer':'OUTLINE'}

    def test_split_projection(self):
        self.views['front']['edges'] = [['L',(0,0),(470,0)]]
        self.ms.add_line((0,0),(200,0),dxfattribs=self.layer)
        tail = self.ms.add_line((200,0),(470,0),dxfattribs=self.layer)
        self.assertEqual(projected_edges(self.ms,self.views,self.style,False),1)
        self.ms.delete_entity(tail)
        with self.assertRaisesRegex(ValueError,'投影边缺失'):
            projected_edges(self.ms,self.views,self.style,False)

    def test_partial_overlap(self):
        self.ms.add_lwpolyline([(0,0),(2,3),(4,6)],dxfattribs=self.layer)
        self.ms.add_lwpolyline([(2,3),(4,6),(6,7)],dxfattribs=self.layer)
        with self.assertRaisesRegex(ValueError,'局部重叠'):
            projected_edges(self.ms,self.views,self.style,False)

    def test_retraced_subset(self):
        for n in (3,4):
            self.ms.add_lwpolyline([(0,0),(1,2),(2,3),(4,4)][:n],dxfattribs=self.layer)
        self.assertEqual(remove_retraced_curves(self.ms),1)
        self.assertEqual(len(self.ms.query('LWPOLYLINE')[0]),4)

    def test_mount_witness(self):
        self.doc.appids.add('RD')
        e=self.ms.add_linear_dim(base=(-109,0),p1=(0,-82),p2=(0,82),angle=90).dimension
        e.set_xdata('RD',[(1000,'plan'),(1000,'mount-y')])
        self.views['mount_centers']=[(-78,-82),(-78,82),(468,-82),(468,82)]
        self.assertEqual(e.get_measurement(),164)
        with self.assertRaisesRegex(ValueError,'左列孔心'):
            projected_edges(self.ms,self.views,self.style,True)

    def test_scaled_feature_witness(self):
        self.doc.appids.add('RD')
        self.style.update(scale=0.5)
        self.style['views']['plan']=(350,222)
        self.views['generated']={'dims':[['plan','h',-60,60,0,'']]}
        e=self.ms.add_linear_dim(base=(0,270),p1=(320,222),p2=(380,222),text='<>').dimension
        e.set_xdata('RD',[(1000,'plan'),(1000,'feature-0')])
        projected_edges(self.ms,self.views,self.style,False)
        e.dxf.defpoint2=(320,237)
        e.dxf.defpoint3=(380,237)
        self.assertEqual(e.get_measurement(),60)
        with self.assertRaisesRegex(ValueError,'引出点偏移'):
            projected_edges(self.ms,self.views,self.style,False)

    def test_mismatched_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'job'
            path.mkdir()
            self.doc.styles.add('CN',font='sans')
            shutil.copyfile(Path(__file__).resolve().parents[2]/'assets/a0-step.json',path/'template.json')
            self.ms.add_line((10,10),(50,50))
            self.doc.saveas(path/'assembly.dxf')
            subprocess.run([sys.executable,str(Path(__file__).with_name('plot.py')),str(path)],check=True)
            check_plot(path)
            self.ms.add_circle((30,40),10)
            self.doc.saveas(path/'assembly.dxf')
            with self.assertRaisesRegex(ValueError,'PDF'):
                check_plot(path)


if __name__=='__main__':
    unittest.main(verbosity=2)
