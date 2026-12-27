from drawing import *
# Local section basis (radial coordinate, axial coordinate).
def groove(xc,y,rb,sign):
    # Use a relieved circular raceway, tangent to the ball on its radial axis.
    radius=rb*1.06
    theta=acos((.21/.292+.06)/1.06)
    return [(xc+sign*(.06*rb-radius*cos(theta*i/8)),y+radius*sin(theta*i/8)) for i in range(-8,9)]
class Axial:
    def __init__(self,i,side=False):
        self.i=i;self.side=side
    def p(self,r,a):
        return (-a,r) if self.side else (X[self.i]+r,a)
    def trace(self,pts,k='OUTLINE'):
        path([self.p(*p) for p in pts],k)
    def region(self,pts,kind,k='OUTLINE'):
        section([self.p(*p) for p in pts],kind,k)
    def box(self,r,a,u,b,kind=None,k='OUTLINE'):
        rect(*self.p(r,a),*self.p(u,b),k,kind)
    def shaft(self):
        i=self.i
        a,b=P['ends'][i]
        steps=[
            [(-51,12.5),(-13,15),(-7,17.5),(66,14.5),(b,12.5)],
            [(-49,17.5),(-15,20),(1,24),(53,20),(b,17.5)],
            [(-67,25),(-5,29),(3,32),(51,27.5),(b,25)]][i]
        r=D[i]/2
        for q in [-1,1]:
            pts=[(q*(r-1.5),a),(q*r,a+1.5)]
            for j,(end,r0) in enumerate(steps):
                if end==b:pts+=[(q*r0,b-1.5),(q*(r0-1.5),b)]
                else:pts+=[(q*r0,end),(q*steps[j+1][1],end)]
            if self.side and q==1:
                # Interrupt visible shaft edges at the inner and external keyseats.
                for start,end in zip(pts,pts[1:]):
                    if start==(27.5,3):
                        self.trace([start,(27.5,7)])
                        self.trace([(27.5,47),end])
                    elif start==(25,-188.5):
                        self.trace([start,(25,-182)])
                        self.trace([(25,-122),end])
                    else:self.trace([start,end])
            else:self.trace(pts)
        for y in (a,b):self.trace([(-(r-1.5),y),(r-1.5,y)])
        self.trace([(0,a-3),(0,b+4)],'AXIS')
        if i!=1:
            s=1 if i==0 else -1
            l,h,w=(123,166,8) if i==0 else (122,182,14)
            z=b if s==1 else a
            if self.side:
                self.trace([(r,-l),(r-5,-l),(r-5,-h),(r,-h)],'DETAIL')
            else:
                for q in [-1,1]:self.trace([(q*w/2,s*(l+w/2)),(q*w/2,s*(h-w/2))],'DETAIL')
                for yc,deg in [(min(s*l,s*h)+w/2,180),(max(s*l,s*h)-w/2,0)]:
                    arc(*self.p(0,yc),w/2,deg,deg+180)
            d=3 if i==0 else 5
            self.trace([(-d,z),(-d,z-s*16),(0,z-s*19),(d,z-s*16),(d,z)],'HIDDEN')
        for q in [-1,1]:
            for u,v,inner,outer in [
             [(-73.5,-51,12.5,17),(66,73.5,12.5,17)],
             [(-72.5,-49,17.5,22),(53,72.5,17.5,22)],
             [(-71,-67,25,31),(51,71,25,32)]][i]:
                self.box(q*inner,u,q*outer,v,'sleeve','DETAIL')
    def bearing(self,s):
        i=self.i
        od,w=P['bearings'][i];r=D[i]/2;R=od/2
        y=P['bearing_y'];d=(R-r);rb=d*.292
        for q in [-1,1]:
            xc=(R+r)/2
            for sign,kind,base in [(1,'inner',r),(-1,'outer',R)]:
                a=y-w/2;b=y+w/2
                h=base+sign*.29*d
                pts=[(base,a+.8),(base+.8*sign,a),(h,a)]
                pts+=groove(xc,y,rb,sign)
                pts+=[(h,b),(base+sign*.8,b),(base,b-.8)]
                self.region([(q*t,s*k) for t,k in pts],kind,'DETAIL')
            circle(*self.p(xc*q,y*s),rb,'OUTLINE','ball')
            axis(*self.p(xc*q,y*s),rb+1.1)
            for j in [-1,1]:
                self.box(q*(xc-1.25),s*y+j*(rb+.35),q*(xc+1.25),s*y+j*(rb+1.3),None,'DETAIL')
    def cap(self,s):
        i=self.i;od,w=P['bearings'][i];r=D[i]/2;R=od/2
        through=(i==0 and s==1) or (i==2 and s==-1)
        start=81+w/2
        for q in [-1,1]:
            self.box(q*R,s*94,q*(R+12),s*95,'gasket','DETAIL')
            if through:
                sr=P['seal_od'][i]/2
                pts=[(R-3,start),(R,start),(R,95),(R+12,95),(R+12,105),(R,105),
                     (R-2,107),(R-2,111),(R-3,112),(sr,112),(sr,102),(r+1,102),(r+1,98),(R-3,98)]
                self.region([(q*h,s*a) for h,a in pts],'cap')
                self.box(q*r,s*102,q*sr,s*111,'seal','DETAIL')
                self.trace([(q*r,s*103),(q*sr,s*110)],'DETAIL')
                self.trace([(q*sr,s*103),(q*r,s*110)],'DETAIL')
                circle(*self.p(q*(r+1.7),s*105),.9,'DETAIL')
            else:
                pts=[(R-3,start),(R,start),(R,95),(R+12,95),(R+12,105),(R,105),(R-2,107),(R-2,111),(R-3,112)]
                if q==1:
                    full=pts+[(-t,u) for t,u in reversed(pts)]
                    full+=[(-R+3,99),(R-3,99)]
                    self.region([(t,s*u) for t,u in full],'cap')
            if self.side:
                # Projected axial screws through upper and lower cover flanges.
                for dh in [-2.5,2.5]:
                    self.trace([(q*(R+6)+dh,s*105),(q*(R+6)+dh,s*82)],'HIDDEN')
                self.trace([(q*(R+6),s*80),(q*(R+6),s*113)],'AXIS')
                self.box(q*(R+2),s*105,q*(R+10),s*110,None,'DETAIL')
    def gear(self,j):
        x,y,b,p,ra,rf,d=G[j]
        u=y-b/2;v=y+b/2
        for q in [-1,1]:
            meshed=not self.side and q==[1,-1,1,-1][j]
            k='gear'+str(j+1)
            if j in (0,2):
                pts=[(d,u),(rf,u),(rf,v),(d,v)]
            else:
                rim,hub,w,pc,hr=(82,34,15,58,14) if j==1 else (103,47,18,75,18)
                l=y-w/2;h=y+w/2
                pts=[(d,u),(hub-1.5,u),(hub,u+1.5),(hub,l-2),(hub+2,l),(rim-2,l),
                     (rim,l-2),(rim,u+1.5),(rim+1.5,u),(rf,u),(rf,v),(rim+1.5,v),
                     (rim,v-1.5),(rim,h+2),(rim-2,h),(hub+2,h),(hub,h+2),(hub,v-1.5),(hub-1.5,v),(d,v)]
                if self.side:
                    # Vertical section cuts the two opposed lightening holes.
                    a=pc-hr;c=pc+hr
                    hubpts=pts[:5]+[(a,l),(a,h)]+pts[15:]
                    if q>0:hubpts += [(d,47),(d+4,47),(d+4,7),(d,7)]
                    self.region([(q*t,z) for t,z in hubpts],k)
                    pts=[(c,l)]+pts[5:15]+[(c,h)]
                    for z in (l,h):self.trace([(q*a,z),(q*c,z)],'DETAIL')
                    self.trace([(q*pc,l-4),(q*pc,h+4)],'AXIS')
                else:
                    for z in (pc-hr,pc+hr):self.trace([(q*z,l),(q*z,h)],'HIDDEN')
            self.region([(q*t,z) for t,z in pts],k)
            # Teeth are left unhatched in axial section.
            if meshed and j%2:
                self.trace([(q*ra,u),(q*ra,v)],'HIDDEN')
                tip=p-G[j-1][4]+G[j-1][3]
                for z in [u,v]:self.trace([(q*rf,z),(q*tip,z)],'DETAIL')
            else:
                self.trace([(q*rf,u),(q*(ra-1),u),(q*ra,u+1),(q*ra,v-1),(q*(ra-1),v),(q*rf,v)])
                self.trace([(q*p,u-5),(q*p,v+5)],'PITCH')
        # Key shown in plan, axial outline in transverse section.
        w,h,length=P['keys'][j]
        if self.side:
            self.trace([(d,7),(d-6,7),(d-6,47),(d,47)],'DETAIL')
        else:
            c=y-(length-w)/2;t=y+(length-w)/2
            for q in (-1,1):self.trace([(q*w/2,c),(q*w/2,t)],'DETAIL')
            arc(*self.p(0,c),w/2,180,360)
            arc(*self.p(0,t),w/2,0,180)
def plan():
    for a,b in [(L,L+14),(R-14,R)]:
        rect(a,-I,b,I,'OUTLINE','case')
    for s in [-1,1]:
        edge=L
        for i,(x,(od,w)) in enumerate(zip(X,P['bearings'])):
            r=od/2
            rect(edge,s*I,x-r,s*Y,'OUTLINE','case')
            edge=x+r
        rect(edge,s*I,R,s*Y,'OUTLINE','case')
        # Flange plan outlines at the split, cap reliefs and bolt centres.
        for a,b in [(L-10,-38.5),(38.5,77-0.5),(173.5,235.5),(350.5,R+10)]:
            line(a,s*113,b,s*113)
            for xx in (a,b):line(xx,s*113,xx,s*94)
        for x in P['flange_x']:pin(x,s*104,5.5,'bolt-hole')
        for x,y in P['locating_pins']:
            if s*y>0:pin(x,y,3)
        for x in P['mount_x']:
            circle(x,s*82,8.5,'OUTLINE','foot')
            axis(x,s*82,11)
    for x,e in [(L-10,-93),(R+10,483)]:
        line(x,-69,x,69)
        for s in [-1,1]:line(x,69*s,L if x<0 else R,69*s,'OUTLINE')
        line(e,-110,e,110)
        for yy in (-94,94):line(e,yy,x,yy,'DETAIL')
        for s in [-1,1]:
            line(e,110*s,x,110*s)
            line(x,94*s,L if x<0 else R,94*s)
    for i in range(3):
        shaft=Axial(i)
        shaft.shaft()
        for s in [-1,1]:shaft.bearing(s);shaft.cap(s)
        for j in [[0],[1,2],[3]][i]:shaft.gear(j)
