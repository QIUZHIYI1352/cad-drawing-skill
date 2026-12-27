"""Render surface triangles coloured by volume cell stress, plus pitch traces."""
from core import *
import numpy as np, os
import matplotlib as mp
mp.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
C=LinearSegmentedColormap.from_list('steel',['#162F5E','#146BA7','#13AFA3','#F3D066','#EE893A','#BA3528'])
NAVY='#102D43';TEAL='#007970';MUTE='#466278';ORANGE='#ae421b'
def surface(fig,box,path,name):
    m=np.load(path);pts=m['points'];t=m['tets'];tri=m['triangles'];vm=m['vm']
    # Match each boundary triangle to its owning volume cell.
    lookup={tuple(sorted(a)):j for j,a in enumerate(tri)}
    face=np.full(len(tri),np.nan)
    for indices in itertools.combinations(range(4),3):
        for i,abc in enumerate(t[:,indices]):
            j=lookup.get(tuple(sorted(abc)))
            if j is not None:face[j]=vm[i]
    demand(np.isfinite(face).all(),'边界单元应力缺失')
    z=np.array({'shaft1':[1.,-.27,.86],'body':[.49,-1.,.6],'G1':[.56,-1.,.43]}[name])
    z/=np.linalg.norm(z);a=np.cross([0,0,1],z);a/=np.linalg.norm(a);b=np.cross(z,a)
    mesh=pts[tri]@np.column_stack((a,b,z))
    depth=mesh[:,:,2].mean(1).argsort()
    ax=fig.add_axes(box)
    vmax=np.percentile(face,99.75)
    colors=C(np.minimum(face[depth]/vmax,1))
    polygons=PolyCollection(mesh[depth,:,:2],facecolors=colors,edgecolors=colors,linewidths=.18,rasterized=True)
    ax.add_collection(polygons);ax.autoscale_view();ax.set_aspect('equal');ax.axis('off')
    x,y,w,h=box
    cb=fig.colorbar(mp.cm.ScalarMappable(norm=mp.colors.Normalize(0,vmax),cmap=C),
      cax=fig.add_axes([x+.06,y-.006,w-.12,.008]),orientation='horizontal',extend='max')
    cb.outline.set_visible(False);cb.ax.tick_params(labelsize=9,colors=MUTE,length=2)
def report(out):
    font=os.getenv('RD_FONT','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    font_manager.fontManager.addfont(font)
    mp.rcParams.update({'font.family':font_manager.FontProperties(fname=font).get_name(),'pdf.fonttype':42,'axes.unicode_minus':False})
    def txt(x,y,s,size=13,c=NAVY,align='left'):
        fig.text(x,y,s,fontsize=size,color=c,ha=align,va='center')
    def rule(y):fig.add_artist(plt.Line2D([.045,.955],[y,y],color='#bbd2d8',lw=.8))
    def page(title,tag,no):
        nonlocal fig
        fig=plt.figure(figsize=(16.54,11.69))
        txt(.046,.951,title,24)
        txt(.954,.951,f'RD-012   /   F1      +      {tag}      /      {no:02}   —   02',13,TEAL,'right')
        rule(.91)
    def finish():
        pdf.savefig(fig,dpi=180);plt.close(fig)
    fig=None
    with PdfPages(out/'verification.pdf') as pdf:
        page('三维实体有限元   /   局部应力复核','TET4',1)
        txt(.046,.88,'单件线弹性静力分析     ·     表面颜色取相邻四面体 von Mises 应力，单位 MPa     ·     各图独立色标，超过表面 99.75 分位的单元以红色显示',12,MUTE)
        stats=read(out/'fem'/'results.json')
        for i,(n,title,desc) in enumerate([('shaft1','输入轴','前轴承带固定，后支承限制横移。轮座上部承受横向力，未施加扭矩。'),('G1','高速小齿轮','固定轮孔，单齿工作侧局部面分配径向与切向力。'),('body','下箱座','底面固定，仅加载输入轴前支承在下半座孔的反力。')]):
            coarse,fine=[v for v in stats if v['name']==n]
            y=.84-i*.251
            surface(fig,[.04,y-.185,.39,.195],out/'fem'/(n+'-'+str(fine['h'])+'.npz'),n)
            txt(.466,y-.01,'0'+str(i+1)+'    '+title,18)
            txt(.95,y-.01,f"{fine['elements']:,}   个单元     /     E = {fine['E']/1000:g} GPa",12,TEAL,'right')
            txt(.466,y-.05,desc,12,MUTE)
            txt(.466,y-.091,'区域      /      单元应力 P95',12,TEAL)
            for j,(key,st) in enumerate(fine['regions'].items()):
                x=.635+.16*j
                txt(x,y-.091,f"{key}    {coarse['regions'][key]['p95']:.2f}  →  {st['p95']:.2f}",13)
            txt(.466,y-.132,f"网格上限     {coarse['h']:g} → {fine['h']:g} mm        细网格最大位移     {fine['umax']*1000:.3f} μm",12)
            txt(.466,y-.173,f"全域峰值     {coarse['max_MPa']:.2f} → {fine['max_MPa']:.2f} MPa        反力不平衡     {fine['imbalance_N']:.2e} N",12)
            rule(y-.229)
        txt(.046,.061,'使用限制',13,ORANGE)
        txt(.13,.061,'两档网格用于比较敏感性。尖角、约束边缘和载荷区的峰值未证明收敛。材料与支承条件为示例，结果不可用于制造签审。',12,MUTE)
        finish()
        page('轴挠度与安装偏差   /   齿廓运动间距','MESH',2)
        data=read(out/'loaded.json');a=np.loadtxt(out/'loaded-phases.csv',skiprows=1,delimiter=',')
        txt(.046,.875,'每级按一个齿距周期扫描，保持原传动相位。两轮采用轴挠度与安装偏差修正后的位置，曲线纵轴局部放大。',13,MUTE)
        for i,m in enumerate(data):
            x=.055+i*.47
            txt(x,.803,['01    高速级','02    低速级'][i],18)
            txt(x+.405,.803,f"中面最小值    {m['min_mm']*1e3:.2f} μm",14,TEAL,'right')
            ax=fig.add_axes([x+.049,.515,.354,.224])
            q=a[a[:,0]==i+1];ax.plot(q[:,1]/q[-1,1]*100,q[:,-1]*1000,color=TEAL,lw=1.55)
            ax.set_xlabel('齿距周期  /  %',color=MUTE);ax.set_ylabel('轮廓间距  /  μm',color=MUTE)
            ax.tick_params(colors=MUTE);ax.spines[:].set_visible(False);ax.grid(color='#dde9eb');ax.set_xlim(0,100)
            for j,(name,val) in enumerate([('无载基线最小采样值',m['unloaded']),('载荷与偏差修正后的中面最小采样值',m['min_mm']),('扣减一    帧间位移上界',m['displacement_bound_mm']),('扣减二    齿宽方向相对漂移上界',m['face_variation']),('离散截面模型余量',m['margin_mm'])]):
                y=.384-.052*j
                txt(x,y,name,13,TEAL if j==4 else NAVY);txt(x+.4,y,f'{val*1000:.3f}   μm',14,ORANGE if j==4 else NAVY,'right')
        rule(.129)
        txt(.055,.093,'边界条件',13,ORANGE)
        txt(.141,.093,'固定安装偏移与准静态梁挠度沿齿宽插值。扣减值仅限离散齿廓及平移截面，未覆盖真实接触、偏心、热变形与冲击。',12,MUTE)
        txt(.141,.057,'本页未使用前页的局部有限元位移。整机刚性包络检查仍单列，禁止将本页结果作为整机动态无干涉证明。',12,MUTE)
        finish()
if __name__=='__main__':report(Path(sys.argv[1]))
