import sys
sys.path.append("/usr/lib/freecad/lib")
import os, json, traceback
import FreeCAD as App
result={'version':App.Version()[:3]}
root=os.environ['CAD_CHECK_DIR']
try:
    import Part, Mesh, Import
    pref=App.ParamGet("User parameter:BaseApp/Preferences/Mod/Draft")
    pref.SetBool("dxfUseDraftVisGroups",False)
    pref.SetBool("groupLayers", False)
    pref.SetBool("dxfCreatePart",True)
    doc=App.newDocument('Sheet')
    Import.readDXF(os.path.join(root,"assembly-lines.dxf"))
    doc.recompute()
    shapes=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
    result['DXF_shapes']=len(shapes)
    if not shapes or any(not o.Shape.isValid() for o in shapes):
        raise ValueError('invalid DXF import')
    if os.path.isfile(os.path.join(root,'model.step')):
        part=Part.read(os.path.join(root,'model.step'))
        result['STEP_solids']=len(part.Solids)
        if not part.isValid() or len(part.Solids)!=int(os.environ["EXPECTED_N"]):
            raise ValueError('invalid STEP import')
    if os.path.isfile(os.path.join(root,'model.stl')):
        mesh=Mesh.Mesh(os.path.join(root,'model.stl'))
        result['STL_faces']=mesh.CountFacets
        if not mesh.isSolid():
            raise ValueError('invalid STL import')
    result['ok']=True
except BaseException:
    result['error']=traceback.format_exc()
with open(os.path.join(root,'freecad.json'),'w') as stream:
    json.dump(result,stream,indent=2)
sys.exit(0 if result.get('ok') else 1)
