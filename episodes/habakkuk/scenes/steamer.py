"""Original period-inspired civilian tramp steamer, in metres.
No external files or operator context required. Static geometry is shared
between calls. Local +Y points forward. Z=0 is the loaded waterline.
"""
import bpy
from mathutils import Vector
from math import sin, cos, pi
from random import Random

FUNNEL_OUTLET = (0., -6.5, 16.8)
_MESH = 'UT.CivilSteamer.110'
TAU = 2*pi

def build_steamer(name='Merchant'):
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 3
    bpy.context.collection.objects.link(root)
    mesh = bpy.data.meshes.get(_MESH)
    if not mesh:
        mesh = _construct()
    body = bpy.data.objects.new(name+' • hull and fittings',mesh)
    bpy.context.collection.objects.link(body)
    body.parent = root
    root['funnel_outlet'] = list(FUNNEL_OUTLET)
    return root

def _construct():
    verts, faces, ids, smooth, mats = [], [], [], [], []
    rnd = Random(1712)
    def mat(label, rgb, rough=.63, metal=.08, weather=0, emit=0):
        m = bpy.data.materials.new('Merchant • '+label)
        m.use_nodes = True
        m.diffuse_color = (*rgb,1)
        nt = m.node_tree
        b = nt.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value = (*rgb,1)
        b.inputs['Roughness'].default_value = rough
        b.inputs['Metallic'].default_value = metal
        if emit:
            b.inputs['Emission Color'].default_value = (*rgb,1)
            b.inputs['Emission Strength'].default_value = emit
        if weather:
            tex = nt.nodes.new('ShaderNodeTexCoord')
            n = nt.nodes.new('ShaderNodeTexNoise')
            n.inputs['Scale'].default_value = weather
            n.inputs['Detail'].default_value = 5
            n.inputs['Roughness'].default_value = .74
            ramp = nt.nodes.new('ShaderNodeValToRGB')
            for e,k,p in zip(ramp.color_ramp.elements,(.43,1.19),(.27,.69)):
                e.position = p
                e.color = (*(v*k for v in rgb),1)
            bump = nt.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value = .22
            bump.inputs['Distance'].default_value = .025
            nt.links.new(tex.outputs['Object'],n.inputs['Vector'])
            nt.links.new(n.outputs['Fac'],ramp.inputs[0])
            nt.links.new(ramp.outputs[0],b.inputs['Base Color'])
            nt.links.new(n.outputs['Fac'],bump.inputs['Height'])
            nt.links.new(bump.outputs[0],b.inputs['Normal'])
        mats.append(m)
        return len(mats)-1
    hull=mat('coal blue paint',(.045,.063,.071),.52,.32,.74)
    shoe=mat('red oxide',(.185,.043,.024),.64,.21,1.2)
    tar=mat('tar',(.014,.019,.022),.64)
    iron=mat('wet iron',(.093,.113,.111),.42,.45)
    grey=mat('salt paint',(.34,.355,.325),.64,.14,1.4)
    cream=mat('warm ivory',(.645,.59,.454),.58,.13,1.7)
    ochre=mat('yellow ochre',(.51,.265,.077),.57,.14,1.5)
    brass=mat('brass',(.43,.226,.069),.38,.66)
    stain=mat('oxide stains',(.125,.066,.044),.72,.18)
    rust=mat('rust',(.259,.086,.034),.72,.24)
    deck=mat('weathered deck',(.219,.159,.11),.73,.1,1.4)
    wood=mat('teak',(.256,.109,.046),.53,.12,1.7)
    cover=mat('oiled canvas',(.15,.173,.136),.86,0,2)
    rope=mat('hemp',(.41,.313,.184),.86)
    glass=mat('blue glazing',(.044,.107,.128),.15,.4)
    lit=mat('incandescent', (1.,.475,.145),.34,.05,0,3.4)
    fire=mat('lamp', (1.,.46,.10),.27,.05,0,12)
    red=mat('lifering',(.61,.115,.028),.56)
    def face(points,m,soft=False):
        i=len(verts)
        verts.extend(points)
        faces.append(tuple(range(i,i+len(points))))
        ids.append(m)
        if soft: smooth.append(len(faces)-1)
    def between(a,b,m,soft=False,flip=False):
        for j in range(len(a)):
            q=(a[j-1],a[j],b[j],b[j-1])
            face(q[::-1] if flip else q,m,soft)
    def box(x,y,z,w,l,h,m):
        a=[(x+u*w/2,y+v*l/2,z-h/2) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        b=[(X,Y,z+h/2) for X,Y,_ in a]
        face(a[::-1],m);face(b,m);between(a,b,m)
    def tube(a,b,r,m,n=8,r2=None):
        a,b=Vector(a),Vector(b)
        d=(b-a).normalized()
        u=d.orthogonal().normalized()
        v=d.cross(u)
        circ=[u*cos(TAU*i/n)+v*sin(TAU*i/n) for i in range(n)]
        A=[tuple(a+k*r) for k in circ]
        B=[tuple(b+k*(r if r2 is None else r2)) for k in circ]
        between(A,B,m,True)
        if r>.043: face(A[::-1],m);face(B,m)
    def cyl(x,y,z,r,h,m,n=12,r2=None):
        tube((x,y,z),(x,y,z+h),r,m,n,r2)
    def line(a,b,r=.025,m=tar):
        tube(a,b,r,m,5)
    def cable(a,b,sag=.35,r=.026,m=tar):
        prev=Vector(a)
        for i in range(1,8):
            f=i/7
            p=Vector(a).lerp(Vector(b),f)
            p.z-=4*f*(1-f)*sag
            line(prev,p,r,m)
            prev=p
    def oval(x,y,z,w,l,h,m,n=20,slope=0):
        a=[(x+w*.5*cos(i*TAU/n),y+l*.5*sin(i*TAU/n),z) for i in range(n)]
        b=[(X,Y+slope,z+h) for X,Y,_ in a]
        between(a,b,m,True);face(b,m);face(a[::-1],m)
    def rail(a,b,hh=.92,spacing=1.9,m=grey):
        A,B=Vector(a),Vector(b)
        n=max(1,round((B-A).length/spacing))
        for j in range(n+1):
            p=A.lerp(B,j/n)
            cyl(*p,.037,hh,m,5)
        for k in (.48,1):
            v=Vector((0,0,hh*k))
            line(A+v,B+v,.029 if k<1 else .04,m)
    # Fair waterplanes, with a raked stem, counter stern, flare and sheer.
    stations=[(-55,.04),(-54,2.7),(-52,4.65),(-49,6.0),(-45,6.96),(-40,7.36),(-32,7.5),(23,7.5),(30,7.38),(36,6.99),(41,6.05),(46,4.45),(51,2.12),(55,.045)]
    def beam(y):
        for (a,w),(b,v) in zip(stations,stations[1:]):
            if y<=b: return w+(v-w)*(y-a)/(b-a)
        return .045
    def sheer(y):
        return 4.15+1.47*(max(y,0)/55)**3+1.08*(max(-y,0)/55)**3
    def rise(y):
        return 1.93 if y>=41 else 1.49 if y<=-45 else 0
    def level(y):
        return sheer(y)+rise(y)
    def shell(s,y,k):
        h=sheer(y)
        z=(-6,-5.86,-5.39,-4.38,-2.48,-.21,.18,h-.28,h)[k]
        f=(.04,.67,.856,.967,.991,.998,1,1,1)[k]
        t=(h-z)/(h+6.)
        end=(abs(y)/55)**4
        return (s*beam(y)*f*(1-.39*t*end),y+(8.6 if y<0 else -3.85)*t*end,z)
    ys=sorted(set([y for y,_ in stations]+list(range(-54,55,3))))
    for y,Y in zip(ys,ys[1:]):
        for s in (-1,1):
            for k in range(8):
                q=(shell(s,y,k),shell(s,Y,k),shell(s,Y,k+1),shell(s,y,k+1))
                face(q if s>0 else q[::-1],shoe if k<5 else tar if k in (5,7) else hull,True)
        face([shell(-1,y,0),shell(-1,Y,0),shell(1,Y,0),shell(1,y,0)],shoe)
        step=rise((y+Y)/2)
        pts=[]
        for j in (y,Y):
            pts.append((beam(j),j,sheer(j)+step))
        a,b=pts
        c=(-b[0],b[1],b[2]);d=(-a[0],a[1],a[2])
        face([a,b,c,d],deck)
        for s in (-1,1):
            x,x2=s*a[0],s*b[0]
            if step:
                face([(x,y,sheer(y)),(x2,Y,sheer(Y)),(x2,Y,b[2]),(x,y,a[2])][::s],hull)
            # Closed bulwark at the ends, open rails on the main side decks.
            if step or abs(y)>34:
                face([(x,y,a[2]),(x2,Y,b[2]),(x2,Y,b[2]+.79),(x,y,a[2]+.79)][::s],hull)
                line((x,y,a[2]+.8),(x2,Y,b[2]+.8),.067,grey)
            else: rail((x,y,a[2]),(x2,Y,b[2]),.87,1.7,iron)
            line((x,y,sheer(y)-.23),(x2,Y,sheer(Y)-.23),.054,iron)
    for y in (-55,55):
        for k in range(8):
            face([shell(-1,y,k),shell(1,y,k),shell(1,y,k+1),shell(-1,y,k+1)],hull)
    for y in (-45,41):
        box(0,y,sheer(y)+rise(y)/2,beam(y)*2,.13,rise(y),grey)
    # Superstructure and wraparound bridge wings.
    def house(y,z,w,l,h,m,windows=True):
        box(0,y,z+h/2,w,l,h,m)
        box(0,y,z+h,w+.42,l+.42,.18,grey)
        if windows:
            for s in (-1,1):
                for j in range(int(l//1.42)):
                    p=y-l/2+1+j*1.42
                    tube((s*w/2,p,z+h*.6),(s*(w/2+.088),p,z+h*.6),.239,iron,10)
                    tube((s*(w/2+.089),p,z+h*.6),(s*(w/2+.105),p,z+h*.6),.167,lit if rnd.random()<.28 else glass,10)
                box(s*(w/2+.07),y+l/2-1,z+.94,.14,.8,1.88,wood)
                box(s*(w/2+.15),y+l/2-1,z+1.49,.04,.48,.5,glass)
    house(-3.6,4.04,11.6,16.4,2.43,grey)
    house(-2.9,6.51,9.05,14.35,2.34,cream)
    box(0,2.3,8.94,14.1,5.33,.25,grey)
    house(2.55,9.02,9.68,4.12,2.33,cream,False)
    box(0,2.55,10.34,9.9,4.29,1.02,wood)
    for j in range(11):
        x=(j-5)*.87
        box(x,4.715,10.36,.737,.065,.79,lit if j in (2,3,4,5,8) else glass)
        box(x,4.79,10.87,.83,.44,.066,cream)
    for s in (-1,1):
        for j in range(4):
            box(s*4.98,1.03+j*.976,10.36,.065,.78,.78,lit if j==2 else glass)
        box(s*5.98,4.85,9.54,2.1,.15,1,cream)
        box(s*6.98,2.61,9.54,.13,4.55,1,cream)
        rail((s*4.96,.04,9.07),(s*6.94,.04,9.07))
        for j in range(3):
            cyl(s*6.66,.42+2.1*j,4.16,.095,4.67,grey)
        for zz,x,ya,yb in [(6.59,5.91,-11.65,4.67),(8.96,4.65,-10.1,-.36),(11.47,4.92,.54,4.58)]:
            rail((s*x,ya,zz),(s*x,yb,zz))
        # Exterior stairs and side ladders.
        for z,x,y in [(4.21,6.18,-6.8),(6.64,5.08,-3.8)]:
            for j in range(11):
                box(s*x,y+j*.24,z+j*.214,.81,.27,.105,grey)
            for dx in (-.38,.38):
                line((s*x+dx,y,z+.73),(s*x+dx,y+2.64,z+3.08),.04,cream)
        for x in (2.2,3.0):
            cyl(s*x,2.1,11.47,.11,.6,brass)
        cyl(s*3.77,3.65,11.47,.2,.62,grey)
        cyl(s*3.77,3.65,12.09,.29,.18,iron)
    rail((-4.9,4.62,11.46),(4.9,4.62,11.46))
    rail((-4.9,.49,11.46),(4.9,.49,11.46))
    cyl(0,2.4,11.45,.102,3.48,grey,9,.057)
    cyl(0,2.4,14.93,.138,.24,fire)
    line((-1.89,2.4,13.78),(1.89,2.4,13.78),.062,grey)
    # Eyebrow over the wheelhouse and an open bridge-front catwalk.
    box(0,4.85,10.96,10.27,.58,.085,wood)
    rail((-5.77,4.76,6.61),(5.77,4.76,6.61),.86,1.4,cream)
    for j in range(-3,4):
        x=j*1.16
        tube((x,4.28,7.86),(x,4.37,7.86),.245,iron,14)
        tube((x,4.37,7.86),(x,4.4,7.86),.18,glass,14)
    for s in (-1,1):
        for j in range(4):
            x=s*(1.42+j*1.12)
            tube((x,4.6,5.54),(x,4.68,5.54),.209,iron,14)
            tube((x,4.68,5.54),(x,4.7,5.54),.147,glass,14)
        box(s*.46,4.68,5.16,.82,.15,1.92,wood)
        box(s*.46,4.78,5.56,.57,.055,.66,glass)
        for j in range(4):
            line((s*4.43,1.08+j,8.16),(s*6.59,1.08+j,8.89),.088,grey)
    # Aft-raked oval smokestack, band, rim and stays.
    for z,h,m,w in [(8.93,.68,iron,3.28),(9.61,4.32,ochre,2.83),(13.93,.68,cream,2.84),(14.61,2.04,tar,2.84),(16.65,.15,iron,3.01)]:
        oval(0,-6.5+(16.8-z)*.095,z,w,w*1.19,h,m,24,-h*.095)
    oval(0,-6.5,16.8,2.6,3.07,.018,tar)
    for s in (-1,1):
        for j in (-1,1):
            line((s*1.15,-6.24+j*.88,14.01),(s*4.39,-5.85+j*3.95,9.12),.029)
        cyl(s*1.48,-6.64,9.02,.092,6.09,iron)
    def vent(x,y,z,h,r,s):
        cyl(x,y,z,r,h,cream)
        tube((x,y,z+h),(x,y+s*r*2.25,z+h+.16),r*1.18,cream,14,r*1.65)
        tube((x,y+s*r*2.24,z+h+.16),(x,y+s*r*2.5,z+h+.16),r*1.68,cream,18)
        tube((x,y+s*r*2.5,z+h+.16),(x,y+s*r*2.53,z+h+.16),r*1.46,rust,18)
        tube((x,y+s*r*2.53,z+h+.16),(x,y+s*r*2.55,z+h+.16),r*1.13,tar,18)
    for s in (-1,1):
        vent(s*2.54,-3.55,8.96,2.54,.39,1)
        vent(s*2.44,-8.25,8.96,2.14,.35,-1)
        for y in (-15.5,7.2,36.3,-41):
            vent(s*5.15,y,level(y),1.89,.296,1 if y>0 else -1)
    # Carvel lifeboats, canvas covers and paired curved davits.
    for s in (-1,1):
        x=s*5.98
        def ring(z,w,l):
            return [(x+cos(TAU*i/24)*w,-7.35+sin(TAU*i/24)*l,z+.21*sin(TAU*i/24)**4) for i in range(24)]
        a=ring(6.83,.34,2.23);b=ring(7.52,1,3.51);c=ring(7.74,1.06,3.63)
        between(a,b,cream);between(b,c,wood);face(c,cover)
        for dy in (-2.67,2.67):
            yy=-7.35+dy
            cyl(x+s*.94,yy,6.06,.102,2.51,grey)
            line((x+s*.94,yy,8.57),(x+s*.56,yy,9.29),.099,grey)
            line((x+s*.56,yy,9.29),(x-.27*s,yy,9.4),.092,grey)
            line((x,yy,9.34),(x,yy,7.8),.047,rope)
        for dy in (-1.7,0,1.7):
            line((x-.81,-7.35+dy,7.88),(x+.81,-7.35+dy,7.88),.034,rope)
    # Hatch coamings, battened canvas, side passages and deck machinery.
    for i,(y,l,w) in enumerate([(12.98,9.75,9.12),(29.9,10.7,9.33),(-19.62,10.58,9.18),(-36.1,10.58,8.97)]):
        z=level(y)
        box(0,y,z+.22,w+.25,l+.25,1.15,iron)
        box(0,y,z+.83,w+.32,l+.32,.2,rust if i==1 else wood)
        box(0,y,z+.99,w,l,.18,cover if i!=2 else deck)
        for s in (-1,1):
            box(s*(w*.5-.12),y,z+1.09,.15,l,.11,wood)
            for j in range(7):
                yy=y-l/2+.55+j*(l-1.1)/6
                box(s*(w*.5+.2),yy,z+.72,.135,.19,.5,iron)
        for j in range(6):
            yy=y-l*.5+.34+j*(l-.68)/5
            box(0,yy,z+1.11,w,.115,.069,rope if j in (1,4) else iron)
    def winch(x,y,z):
        box(x,y,z+.13,2.52,1,.26,iron)
        for j in (-1,1):
            tube((x+j*.28,y,z+.56),(x+j*1.1,y,z+.56),.335,rope,12)
            for d in (.28,.98):
                tube((x+j*d,y,z+.56),(x+j*(d+.1),y,z+.56),.454,iron,12)
        cyl(x,y,z+.25,.335,.98,grey)
    for y in (21.1,-27.82):
        z=level(y)
        box(0,y,z+.39,7.52,3.99,.99,grey)
        box(0,y,z+.9,7.76,4.14,.13,iron)
        cyl(0,y,z+.95,.51,1.06,iron)
        cyl(0,y,z+1.99,.334,14.03,ochre,14,.194)
        cyl(0,y,z+16.02,.135,2.15,grey,10,.069)
        cyl(0,y,z+18.17,.113,.15,fire)
        cyl(0,y,z+13.67,.88,.155,iron)
        line((-3.1,y,z+15.58),(3.1,y,z+15.58),.082,grey)
        for s in (-1,1):
            winch(s*2.17,y,z+.97)
            for j in (-1,1):
                p=(s*.36,y+j*.29,z+2.03)
                q=(s*4.09,y+j*10.13,z+5.66)
                tube(p,q,.185,ochre,10,.127)
                tube(q,(q[0],q[1],q[2]+.38),.156,iron)
                line((s*.195,y,z+13.84),q,.044)
                cable(q,(s*5.89,y+j*7.28,level(y+j*7.28)+.39),.33,.03)
                line((s*.21,y,z+14.99),(s*6.71,y+j*3.57,level(y+j*3.57)+.05),.03)
            for dx in (.36,.82):
                line((s*dx,y,z+1),(s*dx,y,z+13.65),.024,iron)
            for j in range(27):
                line((s*.36,y,z+1.14+j*.46),(s*.82,y,z+1.14+j*.46),.028,grey)
    cable((0,21.1,22.06),(0,-27.82,22.24),1.58,.028)
    cable((0,21.1,21.58),(0,2.4,14.76),.61,.022)
    cable((0,-27.82,21.73),(0,-52.6,10.63),.67,.026)
    cable((0,21.1,21.8),(0,51.3,7.22),.64,.035)
    # Raised stern house, mooring equipment, skylights, rope coils.
    house(-49.05,5.93,6.55,4.92,2.17,cream)
    cyl(0,-52.6,6.5,.08,4.24,grey)
    box(0,-49.26,8.19,3.4,2,.22,wood)
    for j in range(5):
        box(-1.28+.64*j,-49.26,8.35,.53,1.76,.14,glass)
    for y in (46.14,-43.03):
        winch(0,y,level(y))
        for s in (-1,1):
            line((s*.75,y,level(y)+.47),(s*1.41,y+2.58,level(y+2.58)+.14),.114,tar)
    for y in (43.18,47.36,50.11,-47.12,-52.44,16.2,-21.48):
        for s in (-1,1):
            x=s*(beam(y)-1.02)
            z=level(y)
            box(x,y,z+.09,.69,1.47,.19,iron)
            for j in (-1,1):
                cyl(x,y+j*.39,z+.18,.183,.59,tar)
                cyl(x,y+j*.39,z+.77,.231,.084,iron)
    for x,y in ((-4,42.15),(3.58,44.39),(-5.8,12.8),(5.72,-17.65),(-5.45,-36.05)):
        for j in range(4):
            oval(x,y,level(y)+j*.069,.94,1.39,.063,rope,14)
        oval(x,y,level(y)+.264,.48,.96,.018,deck,14)
    for s in (-1,1):
        for y in (8.24,33.63,-31.24,-16.72):
            for j in range(2):
                yy=y+j*.87
                x=s*5.98
                z=level(yy)
                cyl(x,yy,z,.322,.84,rust if rnd.random()>.55 else iron)
                for dz in (.13,.66):
                    cyl(x,yy,z+dz,.335,.053,tar)
        for y in (-10.14,4,-34.26,28.3):
            x=s*(beam(y)-.17)
            z=level(y)+.57
            def pt(t):return (x,y+.37*cos(t),z+.37*sin(t))
            for j in range(16):
                line(pt(j*TAU/16),pt((j+1)*TAU/16),.085,cream if j%4==0 else red)
        # Rubbed paint and scuppers along the side.
        for y in range(-40,40,3):
            x=s*beam(y)
            z=sheer(y)
            box(x,y,z-.54,.045,.437,.119,tar)
            if abs(y)<31 and rnd.random()<.73:
                drop=rnd.uniform(.09,.83)
                face([(x+s*.022,y-.084,z-.60),(x+s*.022,y+.078,z-.60),(x+s*.012,y+rnd.uniform(-.12,.12),z-.6-drop)],stain)
        for j in range(8):
            y=-9.18+j*1.79
            x=s*7.49
            tube((x,y,2.91),(x+s*.11,y,2.91),.194,iron,10)
            tube((x+s*.11,y,2.91),(x+s*.127,y,2.91),.132,tar,10)
    mesh=bpy.data.meshes.new(_MESH)
    mesh.from_pydata(verts,[],faces)
    for m in mats:mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',ids)
    for i in smooth:mesh.polygons[i].use_smooth=True
    # Weld coincident corners for continuously shaded round sections.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0002)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh
