"""Independent XZ checks for cylindrical through holes, using OCCT exact HLR.

Supported solids are axis-aligned flanges and plates. Resolve outlines and
hard edges separately: a cylinder seam can coincide with a silhouette.
"""
from parts import EPS, require


def extract_front(shape):
    import cadquery as cq
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCP.BRepLib import BRepLib

    axes = gp_Ax2(gp_Pnt(), gp_Dir(0, -1, 0), gp_Dir(1, 0, 0))
    engine = HLRBRep_Algo()
    engine.Add(shape.wrapped)
    engine.Projector(HLRAlgo_Projector(axes))
    engine.Update()
    engine.Hide()
    edges = HLRBRep_HLRToShape(engine)

    def upright(methods):
        results = []
        for getter in methods:
            raw = getter()
            if raw.IsNull():
                continue
            BRepLib.BuildCurves3d_s(raw)
            for e in cq.Shape.cast(raw).Edges():
                a, b = e.startPoint(), e.endPoint()
                if abs(a.y - b.y) < 1e-8:
                    continue
                require(abs(a.x - b.x) < EPS and abs(e.positionAt(.5).x - a.x) < EPS,
                        'STEP 投影含非竖直侧边，超出通孔模板范围')
                results.append((a.x, min(a.y, b.y), max(a.y, b.y)))
        merged = []
        for v in sorted(results):
            if not merged or max(abs(i-j) for i,j in zip(v, merged[-1])) > 1e-8:
                merged.append(v)
        return merged

    visible = upright([edges.VCompound, edges.OutLineVCompound])
    hidden = upright([edges.HCompound, edges.OutLineHCompound])
    # External silhouette takes precedence over coincident rear walls.
    inside = [v for v in hidden if not any(
        max(abs(i-j) for i,j in zip(v,w)) < 1e-8 for w in visible)]
    return visible, inside


def check_front(path, doc, fy, record):
    import cadquery as cq
    shape = cq.importers.importStep(str(path)).val()
    visible, hidden = extract_front(shape)
    ms = doc.modelspace()
    front = list(ms.query('LWPOLYLINE[layer=="OUTLINE"]'))[-1]
    xs, ys = zip(*front.get_points('xy'))
    actual = []
    for line in ms.query('LINE[layer=="HIDDEN"]'):
        a,b = line.dxf.start, line.dxf.end
        require(abs(a.x-b.x) <= EPS,'前视隐藏线倾斜')
        actual.append((a.x, min(a.y,b.y)-min(ys), max(a.y,b.y)-min(ys)))
    require(abs((min(ys)+max(ys))/2-fy) <= EPS,'前视图基准不符')
    require(len(visible)==2 and len(hidden)==len(actual),'STEP 消隐后投影与 DXF 边数不符')
    for label, expected, read in [
        ('轮廓', visible, [(min(xs),0,max(ys)-min(ys)), (max(xs),0,max(ys)-min(ys))]),
        ('隐线', hidden, sorted(actual))]:
        for n,(a,b) in enumerate(zip(expected,read),1):
            for axis,source,target in zip(('X','Zmin','Zmax'),a,b):
                record(f'HLR {label}{n} {axis}',source,target)
    return {'投影面':'XZ，沿 -Y 观察点方向，+Z 向上',
            '侧轮廓':len(visible),'独立通孔隐藏边':len(hidden)}
