from core import *
import subprocess,shutil
def preview(root,items):
    if not shutil.which('blender'):return
    mesh=root/'mesh'
    mesh.mkdir()
    for row in read(root/'parts.json'):
        if row['cover']:continue
        n=row['name']
        items[n].exportStl(str(mesh/(n+'.stl')),tolerance=.025,relative=False,angularTolerance=.10,parallel=False)
    with (root/'render.log').open('wb') as f:
        subprocess.run(['blender','-b','--factory-startup','-t','2','--python-exit-code','1','-P',str(Path(__file__).with_name('render.py')),'--',str(root)],stdout=f,stderr=subprocess.STDOUT,check=True)
    shutil.rmtree(mesh)
    demand((root/'open.png').stat().st_size>10000,'装配预览失败')
if __name__=='__main__':
    root=Path(sys.argv[1])
    preview(root,load(root,True))
