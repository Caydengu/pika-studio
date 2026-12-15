"""Original civilian transport for the Habakkuk reconstruction. Metres, +Y nose, +Z up.

The design is a fictional period airliner, loosely proportioned from the museum's
DC-3 dimensions. The paint scheme, panel layout and cabin detailing are invented.
References, consulted via web catalog and photo descriptions:
https://www.si.edu/object/nasm_A19530075000
https://aeroresourcesinc.com/uploads/199112-1940%20Douglas%20DC-3.pdf
https://www.txkmag.com/news/community-culture/texarkana-regional-airport-authority-groundbreaking-ceremony/
"""
import bpy
from math import sin, cos, pi, sqrt, atan2, asin
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt
from bisect import bisect_right

_TAU = 2*pi
_X, _Y, _Z = (Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))


def _surface(tag, color, metal=0., rough=.4, grain=False, coat=0., glazed=False):
    name = 'Transport • ' + tag
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color,1)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color,1)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Coat Weight'].default_value = coat
    bsdf.inputs['Coat Roughness'].default_value = .115
    if grain:
        coord = nodes.new('ShaderNodeTexCoord')
        coord.location=(-1000,100)
        def noise(freq, pos):
            n = nodes.new('ShaderNodeTexNoise')
            n.location=(-740,pos)
            n.inputs['Scale'].default_value = freq
            n.inputs['Detail'].default_value = 3.
            n.inputs['Roughness'].default_value = .62
            links.new(coord.outputs['Object'], n.inputs['Vector'])
            return n.outputs['Fac']
        oxidation = noise(3.8,300)
        roll = nodes.new('ShaderNodeMapRange')
        roll.location=(-410,260)
        roll.inputs['From Min'].default_value = .28
        roll.inputs['From Max'].default_value = .72
        roll.inputs['To Min'].default_value = max(.09,rough-.057)
        roll.inputs['To Max'].default_value = rough+.12
        links.new(oxidation, roll.inputs[0])
        links.new(roll.outputs[0], bsdf.inputs['Roughness'])
        for freq,amp,y in ((105,.000048,-150),(1.85,.00092,-460)):
            p=nodes.new('ShaderNodeBump')
            p.location=(-410 if freq>20 else -150,y)
            p.inputs['Strength'].default_value=.31
            p.inputs['Distance'].default_value=amp
            links.new(noise(freq,y),p.inputs['Height'])
            if freq>20:
                fine=p
            else:
                links.new(fine.outputs[0],p.inputs['Normal'])
                links.new(p.outputs[0],bsdf.inputs['Normal'])
    if glazed:
        # Thin tinted glazing. One optical sheet, so a dark cabin can be read
        # without treating a single plane as the face of a deep glass solid.
        clear=nodes.new('ShaderNodeBsdfTransparent')
        clear.inputs[0].default_value=(.675,.788,.815,1.)
        # Two reflected interfaces share a single thin surface.
        bsdf.inputs["Metallic"].default_value=1.
        bsdf.inputs["Base Color"].default_value=(.76,.891,.982,1.)
        bsdf.inputs["Coat Weight"].default_value=.0
        fres=nodes.new('ShaderNodeFresnel')
        fres.inputs[0].default_value=1.59
        weight=nodes.new('ShaderNodeMath')
        weight.operation='MULTIPLY_ADD'
        weight.inputs[1].default_value=1.68
        weight.inputs[2].default_value=.032
        weight.use_clamp=True
        mix=nodes.new('ShaderNodeMixShader')
        links.new(fres.outputs[0],weight.inputs[0])
        links.new(weight.outputs[0],mix.inputs[0])
        links.new(clear.outputs[0],mix.inputs[1])
        links.new(bsdf.outputs[0],mix.inputs[2])
        links.new(mix.outputs[0],nodes.get('Material Output').inputs[0])
    return m


class _Batch:
    """Accumulate disconnected pieces in a handful of meshes for instancing."""
    def __init__(self):
        self.v=[]; self.f=[]; self.m=[]; self.s=[]
    def face(self,indices,m,smooth=False):
        self.f.append(tuple(indices)); self.m.append(m); self.s.append(smooth)
    def poly(self,pts,m,smooth=False):
        k=len(self.v); self.v.extend(pts)
        self.face(range(k,len(self.v)),m,smooth)
    def net(self,rows,m,wrap=True,closed=False,smooth=True,reverse=False,caps=False):
        n=len(rows[0]); k=len(self.v)
        for row in rows:
            self.v.extend(row)
        for i in range(len(rows)-1+closed):
            a=k+i*n; b=k+((i+1)%len(rows))*n
            for j in range(n-1+wrap):
                j1=(j+1)%n
                f=(a+j,a+j1,b+j1,b+j)
                self.face(f[::-1] if reverse else f,m(i,j) if callable(m) else m,smooth)
        if caps:
            for index,rev in ((0,not reverse),(len(rows)-1,reverse)):
                u=k+index*n
                f=tuple(range(u,u+n))
                self.face(f[::-1] if rev else f,m(0,0) if callable(m) else m)
    def lathe(self,c,axis,profile,m,n=24,closed=False,caps=True,smooth=True):
        axis=Vector(axis).normalized()
        a=axis.cross(_Z if abs(axis.z)<.9 else _X).normalized()
        b=axis.cross(a)
        dirs=[a*cos(i*_TAU/n)+b*sin(i*_TAU/n) for i in range(n)]
        self.net([[Vector(c)+axis*t+d*r for d in dirs] for t,r in profile],m,
                 closed=closed,caps=caps and not closed,smooth=smooth)
    def rod(self,p,q,r,m,n=10,r2=None):
        d=Vector(q)-Vector(p)
        if d.length>1.e-7:
            self.lathe(p,d,[(0,r),(d.length,r if r2 is None else r2)],m,n)
    def pipe(self,pts,r,m,n=6,loop=False):
        pts=[Vector(p) for p in pts]
        rows=[]
        for i,p in enumerate(pts):
            d=(pts[(i+1)%len(pts)] if loop or i<len(pts)-1 else p)-(pts[i-1] if loop or i else p)
            d.normalize()
            if not i:
                a=d.cross(_Z if abs(d.z)<.9 else _X).normalized()
            else:
                a=(a-d*a.dot(d)).normalized()
            b=d.cross(a)
            rows.append([p+(a*cos(j*_TAU/n)+b*sin(j*_TAU/n))*r for j in range(n)])
        self.net(rows,m,closed=loop)
    def dot(self,p,normal,r,m):
        n=Vector(normal).normalized()
        a=n.cross(_Z if abs(n.z)<.92 else _X).normalized()*r
        b=n.cross(a)
        self.poly([Vector(p)+a*cos(i*_TAU/6)+b*sin(i*_TAU/6) for i in range(6)],m)
    def publish(self,label,root,pitch,offset,pivot=(0,0,0)):
        if not self.f:
            return
        mesh=bpy.data.meshes.new(label)
        base=Vector(pivot)
        mesh.from_pydata([Vector(v)-base for v in self.v],[],self.f)
        slots={}
        for mat in self.m:
            if mat not in slots:
                slots[mat]=len(slots)
                mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',[slots[m] for m in self.m])
        mesh.polygons.foreach_set('use_smooth',self.s)
        mesh.update()
        obj=bpy.data.objects.new(label,mesh)
        root.users_collection[0].objects.link(obj)
        obj.parent=root
        obj.location=offset+pitch@base
        obj.rotation_mode='YXZ'  # local Y propeller spin precedes the parked pitch
        obj.rotation_euler.x=atan2(pitch[2][1],pitch[1][1])
        return obj


def _interp(stations,t):
    # Cubic Hermite loft. Shape-preserving slopes keep short nose stations smooth.
    i=0
    while i<len(stations)-2 and t>stations[i+1][0]:
        i+=1
    x0,x1=stations[i][0],stations[i+1][0]
    h=x1-x0
    a=max(0.,min(1.,(t-x0)/h))
    def slope(j,c):
        p,q=stations[j:j+2]
        return (q[c]-p[c])/(q[0]-p[0])
    def tangent(j,c):
        if j==0 or j==len(stations)-1:
            return slope(max(0,j-1),c)
        u,v=slope(j-1,c),slope(j,c)
        return 0 if u*v<=0 else 2*u*v/(u+v)
    return tuple((1-a)**2*((1+2*a)*stations[i][c]+a*h*tangent(i,c))+
                 a*a*((3-2*a)*stations[i+1][c]-(1-a)*h*tangent(i+1,c))
                 for c in range(1,len(stations[0])))


def _rounded(w,h,r,n=4):
    return [(sx*(w*.5-r)+r*cos((k+i/n)*pi/2),sy*(h*.5-r)+r*sin((k+i/n)*pi/2))
            for k,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for i in range(n+1)]


def _sweep_material(tip):
    # The flight prop is a single annulus with continuously varying coverage.
    # The swept tip has a separate pigment and a feathered outer boundary.
    name='Transport • Swept '+('brass' if tip else 'ebony')
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.diffuse_color=(.36,.23,.035,.1) if tip else (.012,.014,.016,.16)
    nodes,links=mat.node_tree.nodes,mat.node_tree.links
    surf=nodes.get('Principled BSDF')
    surf.inputs['Base Color'].default_value=(.725,.432,.116,1) if tip else (.049,.057,.062,1)
    surf.inputs['Roughness'].default_value=.415
    surf.inputs['Metallic'].default_value=.31
    alpha=nodes.new('ShaderNodeAttribute')
    alpha.attribute_name='swept_coverage'
    clear=nodes.new('ShaderNodeBsdfTransparent')
    blend=nodes.new('ShaderNodeMixShader')
    links.new(alpha.outputs['Fac'],blend.inputs[0])
    links.new(clear.outputs[0],blend.inputs[1])
    links.new(surf.outputs[0],blend.inputs[2])
    links.new(blend.outputs[0],nodes.get('Material Output').inputs[0])
    return mat


def _passenger_pilot(batch):
    # A deliberately anonymous seated adult, visible only through the windscreen.
    # A small amount of warm bounce keeps the profile readable in flat light.
    face=_surface('Pilot warmth',(.42,.194,.093),.0,.6)
    shirt=_surface('Pilot linen',(.45,.373,.254),.0,.8)
    hair=_surface('Pilot hair',(.035,.018,.012),.0,.62)
    headset=_surface('Earphones',(.01,.013,.016),.13,.53)
    for mat,strength in ((face,.39),(shirt,.13)):
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Emission Color'].default_value=mat.diffuse_color
        shader.inputs['Emission Strength'].default_value=strength
    def oval(p,profiles,mat,n=18):
        rows=[]
        for z,w,d,dy in profiles:
            rows.append([p+Vector((w*cos(i*_TAU/n),d*sin(i*_TAU/n)+dy,z)) for i in range(n)])
        batch.net(rows,mat,caps=True)
    base=Vector((-.509,6.916,.0))
    oval(base,[(.015,.146,.126,.02),(.216,.162,.131,.029),(.376,.203,.136,.035),
               (.423,.216,.112,.033),(.466,.159,.093,.039),(.49,.087,.075,.043)],shirt)
    head=base+Vector((-.032,.075,.619))
    batch.rod(base+Vector((0,.043,.46)),head-_Z*.037,.068,face,14,.055)
    oval(base,[(.452,.108,.098,.054),(.48,.095,.09,.055),(.521,.08,.079,.055)],shirt)
    oval(head,[(-.117,.034,.04,.048),(-.091,.061,.082,.033),(-.047,.079,.096,.014),
               (.018,.089,.104,.006),(.072,.078,.089,-.002),(.109,.047,.063,-.013),
               (.12,.014,.019,-.012)],face)
    oval(head,[(.043,.088,.103,-.005),(.074,.087,.098,-.003),(.112,.062,.079,-.012),
               (.128,.028,.037,-.01)],hair)
    oval(head, [(-.078,.042,.031,-.061),(.01,.083,.054,-.048),(.063,.084,.069,-.041)],hair)
    band=[head+Vector((.101*cos(j*pi/14),-.017,.144*sin(j*pi/14))) for j in range(15)]
    batch.pipe(band,.009,headset,7)
    for s in (-1,1):
        shoulder=base+Vector((s*.183,.04,.395))
        elbow=base+Vector((s*.209,.181,.173))
        wrist=base+Vector((s*.126,.423,.288))
        oval(shoulder,[(-.061,.04,.051,0),(-.017,.07,.073,.004),(.018,.072,.065,.006),(.046,.05,.045,.009)],shirt,12)
        batch.rod(shoulder,elbow,.077,shirt,12,.058)
        batch.rod(elbow,wrist,.057,shirt,12,.038)
        grip=wrist+Vector((0,.053,.017))
        oval(grip,[(-.041,.016,.023,0),(-.019,.028,.047,0),(.011,.032,.051,0),(.037,.024,.027,0)],face,14)
        batch.rod(grip+_Z*.055,grip-_Z*.077,.016,headset,10)
        batch.rod(grip-_Z*.077,base+Vector((0,.476,.193)),.015,headset,10)
        batch.rod(head+Vector((s*.072,-.014,.0)),head+Vector((s*.115,-.014,.0)),.051,headset,16,.042)
    batch.rod(base+Vector((0,.476,.193)),base+Vector((0,.444,.012)),.024,headset,10)


def build_airliner(name='Transport', flying=False, occupied=False):
    """Create a complete mesh assembly. Rotate props about their local Y axes.

    The returned empty is the single placement handle. With flying=False its
    origin sits on the ground between projected nose and tail. Flying=True puts
    the fuselage axis level through the origin, with partial wheel retraction,
    an anonymous pilot and a translucent propeller sweep for rendering.
    """
    root=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type='PLAIN_AXES'
    root.empty_display_size=.45
    plates=[_surface('Clad %d'%i,(.665*d,.69*d,.715*d),.91,.247+.012*i,True)
            for i,d in enumerate((1.,.935,.988,.898))]
    al=plates[0]
    silver=_surface('Polished edges',(.75,.77,.79),.96,.158,True)
    rail=_surface('Brushed fittings',(.43,.455,.465),.83,.301,True)
    seal=_surface('Gaskets',(.009,.012,.016),.12,.455)
    seams=_surface('Seams',(.076,.085,.097),.62,.38)
    red=_surface('Oxide vermilion',(.369,.022,.008),.16,.265,True,.2)
    blue=_surface('Petrol enamel',(.013,.04,.068),.24,.26,True,.22)
    black=_surface('Anti-glare',(.012,.017,.019),.08,.455,True)
    tires=_surface('Rubber',(.016,.018,.020),0.,.68,True)
    gold=_surface('Tip yellow',(.91,.52,.047),.16,.32)
    smoke=_surface('Exhaust',(.12,.092,.083),.72,.4,True)
    glass=[_surface('Cabin glass %d'%i,(.006*d,.016*d,.021*d),.27,.093+.012*i,False,.52,True)
           for i,d in enumerate((1.,.62,1.45))]
    upholstery=_surface('Upholstery',(.032,.044,.053),.04,.65)
    dark=_surface('Inside',(.009,.008,.008),.0,.79)
    cloth=_surface('Window drapes',(.395,.315,.203),.0,.78)
    cabin=_surface('Cabin wall',(.128,.104,.072),.0,.83)
    glow=_surface('Cabin bounce',(.49,.331,.19),.0,.9)
    for mat,level in ((cabin,.075),(cloth,.129),(glow,.42)):
        lit=mat.node_tree.nodes.get('Principled BSDF')
        lit.inputs['Emission Color'].default_value=mat.diffuse_color
        lit.inputs['Emission Strength'].default_value=level
    # Main and tailwheel centres in an unpitched aircraft frame.
    my,mz,mr=3.18,-2.39,.594
    ty,tz,tr=-8.24,-.855,.239
    dy,dz=my-ty,mz-tz
    pitch=0. if flying else asin((mr-tr)/sqrt(dy**2+dz**2))-atan2(dz,dy)
    R=Matrix.Rotation(pitch,3,'X')
    # Centre the projected footprint including the position light and fin.
    off=Vector((0,.0315 if flying else .21228,0 if flying else mr-my*sin(pitch)-mz*cos(pitch)))
    body=_Batch(); trim=_Batch(); wing=_Batch(); under=_Batch(); engines=_Batch()
    # Stations specify half width, keel and crown. The crown steps down ahead
    # of the cockpit, giving the aircraft its low short rounded nose.
    loft=[(-9.84,.018,.29,.33),(-9.64,.205,.15,.46),(-9.05,.32,-.015,.62),
          (-8.2,.405,-.16,.74),(-7.18,.55,-.317,.849),(-5.5,.80,-.595,.99),
          (-3.2,1.075,-.965,1.177),(-.85,1.233,-1.221,1.295),(1.5,1.265,-1.285,1.34),
          (4.65,1.26,-1.262,1.34),(6.02,1.207,-1.179,1.308),(6.85,1.122,-1.059,1.24),
          (7.43,1.021,-.99,1.113),(7.78,.954,-.949,.91),(8.27,.857,-.866,.442),
          (8.55,.792,-.817,.322),(9.16,.683,-.729,.211),(9.58,.49,-.613,.089),
          (9.78,.283,-.454,-.042),(9.85,.025,-.276,-.226)]
    cache={}
    def profile(y):
        if y not in cache:
            w,b,t=_interp(loft,y)
            cache[y]=(w,(t+b)/2,(t-b)/2)
        return cache[y]
    def hull(y,a,d=0):
        w,h,r=profile(y)
        return Vector(((w+d)*cos(a),y,h+(r+d)*sin(a)))
    def side(s,y,z,d=0):
        w,h,r=profile(y)
        return Vector((s*(w*sqrt(max(0,1-((z-h)/r)**2))+d),y,z))
    def top(y,x,d=0):
        w,h,r=profile(y)
        return Vector((x,y,h+r*sqrt(max(0,1-(x/w)**2))+d))
    stations=[loft[0][0]]
    for u,v in zip(loft,loft[1:]):
        n=max(4,int((v[0]-u[0])*4.5))
        stations.extend(u[0]+(v[0]-u[0])*i/n for i in range(1,n+1))
    circum=64
    def skin(i,j):
        k=int((stations[min(i,len(stations)-1)]+10)/1.06)
        return plates[(k*7+(j//8)*5+(j//8)*k)%4 if k%4==0 else (j//12+k)%3]
    holes=[]
    def cut(points):
        path=[]
        for p in points:
            w,h,r=profile(p.y)
            a=atan2((p.z-h)/r,p.x/w)
            if a<-.5*pi:
                a+=_TAU
            path.append(Vector((p.y,a)))
        if sum(p.x*q.y-p.y*q.x for p,q in zip(path,path[1:]+path[:1]))<0:
            path.reverse()
        holes.append(path)

    def skin_shell():
        # Trim the loft in unwrapped (station, angle) coordinates. Pass each
        # aperture as a constrained face so all its interior triangles can be
        # omitted. This is data-only and never depends on selection or mode.
        verts=[Vector((y,_TAU*j/circum)) for y in stations for j in range(-16,49)]
        loops=[]
        for path in holes:
            loops.append(list(range(len(verts),len(verts)+len(path))))
            verts.extend(path)
        uv,_,faces,_,_,origin=delaunay_2d_cdt(verts,[],loops,0,1.e-6)
        indices={}
        remap=[]
        for p in uv:
            y,a=p
            if a>pi*1.5-.00001:
                a=-pi*.5
            key=(round(y,6),round(a,6))
            if key not in indices:
                indices[key]=len(body.v)
                body.v.append(hull(y,a))
            remap.append(indices[key])
        for f,o in zip(faces,origin):
            if o:continue
            y,a=sum((uv[k] for k in f),Vector((0.,0.)))/3
            m=skin(max(0,bisect_right(stations,y)-1),int((a%_TAU)*circum/_TAU))
            body.face([remap[k] for k in f],m,True)
        for y,flip in ((stations[0],False),(stations[-1],True)):
            pts=[hull(y,j*_TAU/circum) for j in range(circum)]
            body.poly(pts[::-1] if flip else pts,al)

    # Split each panel line only where a window, fairing or door covers it.
    for k in range(-9,10):
        y=k*1.015+.085
        def arc(a,b):
            n=max(3,int((b-a)*13.5))
            trim.pipe([hull(y,a+(b-a)*j/n,.0014) for j in range(n+1)],.0026,seams,4)
        if 6.45<y<8.51:
            arc(pi-.061,_TAU+.061)
        elif -3.9<y<5.56:
            arc(pi+.076,_TAU-.076)
            arc(.88,pi-.88)
        else:
            trim.pipe([hull(y,_TAU*j/80,.0015) for j in range(80)],.0026,seams,4,True)
        for j in range(106):
            a=_TAU*j/106
            if ((-3.92<y<5.64 and -.076<sin(a)<.775) or (6.4<y<8.6 and sin(a)>.061)):continue
            trim.dot(hull(y+.021,a,.0037),(cos(a),0,sin(a)),.0058,rail)
    # A seam along the top of each coachline ends the lower arcs.
    for s in (-1,1):
        trim.pipe([hull(-3.98+i*9.82/64,-.076 if s>0 else pi+.076,.0018) for i in range(65)],.002,seams,4)
    for a in (.88,2.262,-.74,pi+.74,-1.56):
        trim.pipe([hull(y,a,.001) for y in stations[2:-3] if y<6.4 or sin(a)<0],.003,seams,4)

    for s in (-1,1):
        # Narrow painted coachlines wrap the fuselage without any branding.
        for h,width,mat in ((-.085,.115,blue),(.015,.032,red)):
            ys=[-7.9+i*17.40/115 for i in range(116)]
            def stripe(y,j):
                width_scale=min(1,(y+8)/2.75,(9.54-y)/1.65)
                center=h+max(0.,-y-3.25)*.057-max(0.,y-7.0)*.11
                return side(s,y,center+j*width*width_scale,.008)
            trim.net([[stripe(y,j) for j in (-.5,0,.5)] for y in ys],mat,False,reverse=s>0)

        def aperture(y,z,w,h,rad,mat,border=.028,d=.009):
            rows=[]
            for t,lift in ((0,0),(.009,.011),(border,.016),(border+.014,.018),(border+.023,.011)):
                rows.append([side(s,y+u,z+v,d+lift) for u,v in _rounded(w-2*t,h-2*t,max(.01,rad-t))])
            trim.net(rows,lambda i,j:(rail,silver,seal,seal)[i],reverse=s<0)
            cut(rows[-2])
            trim.net([rows[-2],[p-_X*s*.043 for p in rows[-2]]],seal)
            # Interior reveals, dark cabin, seat shoulders and occasional
            # gathered curtains give the glass a physical depth.
            x=side(s,y,z).x
            def wall(p,q,a,b):
                trim.poly((p,q,a,b),cabin)
            rim=[Vector((x+s*.036,y+u*w*.608,z+v*h*.77)) for u,v in ((1,1),(-1,1),(-1,-1),(1,-1))]
            innerwall=[p-_X*s*.59 for p in rim]
            # Leave the outer reveal just behind the loft, including on taper.
            rim=[side(s,p.y,p.z,-.025) for p in rim]
            for j in range(4):
                wall(rim[j-1],rim[j],innerwall[j],innerwall[j-1])
            trim.poly(innerwall,cabin)
            if 1.1<y<1.3 or -1.2<y<-.75 or 5.2<y<5.3:
                trim.poly([Vector((x-s*.536, y+u, z+v)) for u,v in ((-.25,.024),(.12,.024),(.12,.16),(-.25,.16))],glow)
            ctr=Vector((x-s*.329,y-.116,z-.101+.045*sin(y*4.327)))
            trim.lathe(ctr,_Z,[(-.06,.129),(.13,.121),(.197,.097),(.208,.071)],upholstery,10)
            if y>.95 or y<-1.2:
                curtain=[]
                for j in range(5):
                    curtain.append([side(s,y-w*.49+w*(.42+.25*cos(y*4.281)+.09*cos(j*1.33))*i/10,z+(j/4-.5)*h,
                                         -.073+.009*cos(i*2.77)) for i in range(11)])
                trim.net(curtain,cloth,False,reverse=s<0)
            # Subdivide the curved glazing. Small changes in glass angle catch
            # the sky independently across the cabin.
            # An even grid follows the skin. Shared normals give the moving
            # cloud reflections a continuous tangent across the pane.
            tilt=.023*sin(y*12.781+s*1.23)
            glazed=[]
            hw=w*.5-border-.020
            hh=h*.5-border-.020
            cr=max(.012,rad-border-.018)
            for j in range(19):
                v=hh*(j/9-1)
                u=hw-cr+sqrt(max(0,cr*cr-max(0,abs(v)-hh+cr)**2))
                def pane_x(t):
                    # Slight differences in the angle and camber of the glass.
                    q=d+.0075+tilt*t+.002*(1.-(t/hw)**2)
                    return side(s,y+t,z+v,q)
                glazed.append([pane_x(u*(i/12-1)) for i in range(25)])
            trim.net(glazed,mat,False,reverse=s<0)
            for i,pt in enumerate(rows[1]):
                if i%5==2:trim.dot(pt+_X*s*.0016,_X*s,.0047,seams)
        for i in range(8):
            y=5.27-i*1.036
            aperture(y,.279,.523,.437,.072,glass[(i+(s>0))%3])
        cy=-3.46
        corners=_rounded(.914,1.505,.169,8)
        doorframe=[]
        for (u,v),(u1,v1) in zip(corners,corners[1:]+corners[:1]):
            steps=max(1,int(16*max(abs(u-u1),abs(v-v1))))
            doorframe.extend((u+(u1-u)*i/steps,v+(v1-v)*i/steps) for i in range(steps))
        trim.pipe([side(s,cy+u,v+.075,.015) for u,v in doorframe],.010,seal,7,True)
        trim.pipe([side(s,cy+u*1.05,v*1.035+.075,.013) for u,v in doorframe],.009,silver,6,True)
        for i,(u,v) in enumerate(doorframe):
            if i%2==0:
                trim.dot(side(s,cy+u*1.074,v*1.056+.075,.008),(s,0,v*.6),.006,rail)
        aperture(cy,.295,.398,.378,.08,glass[1])
        trim.rod(side(s,cy+.288,-.065,.03),side(s,cy+.407,-.065,.036),.019,silver)
        trim.rod(side(s,cy+.392,-.065,.008),side(s,cy+.392,-.065,.045),.039,rail,12)
        trim.rod(side(s,cy+.392,-.065,.045),side(s,cy+.392,-.065,.048),.013,seal,10)
        # Small service panel below the rear windows, conforming to the shell.
        p=[]
        contour=_rounded(.846,.346,.051)
        for (u,v),(b,c) in zip(contour,contour[1:]+contour[:1]):
            steps=max(1,int(19*max(abs(u-b),abs(v-c))))
            p.extend(side(s,-2.171+u+(b-u)*i/steps,-.507+v+(c-v)*i/steps,.005) for i in range(steps))
        trim.pipe(p,.0046,seams,5,True)
        for dy in (-.28,.28):
            trim.rod(side(s,-2.171+dy,-.382,.004),side(s,-2.171+dy,-.382,.014),.028,rail,12)
        for z in (-.415,.095,.59):
            trim.rod(side(s,cy-.453,z-.06,.025),side(s,cy-.453,z+.06,.025),.022,rail)
        # Split windshield, quarterlights and sliding side lights.
        def pane(mapper,cols=7,rows=6):
            def g(u,v):
                return mapper(u,v)
            edge=([g(i/cols,0) for i in range(cols)]+[g(1,i/rows) for i in range(rows)]
                  +[g(1-i/cols,1) for i in range(cols)]+[g(0,1-i/rows) for i in range(rows)])
            p=g(.5,.5)
            flip=(g(.6,.5)-p).cross(g(.5,.6)-p).dot(Vector((p.x,p.y-6,p.z)))<0
            trim.net([[g(i/cols,j/rows) for i in range(cols+1)] for j in range(rows+1)],glass[0],False,reverse=flip)
            cut(edge)
            trim.net([edge,[p*.967+Vector((0,.208,0)) for p in edge]],seal)
            trim.pipe(edge,.023,rail,8,True)
            for j in range(0,len(edge),2):
                p=edge[j]
                normal=Vector((p.x,p.y-6.7,p.z)).normalized()
                trim.dot(p+normal*.024,normal,.0055,seams)
            trim.pipe([g(.023+.954*i/cols,.033) for i in range(cols)]+
                      [g(.977,.033+.934*i/rows) for i in range(rows)]+
                      [g(.977-.954*i/cols,.967) for i in range(cols)]+
                      [g(.023,.967-.934*i/rows) for i in range(rows)],.013,seal,6,True)
        def front(u,v):
            y=8.415-.651*v-.318*u
            return top(y,s*(.032+u*(.624+.037*v)),.013)
        pane(front)
        def qtr(u,v):
            p=front(1,v)
            y=p.y-.056-u*(p.y-.056-(7.46-.36*v))
            z=p.z+( .212+.612*v-p.z)*u
            return side(s,y,z,.019)
        pane(qtr)
        pane(lambda u,v:side(s,7.397-.36*v-u*(.786-.281*v),.207+.612*v+.047*u*v,.027))
        # A dark anti-reflection panel over the nose follows the curved crown.
        ys=[8.473+i*1.29/18 for i in range(19)]
        trim.net([[top(y-.303*u*(9.77-y)/1.3,s*u*profile(y)[0]*.77,.013)
                  for u in [i/10 for i in range(11)]] for y in ys],black,False,reverse=s<0)
        trim.pipe([front(.22+.52*i/12,.04+.55*i/12)+_Z*.023 for i in range(13)],.009,seams)
        trim.pipe([front(.61+.255*i/12,.363+.442*i/12)+_Z*.025 for i in range(13)],.013,seal)
        trim.rod(front(.22,.04),front(.22,.04)+_Z*.049,.022,rail,10)
        # Cockpit interior silhouettes.
        p=Vector((s*.462,6.81,.014))
        trim.net([[p+Vector((u,-.23*t,v+t)) for u,v in _rounded(.47,.153,.054)] for t in (.04,.57,.625)],upholstery,caps=True)
        trim.lathe((s*.462,6.677,.58),_Z,[(0,.124),(.104,.108),(.138,.082)],black,10)
    trim.lathe((0,6.186,.044),_Y,[(-.04,1.181),(.025,1.172)],dark,32)
    trim.poly([(-1,6.2,0),(1,6.2,0),(.807,8.1,0),(-.807,8.1,0)],dark)
    trim.rod((-.719,7.84,.139),(.719,7.84,.139),.164,black,16)
    trim.rod((-.79,7.759,.271),(.79,7.759,.271),.046,seal,12)
    skin_shell()
    if flying or occupied:
        _passenger_pilot(trim)
    # A continuous cambered section with a strong centre panel and thinner,
    # swept outer wings. All hinge seams follow the same loft as the skin.
    main=[(.04,3.97,-1.81,-.674,.154),(1.23,3.89,-1.75,-.641,.155),
          (3.58,3.68,-1.59,-.598,.15),(4.86,3.43,-1.54,-.515,.149),
          (8.3,2.28,-1.5,-.05,.137),(12.25,.99,-1.462,.487,.122),
          (13.68,.415,-1.39,.664,.118),(14.10,.122,-1.245,.716,.121),
          (14.36,-.13,-1.003,.756,.129),(14.47,-.40,-.741,.775,.139),
          (14.49,-.548,-.62,.779,.15)]
    stab=[(.01,-5.985,-9.36,.182,.12),(1.15,-6.286,-9.263,.24,.119),
          (3.515,-7.049,-9.011,.381,.107),(4.625,-7.496,-8.85,.448,.117),
          (4.996,-7.899,-8.61,.467,.131),(5.095,-8.212,-8.309,.471,.145)]
    fin=[(.138,-4.755,-9.684,0.,.094),(.868,-5.45,-9.744,0.,.091),
         (1.115,-6.426,-9.78,0.,.091),(1.605,-7.099,-9.814,0.,.095),
         (2.94,-7.825,-9.82,0.,.091),(3.613,-8.27,-9.682,0.,.101),
         (3.86,-8.726,-9.44,0.,.11),(3.916,-9.003,-9.126,0.,.11)]
    def foil(st,s):
        vertical=st is fin
        large=st is main
        props={}
        def at(a,t,v=1,lift=0):
            if a not in props:
                props[a]=_interp(st,a)
            lead,trail,h,f=props[a]
            chord=lead-trail
            thickness=f*chord*5*(.2969*sqrt(t)-.126*t-.3516*t**2+.2843*t**3-.1015*t**4)
            y=lead-chord*t
            c=h+v*(thickness+lift)
            if large:
                c+=chord*(.065*t*(1-t)+.024*(.5-t))
            return Vector((c,y,a)) if vertical else Vector((s*a,y,c))
        path=[st[0][0]]
        for u,v in zip(st,st[1:]):
            m=max(3,int((v[0]-u[0])*(3 if large else 4)))
            path.extend(u[0]+(v[0]-u[0])*i/m for i in range(1,m+1))
        chord=[(1-cos(i*pi/20))/2 for i in range(21)]
        def skinmat(i,j):
            a=path[i]
            t=chord[min(20,j if j<=20 else 41-j)]
            if vertical:
                if 2.96<a<3.4 or 1.73<a<1.88:
                    return red
                if 1.93<a<2.84:
                    return blue
            if large and t<.0245 and 4.79<a<13.93:
                return black
            if large and 12.57<a<12.97:
                return red
            if t>.755:
                return plates[3]
            return plates[(int(a*.79)+int(t*4.7))%3]
        def section(a):
            return [at(a,t) for t in chord]+[at(a,t,-1) for t in chord[:0:-1]]
        wing.net([section(a) for a in path],skinmat,reverse=vertical or s<0,caps=True)
        for face in (-1,1):
            aa=[a for a in path if a>(1.18 if large else (.43 if vertical else .38)) and a<st[-2][0]]
            hinge=.732 if large else (.636 if vertical else .674)
            for t in (.145,.41,hinge):
                trim.pipe([at(a,t,face,.003) for a in aa],.010 if t==hinge else .003,seams,5)
            spans=([1.7,2.7,4.72,5.59,6.51,7.47,8.43,9.38,10.35,11.32,12.28,13.25,13.91] if large
                   else ([1.1,1.87,2.63,3.265] if vertical else [1.1,1.88,2.66,3.43,4.22,4.75]))
            for k,a in enumerate(spans):
                trim.pipe([at(a,t,face,.002) for t in chord],.005 if k%3==0 else .003,seams,5)
                if large and face>0 and k%2==0:
                    for j in range(38):
                        trim.dot(at(a+.02,.046+.902*j/37,face,.005),_Z,.006,rail)
            for a in ([1.58,4.69,8.43,13.18] if large else ([1.18,3.74] if vertical else [1.03,4.57])):
                trim.pipe([at(a,hinge+(1-hinge)*j/8,face,.005) for j in range(9)],.009,seal,6)
            if large:
                for a in (2.09,4.96,6.77,8.11,9.37,11.03,12.43):
                    trim.rod(at(a,.684,face,.006),at(a,.778,face,.006),.019,rail)
                for a in (5.26,7.77,10.75):
                    p=at(a,.245,face,.008)
                    trim.lathe(p,face*_Z,[(0,.10),(.006,.095),(.008,.083)],rail,20)
                    trim.lathe(p,face*_Z,[(.008,.063),(.01,.062)],seams,20)
                if face>0:
                    # Narrow access treads close to the fuselage.
                    trim.net([[at(a,t,1,.012) for t in (.378,.48,.60,.71,.742)]
                              for a in (1.29,1.52,1.79)],black,False,reverse=s<0)
        if large:
            light=_surface('Starboard green',(.025,.30,.123),.25,.122,False,.5) if s>0 else red
            trim.lathe(at(14.38,.37),s*_X,[(-.04,.064),(.043,.071),(.121,.043),(.137,.014)],light,12)
            # Recessed landing lights in the leading edge.
            centre=at(9.6,.003)
            trim.lathe(centre,_Y,[(-.135,.102),(-.014,.122),(.027,.091)],rail,24)
            trim.lathe(centre,_Y,[(.021,.09),(.046,.076),(.057,.041)],silver,24)
    for s in (-1,1):
        foil(main,s)
        foil(stab,s)
    foil(fin,1)

    # Wheels, sidewalls, rim lips, recessed hubs and structural members.
    def wheel(c,r,small=False):
        c=Vector(c)
        def turn(profile,m,closed=False):
            under.lathe(c,_X,[(a*r,b*r) for a,b in profile],m,32 if small else 52,closed)
        tyre=[(-.205,.434),(-.25,.485),(-.294,.63),(-.293,.771),(-.26,.872),
              (-.195,.957),(-.126,.991),(-.073,.999),(-.049,.999),(-.044,.982),
              (-.03,1),(.03,1),(.044,.982),(.049,.999),(.073,.999),(.126,.991),
              (.195,.957),(.26,.872),(.293,.771),(.294,.63),(.25,.485),(.205,.434)]
        turn(tyre,tires,True)
        turn([(-.242,.426),(-.216,.458),(.216,.458),(.242,.426)],rail)
        for d in (-1,1):
            def lip(points,m):
                turn([(d*t,b) for t,b in (points if d>0 else points[::-1])],m)
            lip([(.239,.405),(.244,.387),(.249,.314)],seams)
            lip([(.248,.29),(.271,.276),(.284,.24)],al)
            lip([(.278,.152),(.329,.132),(.342,.115)],rail)
            if not small:
                for i in range(10):
                    a=i*_TAU/10
                    p=c+Vector((d*.28,.203*cos(a),.203*sin(a)))*r
                    under.rod(p,p+d*_X*.014,.015,seams,6)
                    p=c+Vector((d*.247,.344*cos(a),.344*sin(a)))*r
                    under.rod(p,p+d*_X*.009,.022,seal,10)
        if not small:
            turn([(-.299,.667),(-.298,.69),(-.294,.69),(-.294,.667)],black,True)
            turn([(.298,.69),(.299,.667),(.294,.667),(.294,.69)],black,True)
    ex=3.52
    for s in (-1,1):
        x=s*ex
        if flying:
            wheel((x,2.03,-1.002),mr)
            continue
        wheel((x,my,mz),mr)
        # Recessed dark wheel opening against the belly of the nacelle.
        def well(y,dx,lift=0):
            radius=_interp([(-.21,.384),(.403,.507),(1.34,.628),(2.41,.765),(3.215,.786),(3.7,.763)],y)[0]
            return Vector((x+dx,y,-.411-sqrt(max(.03,radius**2-dx*dx))-lift))
        wellrows=[]
        for j in range(20):
            t=pi*j/19
            y=2.363+cos(t)*1.041
            width=.42*(.18+.82*sin(t)**.51)
            wellrows.append([well(y,width*(k/8-1),.014) for k in range(17)])
        under.net(wellrows,black,False,reverse=True)
        for k in (0,-1):
            under.pipe([row[k] for row in wellrows],.014,rail)
        under.rod((x-.282,my,mz),(x+.282,my,mz),.069,rail,14)
        for d in (-1,1):
            foot=Vector((x+d*.224,my,mz))
            head=Vector((x+d*.34,3.46,-.982))
            p=foot.lerp(head,.315)
            q=foot.lerp(head,.538)
            under.rod(foot,p,.078,rail,12)
            under.rod(p,q,.053,silver,12)
            under.rod(q,head,.096,rail,14)
            for loc in (.27,.534,.684,.754):
                under.rod(foot.lerp(head,loc),foot.lerp(head,loc+.044),.109,seams,12)
            upper=(x+d*.242,1.01,-1.013)
            lower=foot.lerp(head,.132)
            under.rod(upper,lower,.048,rail,10)
            under.rod(upper,foot.lerp(head,.57),.035,seams)
            under.rod(foot.lerp(head,.335),foot+Vector((0,.143,.552)),.025,rail)
            under.rod(foot+Vector((0,.143,.552)),foot.lerp(head,.527),.023,rail)
            under.pipe([foot+Vector((.012,.061,.006)),foot+Vector((.035,.151,.112)),
                        p+Vector((.014,.106,0)),q+Vector((.014,.117,0)),head],.013,seal)
        under.rod((x-.326,3.346,-1.584),(x+.326,3.346,-1.584),.048,rail)
    wheel((0,ty,tz),tr,True)
    under.rod((0,ty+.237,-.571),(0,ty+.247,.085),.082,rail)
    for s in (-1,1):
        under.rod((s*.097,ty,tz),(s*.097,ty+.237,-.568),.038,rail)
        under.rod((s*.097,ty+.237,-.568),(0,ty+.237,-.48),.041,seams)
    under.rod((-.124,ty,tz),(.124,ty,tz),.035,rail,10)
    # Round polished cowlings. Deep black wells carry layered relief behind
    # the propellers, so neither engine reads as a solid silver cylinder.
    for s in (-1,1):
        x,z=ex*s,-.411
        center=Vector((x,0,z))
        def turn(prof,m,n=48,closed=False):
            engines.lathe(center,_Y,prof,m,n,closed)
        turn([(-1.088,.08),(-.81,.224),(-.215,.384),(.403,.507),(1.34,.628),
              (2.41,.765),(3.215,.786),(3.7,.763),(4.19,.742)],plates[1])
        for y,r in ((.4,.515),(1.35,.636),(2.45,.772),(3.225,.79)):
            turn([(y-.012,r),(y+.012,r)],rail)
        turn([(3.57,.785),(3.88,.808),(4.15,.817),(4.736,.803),
              (4.91,.791),(5.023,.739),(5.077,.675),(5.084,.623),
              (5.052,.59),(4.94,.569),(4.41,.552),(4.1,.502)],
             lambda i,j:seal if i>=9 else red if i>=4 else silver if i==3 else plates[j//8%3],64,True)
        turn([(4.335,.558),(4.4,.562)],seal)
        turn([(4.594,.812),(4.656,.81)],blue)
        turn([(4.715,.807),(4.73,.806)],seams)
        turn([(4.924,.788),(4.933,.784),(4.933,.778),(4.924,.777)],rail,64,True)
        turn([(5.073,.659),(5.083,.633),(5.084,.623),(5.074,.606)],silver,64,True)
        # Shingled cooling panels and two fastener rows on the rear skirt.
        for i in range(20):
            a=i*_TAU/20
            skirt=[]
            for h,rad in ((3.621,.826),(3.684,.827),(3.936,.817),(4.01,.814)):
                skirt.append([center+_Y*h+Vector((cos(b),0,sin(b)))*rad for b in
                              [a+.008+(.296*j/4) for j in range(5)]])
            engines.net(skirt,plates[(i%3)],False,reverse=True)
            engines.net([skirt[0],[center+_Y*3.621+(p-center-_Y*3.621)*.936 for p in skirt[0]]],seams,False)
            for k in (0,-1):
                engines.poly([skirt[0][k],skirt[-1][k],skirt[0][k]-Vector((cos(a),0,sin(a)))*.04],rail)
            for j in (0,1):
                theta=a+.062+.181*j
                n=Vector((cos(theta),0,sin(theta)))
                engines.dot(center+_Y*3.945+n*.821,n,.0082,seams)
                engines.dot(center+_Y*4.54+n*.817,n,.0074,seams)
            d=Vector((cos(a),0,sin(a)))
            engines.rod(center+d*.827+_Y*3.63,center+d*.812+_Y*3.976,.004,seams,5)
            engines.dot(center+d*.813+_Y*4.541,d,.011,rail)
        for i in range(9):
            a=(i+.25)*_TAU/9
            d=Vector((cos(a),0,sin(a)))
            tangent=d.cross(_Y)
            p=center+_Y*4.702
            engines.rod(p+d*.191,p+d*.554,.102,seams,10,.124)
            for j in range(7):
                pos=p+d*(.311+.033*j)
                engines.rod(pos,pos+d*.014,.119+j*.003,rail,12)
            for sign in (-1,1):
                engines.rod(p+d*.156+_Y*.176,p+d*.511+_Y*.134+tangent*sign*.062,.013,rail,6)
        turn([(4.68,.282),(4.843,.271),(4.99,.21),(5.067,.182),(5.136,.12)],rail,32)
        turn([(5.089,.148),(5.148,.147),(5.171,.125),(5.284,.118)],seams,24)
        # Top scoop and small lower intake.
        for h,c,rad in ((.746,4.193,.132),(-.694,4.302,.175)):
            p=center+_Z*h+_Y*c
            engines.lathe(p,_Y,[(-.869,.031),(-.43,rad*.845),(.065,rad),(.406,rad),
                                 (.419,rad*.873),(.38,rad*.795),(.264,rad*.785)],al,20,True)
            engines.rod(p+.28*_Y,p+.32*_Y,rad*.84,seal,20)
        # Warm discoloration on the short outlet beneath the cowling.
        p=center+Vector((s*.534,3.748,-.395))
        end=p+Vector((s*.279,-.674,-.243))
        engines.rod(p,end,.121,smoke,16,.091)
        engines.rod(end,end+Vector((s*.008,-.019,-.007)),.076,seal,16)
        # Separate prop mesh. Pivot coincides with the visible polished hub.
        prop=_Batch()
        hub=center+_Y*5.344
        prop.lathe(hub,_Y,[(-.115,.118),(-.083,.16),(.088,.16),(.148,.13),(.237,.115),
                            (.305,.092),(.345,.044),(.358,.014)],silver,32)
        prop.lathe(hub,_Y,[(.112,.156),(.137,.15)],seams,32)
        for j in range(6):
            a=j*pi/3
            p=hub+_Y*.143+Vector((cos(a),0,sin(a)))*.131
            prop.rod(p,p+_Y*.012,.012,seams,6)
        coverage=[]
        if flying:
            prop.lathe(hub,_Y,[(-.078,.139),(-.046,.217),(.048,.219),(.096,.152)],rail,36)
            coverage=[0.]*len(prop.v)
            swept=[_sweep_material(False),_sweep_material(True)]
            rings=[]
            for radius,weight in ((.182,.68),(.239,.47),(.364,.342),(.563,.265),
                                  (.904,.181),(1.165,.137),(1.45,.112),(1.536,.085),
                                  (1.664,.042),(1.702,.026),(1.724,.0)):
                row=[]
                for j in range(132):
                    a=j*_TAU/132
                    phase=3*(a+.277*s+.086*radius)
                    arc=.087+1.49*((1+cos(phase))*.5)**1.39
                    row.append(hub+Vector((radius*sin(a),.012,radius*cos(a))))
                    coverage.append(min(.97,weight*arc*(2.17 if radius>1.5 else 1.47)))
                rings.append(row)
            prop.net(rings,lambda i,j:swept[i>=7])
        for i in range(0 if flying else 3):
            a=(.37 if s<0 else -.24)+i*_TAU/3
            d=Vector((sin(a),0,cos(a)))
            t=_Y.cross(d)
            prop.rod(hub+d*.072,hub+d*.302,.093,rail,14,.072)
            prop.rod(hub+d*.188,hub+d*.251,.099,silver,14)
            rows=[]
            for r,w,twist in ((.266,.047,.98),(.344,.075,.80),(.523,.119,.618),
                              (.83,.127,.465),(1.13,.118,.351),(1.445,.095,.288),
                              (1.536,.089,.26),(1.633,.078,.249),(1.69,.054,.242),(1.707,.012,.24)):
                u=t*cos(twist)+_Y*sin(twist)
                v=d.cross(u)
                ctr=hub+d*r+t*(.037*sin(r*2.5)-.012)
                rows.append([ctr+u*(w*cos(j*pi/6))+v*(w*.152*sin(j*pi/6)) for j in range(12)])
            prop.net(rows,lambda l,j:gold if l>=6 else silver if j in (0,1,6) else black,caps=True)
        rotor=prop.publish(name+(' • Prop L' if s<0 else ' • Prop R'),root,R,off,hub)
        if flying:
            attr=rotor.data.attributes.new('swept_coverage','FLOAT','POINT')
            attr.data.foreach_set('value',coverage)
    # Two tiny red and green navigation lenses are paired with a clear
    # rear position light. The tail housing is wholly separate from the fin.
    trim.lathe((0,-9.753,.30),-_Y,[(0,.11),(.057,.09),(.105,.059)],al,16)
    trim.lathe((0,-9.858,.30),-_Y,[(0,.058),(.042,.041),(.055,.018)],silver,12)
    # Fine silhouette cues on the cabin roof and tail.
    trim.rod((0,4.19,1.31),(0,4.05,1.79),.039,rail,8,.016)
    trim.rod((0,4.05,1.79),(0,-8.518,3.62),.0035,seams,5)
    trim.rod((0,-.16,1.251),(0,-.236,1.53),.045,rail,10,.018)
    trim.lathe((0,2.16,1.318),_Z,[(0,.113),(.048,.103),(.066,.072)],rail,20)
    trim.lathe((0,2.16,1.376),_Z,[(0,.072),(.049,.069),(.089,.039)],red,20)
    if not flying:
        # The unloaded tyre profile is round. Compress only the contact patch,
        # preserving shoulder geometry while seating all three tyres at z=0.
        inv=R.transposed()
        for i,p in enumerate(under.v):
            q=R@p+off
            if q.z<.098:
                q.z=max(.0,q.z-(.006 if abs(q.x)<1 else .021)*(1-q.z/.098))
                under.v[i]=inv@(q-off)
    for label,batch in [('Fuselage',body),('Glazing and details',trim),('Flying surfaces',wing),
                        ('Undercarriage',under),('Nacelles',engines)]:
        batch.publish(name+' • '+label,root,R,off)
    return root
