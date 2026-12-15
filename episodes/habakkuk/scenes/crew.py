"""Civilian deck hands for distant exterior shots. No scene or third-party inputs.

build_person returns an unanimated placement Empty. Local +Y faces forward.
A 24 fps walk covers 4/3 m every 32 frames, i.e. 1 m/s, measured from frame 1.
The placement handle stays put. All translations, including locomotion, are on
its children. To arrive at (x,y) on frame F, place the handle (F-1)/24 metres
behind that point along its local forward axis. 'phase' is cycles, not metres.
Standing (96 frames) and signalling (64 frames) are stationary loops.
"""
from math import sin, cos, sqrt, pi, floor, atan2
from mathutils import Vector, Quaternion
import bpy

T=2*pi
X,Y,Z=(Vector(x) for x in ((1,0,0),(0,1,0),(0,0,1)))
O=Vector((0,0,0))
SIZES=(1.,.967,1.025,.965,1.007,.983)


def _fabric(name,color,grain=True,rough=.72):
    key='Deck hand / '+name
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m=bpy.data.materials.new(key)
    m.use_nodes=True
    m.diffuse_color=(*color,1)
    nodes=m.node_tree.nodes
    join=m.node_tree.links.new
    surface=nodes.get('Principled BSDF')
    surface.inputs['Base Color'].default_value=(*color,1)
    surface.inputs['Roughness'].default_value=rough
    if grain:
        coord=nodes.new('ShaderNodeTexCoord')
        coarse=nodes.new('ShaderNodeTexNoise')
        coarse.inputs['Scale'].default_value=22.
        coarse.inputs['Detail'].default_value=3.
        join(coord.outputs['Object'],coarse.inputs['Vector'])
        ramp=nodes.new('ShaderNodeValToRGB')
        for i,factor in enumerate((.52,1.48)):
            ramp.color_ramp.elements[i].color=tuple(factor*c for c in color)+(1,)
        join(coarse.outputs['Fac'],ramp.inputs['Fac'])
        join(ramp.outputs['Color'],surface.inputs['Base Color'])
        fine=nodes.new('ShaderNodeTexNoise')
        fine.inputs['Scale'].default_value=240.
        fine.inputs['Detail'].default_value=1.
        join(coord.outputs['Object'],fine.inputs['Vector'])
        bump=nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.27
        bump.inputs['Distance'].default_value=.0008
        join(fine.outputs[0],bump.inputs['Height'])
        join(bump.outputs['Normal'],surface.inputs['Normal'])
        surface.inputs['Sheen Weight'].default_value=.123
    return m


class _Part:
    """Lofted volumes in metres. Rings run bottom to top in local +Z."""
    def __init__(self):
        self.v=[];self.f=[];self.m=[]
    def face(self,ix,m):
        self.f.append(tuple(ix));self.m.append(m)
    def loft(self,rows,m,closed=False):
        k=len(self.v);n=len(rows[0])
        for row in rows:self.v.extend(row)
        for i in range(len(rows)-1+closed):
            a=k+n*i;b=k+n*((i+1)%len(rows))
            for j in range(n):
                jj=(j+1)%n
                self.face((a+j,a+jj,b+jj,b+j),m(i,j) if callable(m) else m)
        if not closed:
            self.face(reversed(range(k,k+n)),m(0,0) if callable(m) else m)
            self.face(range(len(self.v)-n,len(self.v)),m(len(rows)-2,0) if callable(m) else m)
    def shell(self,profiles,m,n=18,wrinkle=0.,shift=O,box=1.):
        rows=[]
        for i,r in enumerate(profiles):
            z,rx,ry=r[:3];dy=r[3] if len(r)>3 else 0;dx=r[4] if len(r)>4 else 0
            pts=[]
            for j in range(n):
                a=j*T/n
                x,y=cos(a),sin(a)
                if box!=1:
                    x=(1 if x>=0 else -1)*abs(x)**box
                    y=(1 if y>=0 else -1)*abs(y)**box
                f=wrinkle*(.47*sin(5*a+z*15)+.39*cos(3*a-z*22)+.14*sin(8*a+i))
                pts.append(shift+Vector((dx+x*(rx+f),dy+y*(ry+f),z+wrinkle*.5*sin(a*2+i*.52))))
            rows.append(pts)
        self.loft(rows,m)
    def oval(self,c,r,m,n=12,h=7):
        x,y,z=r
        self.shell([(z*sin(a),x*cos(a),y*cos(a)) for a in
                    [-1.492+2.984*j/(h-1) for j in range(h)]],m,n,shift=Vector(c))
    def cord(self,pts,r,m,n=6,loop=False):
        pts=list(map(Vector,pts));rows=[]
        for i,p in enumerate(pts):
            d=(pts[(i+1)%len(pts)] if i<len(pts)-1 or loop else p)-(pts[i-1] if i or loop else p)
            d.normalize()
            if not i:u=d.cross(Z if abs(d.z)<.88 else X).normalized()
            else:u=(u-d*u.dot(d)).normalized()
            v=d.cross(u)
            rows.append([p+r*(u*cos(j*T/n)+v*sin(j*T/n)) for j in range(n)])
        self.loft(rows,m,loop)
    def band(self,x,y,z,rx,ry,thick,m):
        self.cord([(x+rx*cos(a*T/24),y+ry*sin(a*T/24),z) for a in range(24)],thick,m,5,True)
    def publish(self,root,name,scale):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([v*scale for v in self.v],[],self.f)
        mats={}
        for mat in self.m:
            if mat not in mats:
                mats[mat]=len(mats)
                mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',[mats[m] for m in self.m])
        mesh.polygons.foreach_set('use_smooth',[True]*len(self.m))
        mesh.update()
        ob=bpy.data.objects.new(name,mesh)
        root.users_collection[0].objects.link(ob)
        ob.rotation_mode='QUATERNION';ob.parent=root
        return ob


def _geometry(v):
    # Sun-faded oilskin, dark wool and salt-scuffed leather.
    navy=_fabric('Midnight wool',(.022,.042,.061))
    blue=_fabric('Slate blue',(.063,.119,.164))
    ochre=_fabric('Yellow oilskin',(.392,.172,.029),True,.46)
    khaki=_fabric('Canvas',(.276,.182,.099))
    umber=_fabric('Brown wool',(.101,.057,.033))
    slate=_fabric('Coal',(.033,.037,.042))
    capred=_fabric('Rust',(.233,.051,.027))
    grey=_fabric('Ecru',(.382,.325,.236))
    cork=_fabric('Kapok',(.435,.19,.029))
    cord=_fabric('Webbing',(.149,.115,.071))
    leather=_fabric('Boot leather',(.042,.028,.021),True,.418)
    glove=_fabric('Glove',(.093,.061,.036),True,.606)
    rubber=_fabric('Rubber',(.011,.013,.014),False,.65)
    button=_fabric('Horn',(.055,.042,.031),False,.4)
    skin=_fabric('Complexion '+str(v),((.392,.196,.104),(.268,.108,.046),(.49,.263,.153),
                  (.185,.071,.037),(.443,.214,.13),(.329,.159,.097))[v],False,.59)
    hair=(umber,slate,slate,umber,slate,umber)[v]
    coat=(navy,ochre,khaki,blue,slate,umber)[v]
    pants=(slate,navy,blue,slate,navy,slate)[v]
    cap=(capred,navy,umber,grey,navy,ochre)[v]
    trim=(blue,khaki,umber,navy,slate,khaki)[v]
    scarf=(grey,umber,navy,capred,grey,blue)[v]
    belt=v in (0,2,4,5)
    vest=v in (0,3,4)
    broad=(1,.962,1.068,.975,1.038,.99)[v]
    parts={}
    torso=parts['Coat']=_Part()
    # The back of the coat sits low over the seat, with room at the shoulders.
    torso.shell([(z,w*broad,d,y) for z,w,d,y in [
        (-.069,.231,.171,.001),(-.055,.24,.174,.002),(-.036,.238,.17,.002),(.015,.224,.158,.004),
        (.085,.19,.144,-.011),(.128,.184,.144,-.009),(.142,.199,.156,-.008),
        (.165,.183,.144,-.008),(.189,.187,.148,-.006),(.25,.205,.151,-.005),
        (.274,.202,.154,-.005),(.344,.22,.16,-.008),(.388,.22,.151,-.010),
        (.436,.236,.142,-.012),(.482,.246,.13,-.014),(.52,.236,.115,-.012),
        (.559,.188,.098,-.01),(.586,.098,.087,.004)]],coat,24,.007,box=.829)
    torso.shell([(-.068,.232*broad,.171,.001),(-.059,.241*broad,.176,.002),
                 (-.048,.241*broad,.175,.002)],trim,24,.003,box=.825)
    if belt:
        torso.shell([(.153,.2*broad,.16,-.009),(.158,.203*broad,.166,-.009),
                     (.205,.205*broad,.164,-.007),(.211,.20*broad,.161,-.009)],cord,24,box=.791)
        torso.cord([(-.037,.158,.16),(.039,.158,.16),(.039,.158,.203),(-.037,.158,.203)],.006,button,6,True)
    torso.cord([(0,.177,-.062),(.006,.163,.016),(.006,.139,.077),(.005,.149,.147),
                (.004,.144,.197),(0,.15,.266),(.005,.154,.377),(.004,.133,.481),(0,.107,.543)],.007,trim)
    if not vest:
        for row in ((-.055,.055) if v==2 else (.023,)):
            for j in range(6):
                z=.044+j*.084
                torso.oval((row,.146 if j!=4 else .155,z),(.011,.006,.011),button,8,4)
    for side in (-1,1):
        s=side
        # Canvas pocket flap and seam on each side of the skirt.
        torso.shell([(.011,.053,.013,.136,s*.119),(.023,.062,.017,.136,s*.119),
                     (.108,.064,.019,.117,s*.117),(.124,.062,.016,.113,s*.117)],coat,12,.003,box=.6)
        torso.cord([(s*.058,.132,.111),(s*.103,.137,.101),(s*.133,.134,.096),(s*.175,.123,.107)],.006,trim)
        torso.oval((s*.12,.135,.093),(.009,.006,.009),button,8,4)
        torso.cord([(s*.143,.071,.53),(s*.122,.118,.457),(s*.049,.156,.394),
                    (s*.126,.126,.515),(s*.102,.084,.575)],.011,trim)
    torso.shell([(.489,.109,.081,.009),(.546,.104,.076,.016),(.649,.077,.071,.014)],skin)
    torso.shell([(.486,.119,.106),(.518,.146,.116),(.541,.137,.121),
                 (.557,.142,.114),(.589,.135,.11),(.602,.101,.096)],scarf,20,.007)
    torso.band(0,0,.549,.139,.117,.007,scarf)
    torso.shell([(.484,.148,.136,-.019),(.501,.16,.14,-.019),(.566,.15,.126,-.024),
                 (.576,.134,.12,-.021)],coat,20,.005)
    if vest:
        # Sewn kapok sections, folded edges and two webbing ties.
        pad=cork if v!=4 else khaki
        for s in (-1,1):
            torso.shell([(.221,.067,.04,.143,s*.093),(.235,.085,.05,.139,s*.098),
                         (.276,.09,.063,.132,s*.097),(.329,.092,.066,.132,s*.097),
                         (.345,.087,.056,.135,s*.097),(.368,.094,.063,.134,s*.097),
                         (.472,.097,.063,.112,s*.112),(.534,.082,.082,.078,s*.137),
                         (.574,.072,.085,.005,s*.144),(.583,.051,.073,-.006,s*.144)],
                        pad,16,.003,box=.721)
            torso.cord([(s*.024,.168,.231),(s*.006,.175,.375),(s*.022,.159,.456),
                        (s*.084,.091,.556),(s*.109,0,.58)],.0065,khaki)
            torso.cord([(s*.166,-.031,.541),(s*.182,-.12,.452),(s*.165,-.14,.279)],.029,pad,8)
        torso.shell([(.23,.178,.053,-.131),(.26,.197,.061,-.13),
                     (.438,.188,.061,-.119),(.516,.149,.054,-.093)],pad,20,.004,box=.75)
        for z in (.275,.415):
            # Wrap both front pads and the canvas back continuously.
            outline=[(.0,.209),(.078,.207),(.15,.197),(.185,.176),(.201,.144),
                     (.221,.108),(.235,.046),(.238,-.04),(.223,-.105),
                     (.197,-.158),(.154,-.183),(.077,-.191),(0,-.194)]
            outline += [(-x,y) for x,y in outline[-2:0:-1]]
            torso.loft([[Vector((x,y,z+t)) for x,y in outline[::-1]] for t in (-.016,.016)],cord)
            torso.cord([(-.026,.214,z-.018),(.026,.214,z-.018),(.026,.214,z+.019),(-.026,.214,z+.019)],.005,button,5,True)
            torso.cord([(.002,.216,z),(.026,.216,z)],.004,button,5)
    head=parts['Head']=_Part()
    # A tapered jaw and a slight forward brow break the distant profile.
    head.shell([(-.086,.038,.049,.048),(-.073,.062,.084,.028),(-.046,.075,.094,.013),
                (-.014,.084,.098,.009),(.02,.086,.097,.006),(.048,.091,.105,.004),
                (.102,.09,.098,-.001),(.137,.071,.08,-.004),(.159,.035,.042,-.005)],skin,20,box=.891)
    head.shell([(-.027,.011,.014,.109),(-.018,.019,.021,.111),
                (-.002,.016,.02,.108),(.031,.011,.011,.103)],skin,10)
    for s in (-1,1):
        head.oval((s*.085,-.005,.001),(.014,.019,.028),skin,10,5)
        head.oval((s*.089,-.006,.004),(.009,.013,.019),skin,8,4)
        head.cord([(s*.012,.106,.035),(s*.034,.105,.039),(s*.061,.089,.033)],.0055,hair)
        head.cord([(s*.02,.103,.018),(s*.041,.099,.019),(s*.051,.094,.017)],.0038,umber,5)
        head.oval((s*.038,.101,.017),(.0058,.0033,.0043),rubber,8,4)
    head.cord([(-.021,.105,-.043),(0,.112,-.044),(.022,.105,-.043)],.0026,umber,5)
    if v in (0,2,5):
        head.shell([(-.1,.037,.043,.055),(-.087,.063,.082,.034),
                    (-.062,.078,.097,.021),(-.045,.079,.091,.018)],hair,18,.003)
        for s in (-1,1):
            head.cord([(s*.006,.108,-.033),(s*.028,.111,-.035),(s*.041,.103,-.045)],.007,hair)
    head.oval((0,-.05,.034),(.094,.064,.088),hair)
    tall=.025 if v in (0,3) else 0
    head.shell([(.04,.103,.115,-.012),(.084,.111,.121,-.011),(.115,.105,.116,-.019),
                (.149,.092,.092,-.014),(.168+tall,.062,.064,-.024),(.18+tall,.019,.027,-.044)],cap,24,.004)
    head.shell([(.036,.105,.116,-.011),(.043,.114,.13,-.008),
                (.086,.111,.129,-.01),(.096,.105,.122,-.014)],cap,24,.001)
    for j in range(36):
        a=T*j/36
        head.cord([(.114*cos(a),.13*sin(a)-.008,.044),(.111*cos(a),.129*sin(a)-.01,.085)],.0019,cap,4)
    if v in (2,4):
        head.oval((0,.085,.054),(.107,.079,.016),cap,16,5)
    if v in (1,5):
        for s in (-1,1):
            head.oval((s*.098,-.014,.002),(.019,.052,.074),cap,10)
    for s in (-1,1):
        thigh=parts['Thigh'+str(s)]=_Part()
        thigh.shell([(-.481,.067,.071),(-.439,.085,.078),(-.421,.09,.083),(-.402,.083,.082),
                     (-.383,.094,.095),(-.336,.087,.092),(-.21,.098,.108),(-.102,.092,.091),
                     (-.026,.083,.083),(.024,.074,.074),(.059,.062,.061)],pants,16,.006)
        thigh.cord([(s*.091,0,-.405),(s*.092,.012,-.323),(s*.106,.016,-.212),(s*.111,.002,-.093)],.0034,slate)
        shin=parts['Calf'+str(s)]=_Part()
        shin.shell([(-.395,.061,.058),(-.374,.071,.078),(-.331,.084,.09),(-.317,.079,.081),
                    (-.294,.091,.092),(-.259,.081,.087),(-.138,.09,.092,-.008),
                    (-.071,.083,.084),(-.041,.091,.091),(-.018,.082,.086),
                    (.026,.08,.08),(.055,.063,.066)],pants,16,.006)
        shin.band(0,0,-.339,.086,.09,.004,slate)
        boot=parts['Boot'+str(s)]=_Part()
        # Flat heel, raised arch, front pad, upturned toe and folded boot top.
        boot.shell([(0,.063,.049,-.034),(.008,.067,.051,-.034),(.041,.067,.051,-.034)],rubber,14,box=.48)
        boot.shell([(0,.071,.065,.115),(.007,.078,.069,.115),(.032,.08,.077,.115)],rubber,16,box=.62)
        boot.shell([(.024,.074,.135,.052),(.035,.082,.141,.052),(.057,.081,.141,.051),
                    (.064,.079,.139,.049)],rubber,18,box=.69)
        boot.shell([(.054,.077,.138,.052),(.063,.08,.14,.051),(.093,.078,.133,.052),
                    (.112,.072,.122,.041),(.141,.069,.091,.011),(.183,.066,.076,.001),
                    (.201,.066,.073,.002),(.222,.063,.069,.001)],leather,18,.002,box=.766)
        boot.band(0,.052,.064,.078,.14,.003,umber)
        for j in range(4):
            y=.131-j*.012;z=.122+j*.014
            boot.cord([(-.036,y-.011,z-.003),(0,y,z),(.036,y-.011,z+.002)],.003,cord,5)
        boot.band(0,.001,.201,.069,.073,.0055,leather)
        upper=parts['Sleeve'+str(s)]=_Part()
        upper.shell([(-.357,.058,.069),(-.318,.075,.084),(-.302,.081,.088),
                     (-.275,.072,.08),(-.248,.083,.088),(-.135,.09,.102),
                     (-.046,.097,.11),(.017,.089,.094),(.053,.069,.077),(.075,.041,.045),(.082,.018,.023)],coat,16,.006)
        upper.cord([(s*.076,.002,-.298),(s*.079,.002,-.246),(s*.089,0,-.13),
                    (s*.096,0,-.045),(s*.088,0,.015),(s*.068,0,.051)],.0026,trim)
        fore=parts['Cuff'+str(s)]=_Part()
        fore.shell([(-.302,.055,.053),(-.291,.067,.064),(-.256,.067,.066),(-.237,.063,.061),
                    (-.216,.074,.074),(-.186,.068,.069),(-.124,.076,.076),
                    (-.081,.079,.077),(-.065,.074,.074),(-.043,.082,.084),(.01,.077,.081),
                    (.045,.066,.073)],coat,16,.005)
        fore.band(0,0,-.25,.067,.068,.005,trim)
        fore.shell([(-.335,.047,.048),(-.281,.057,.055)],glove,14)
        fore.shell([(-.457,.015,.033,.025),(-.438,.033,.051,.018),(-.407,.041,.055,.01),
                    (-.356,.04,.052,.003),(-.324,.036,.042),(-.301,.045,.043)],glove,12,.002)
        fore.oval((-s*.023,.04,-.373),(.026,.028,.047),glove,10)
        for j in range(3):
            u=.012+(j-1)*.026
            fore.cord([(s*.036,u,-.402),(s*.032,u+.005,-.431),(s*.019,u+.008,-.449)],.0027,leather,5)
    return parts


def _smooth(x):
    t=max(0.,min(1.,x))
    return t*t*(3.-2.*t)


def _leg(hip,ankle):
    """Two-link sagittal knee solve, given pelvis and boot attachment points."""
    vec=ankle-hip
    length=vec.length
    axis=vec/length
    pole=(Y-axis*axis.y).normalized()
    radius=.437
    mid=(hip+ankle)*.5
    knee=mid+pole*sqrt(max(0.,radius**2-(length*.5)**2))
    return knee,(-Z).rotation_difference(knee-hip),(-Z).rotation_difference(ankle-knee)


def _boot(s,t,phase,scale,walk):
    # Heel-to-toe roll pivots at the grounded edge. Between those events the
    # planted shoe's pose is invariant in deck space. One foot leads by 1/2 cycle.
    if not walk:
        return Vector((s*.146,s*.072,0)),Quaternion(Z,-s*.157)
    p=phase+(0 if s<0 else .5)
    cycle=floor(t+p);u=t+p-cycle
    step=4/(3*scale)
    y=step*(cycle+.29-p)
    h=0.;roll=0.
    if u<.081:
        roll=.168*(1-_smooth(u/.081))
    elif u>.42:
        roll=-.544*_smooth((u-.42)/.16)
    if u>.58:
        a=(u-.58)/.42
        y+=step*_smooth(a**1.19)
        h=.036*sin(pi*a)**2+.013*sin(2*pi*a)*sin(pi*a)
        roll+=-.086*sin(pi*min(1.,a*2))+.712*_smooth((a-.225)/.62)
    pivot=Vector((0.,-.083 if roll>0 else .18,0.))
    yaw=Quaternion(Z,-s*.081)
    bank=Quaternion(X,roll)
    pos=Vector((s*.086,y,h))+yaw@(pivot-bank@pivot)
    return pos,yaw@bank


def _pose(frame,phase,scale,pose,variant):
    walk=pose=='walk'
    signal=pose=='signal'
    period=32 if walk else 64 if signal else 96
    t=frame/period
    a=T*(t+phase)
    stride=cos(a-.224)
    drift=sin(a-.192)
    if walk:
        # Vertical oscillation is lowest at transfer, highest over mid-stance.
        pelvis=Vector((-.034*drift,frame/(24*scale),.957-.020*cos(2*a-.56)))
        hipturn=Quaternion(Z,-.105*stride)@Quaternion(Y,-.042*drift)
        coatrot=Quaternion(Z,.137*stride)@Quaternion(Y,.045*drift)@Quaternion(X,-.082+.018*cos(2*a+.24))
    else:
        lean=.036*cos(variant*2.3)+.016*sin(a)
        pelvis=Vector((lean,-.009+.007*cos(a),.967-.004*cos(a+.42)))
        hipturn=Quaternion(Z,.064)@Quaternion(Y,.021*drift)
        coatrot=Quaternion(Z,-.129+.059*sin(a))@Quaternion(Y,-.039*sin(a)-lean)@Quaternion(X,-.044+.014*cos(a-.4))
    # Constrain hip height by the nearer straight-leg limit. A soft minimum
    # preserves a slight knee bend without snapping at heel contact.
    if walk:
        for s in (-1,1):
            p,b=_boot(s,t,phase,scale,walk)
            ankle=p+b@Vector((0,0,.113))
            h0=hipturn@Vector((.102*s,0,0))
            delta=pelvis+h0-ankle
            cap=ankle.z-h0.z+sqrt(max(0.,.871**2-delta.x**2-delta.y**2))
            pelvis.z=.5*(cap+pelvis.z-sqrt((cap-pelvis.z)**2+.014**2))
    result={'Coat':(pelvis,coatrot)}
    neck=pelvis+coatrot@Vector((.006,.03,.657))
    nod=-.066+.022*sin(2*a) if walk else .155+.067*cos(a) if signal else -.048+.056*sin(a)
    gaze=(-.08+.086*sin(a)) if walk else (-.24+.146*sin(a+.3)) if signal else (.432*cos(variant*1.3)+.164*sin(a-.68))
    result['Head']=(neck,Quaternion(Z,gaze)@Quaternion(Y,.025*cos(a))@Quaternion(X,nod))
    for s in (-1,1):
        hip=pelvis+hipturn@Vector((.102*s,0,0))
        pos,boot=_boot(s,t,phase,scale,walk)
        ankle=pos+boot@Vector((0,0,.113))
        knee,thigh,shin=_leg(hip,ankle)
        side=str(s)
        result['Boot'+side]=(pos,boot)
        result['Thigh'+side]=(hip,thigh)
        result['Calf'+side]=(knee,shin)
        shoulder=pelvis+coatrot@Vector((s*.229,-.011,.485))
        if walk:
            # Right arm advances as the left foot moves forward.
            pitch=.422*s*cos(a-.046)-.141
            elbow=.361+.128*s*cos(a-.69)
            upper=Quaternion(Y,-s*(.155+.037*sin(a)))@Quaternion(X,pitch)
            fore=Quaternion(Z,.238*s)@Quaternion(Y,-s*.028)@Quaternion(X,pitch+elbow)
        elif signal and s>0:
            # A bent elbow, exposed palm and small lateral sweep keep the upper
            # arm relaxed even at the top of a directing gesture.
            upper=Quaternion(Z,.245)@Quaternion(Y,-1.83-.204*sin(a))@Quaternion(X,.17)
            fore=Quaternion(Y,-2.908-.49*sin(2*a-.6))@Quaternion(X,.193+.091*cos(a))
        elif signal:
            upper=Quaternion(Y,.251)@Quaternion(X,-.186+.032*sin(a))
            fore=Quaternion(Z,-.283)@Quaternion(X,.716+.062*cos(a))
        else:
            upper=Quaternion(Y,-s*(.167+.014*sin(a)))@Quaternion(X,-.14+.066*s+.027*cos(a))
            fore=Quaternion(Z,.262*s)@Quaternion(X,.226+.074*s+.046*sin(a-.22))
        result['Sleeve'+side]=(shoulder,upper)
        result['Cuff'+side]=(shoulder+upper@Vector((0,0,-.316)),fore)
    return result


def _motion(obj,samples,walk):
    act=bpy.data.actions.new(obj.name+' • loop')
    obj.animation_data_create().action=act
    # Maintain quaternion continuity at the joints and the loop boundary.
    for i in range(1,len(samples)):
        if samples[i][1].dot(samples[i-1][1])<0:
            samples[i][1].negate()
    obj.location=samples[0][0]
    obj.rotation_quaternion=samples[0][1]
    for k,(prop,n) in enumerate((('location',3),('rotation_quaternion',4))):
        for j in range(n):
            values=[sample[k][j] for sample in samples]
            if max(values)-min(values)<1.e-7:
                continue
            curve=act.fcurves.new(prop,index=j)
            curve.keyframe_points.add(len(values))
            for i,p in enumerate(curve.keyframe_points):
                p.co=(1+i,values[i]);p.interpolation='LINEAR'
            cyc=curve.modifiers.new('CYCLES')
            cyc.mode_after=cyc.mode_before='REPEAT_OFFSET' if walk and k==0 and j==1 else 'REPEAT'
            curve.update()


def build_person(name,variant=0,pose='walk',phase=0.):
    """Build one 24 fps deck-hand loop. Root stays free for placement.

    Variant 0 through 5. Positive phase leads by that fraction of a cycle.
    Pose 'walk' includes travel, 'stand' and 'signal' repeat on the spot.
    Geometry and animation do not require a frame handler or external rig.
    """
    if pose not in ('walk','stand','signal'):
        raise ValueError("pose must be 'walk', 'stand' or 'signal'")
    v=int(variant)%6
    scale=SIZES[v]
    phase=float(phase)%1.
    root=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size=.21
    period={'walk':32,'stand':96,'signal':64}[pose]
    root['cycle_frames']=period
    root['travel_m_per_frame']=1/24 if pose=='walk' else 0.
    root['wardrobe']=v
    frames=[_pose(i,phase,scale,pose,v) for i in range(period+1)]
    for label,part in _geometry(v).items():
        ob=part.publish(root,name+' • '+label,scale)
        samples=[(f[label][0]*scale,f[label][1]) for f in frames]
        _motion(ob,samples,pose=='walk')
    return root
