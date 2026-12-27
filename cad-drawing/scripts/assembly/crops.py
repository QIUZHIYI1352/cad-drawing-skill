from pathlib import Path
import sys
import pymupdf as pdf
def export(out):
    with pdf.open(out/'RD012-C.pdf') as f:
        p=f[0]
        for name,coords,scale in [('plan',(25,12,685,412),1.18),('side',(703,415,1163,822),1.05),('detail',(689,273,937,412),2.1),('front',(26,410,680,831),.85)]:
            a,b,c,d=coords
            clip=pdf.Rect(a,841-d,c,841-b)*pdf.Matrix(72/25.4,72/25.4)
            p.get_pixmap(matrix=pdf.Matrix(scale,scale),clip=clip).save(str(out/(name+'.png')))
if __name__=='__main__':export(Path(sys.argv[1]))
