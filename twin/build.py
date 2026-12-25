"""Build the editable facility and its web asset with Blender in background mode."""
import bpy, bmesh, math
from mathutils import Matrix
from pathlib import Path

out = Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
colors = dict(base='243549', wall='72899f', tile='b1c2d2', white='f2f7fc', steel='718799',
              ink='122339', black='081728', blue='2777da', cyan='38d8ff', teal='0bb9a1',
              mint='7deaca', amber='ffac38', orange='ed6428', red='ff4964', purple='9574ee')
mats={}
for name, hx in colors.items():
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=tuple((v/255)**2.2 for v in bytes.fromhex(hx))+(1,)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=mat.diffuse_color
    bsdf.inputs["Roughness"].default_value=.56
    mats[name]=mat

def part(name,x,y,z,a,b,c,col,axis=None,bevel=.025):
    bm=bmesh.new()
    if axis:
        bmesh.ops.create_cone(bm,cap_ends=True,segments=24,radius1=a,radius2=a,depth=c)
        if axis!='Z':
            bm.transform(Matrix.Rotation(math.pi/2,4,'X' if axis=='Y' else 'Y'))
    else:
        bmesh.ops.create_cube(bm,size=1)
        bm.transform(Matrix.Diagonal((a,b,c,1)))
    if bevel:
        bmesh.ops.bevel(bm,geom=list(bm.edges),offset=min(bevel,a*.15,b*.15,c*.15),
                        segments=2,affect='EDGES')
    mesh=bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.parent=root
    obj.location=(x,y,z)
    mesh.materials.append(mats[col])
    return obj

def cyl(x,y,z,r,h,col,axis='Z'):
    return part('Drum',x,y,z,r,r,h,col,axis)

def box(x,y,z,a,b,c,col):
    return part('Panel',x,y,z,a,b,c,col)

def monitor(x,y,z):
    box(x,y,z+.2,.12,.12,.4,'steel')
    box(x,y,z+.51,1,.12,.63,'ink')
    box(x,y-.07,z+.51,.91,.025,.53,'blue')
    for j in range(5):
        box(x-.31+j*.15,y-.09,z+.36+j*.035,.09,.02,.08+j*.07,'cyan')

for i,key in enumerate(['server','lab','equipment']):
    root=bpy.data.objects.new(key,None)
    scene.collection.objects.link(root)
    root.location.x=(i-1)*6.45
    accent=['blue','teal','amber'][i]
    box(0,0,-.26,6.26,6.26,.48,'base')
    for x in range(6):
        for y in range(6):
            box(x-2.5,y-2.5,-.01,.986,.986,.08,'tile')
    box(0,3,1.65,6.2,.2,3.4,'wall')
    box(0,3,3.37,6.23,.24,.12,'base')
    box(0,2.87,2.82,6,.06,.2,accent)
    for s in [-1,1]:
        box(s*3,1.83,1.57,.16,2.34,3.2,'wall')
        box(s*3,-1.15,.29,.16,3.64,.6,'wall')
        box(s*3,1.83,3.19,.2,2.38,.1,'base')
        box(s*3,-1.15,.6,.2,3.64,.08,'base')
    box(0,-3.13,-.18,5.85,.05,.08,accent)
    for x in [-2,0,2]:
        box(x,2.78,3.13,1.48,.18,.1,'white')
    if i==0:
        for x in [-2.04,-.72,.6,1.92]:
            box(x,1.62,1.36,1.14,1.36,2.64,'ink')
            box(x,1.62,2.71,1.12,1.32,.08,'steel')
            for j in range(10):
                z=.27+j*.24
                box(x,.92,z,1,.06,.198,'base')
                box(x-.12,.88,z,.59,.04,.094,'black')
                for k in range(2):
                    box(x+.3+k*.09,.87,z,.048,.034,.055,'cyan' if j%3 else 'mint')
            for s in [-1,1]:
                box(x+s*.54,.9,1.35,.033,.03,2.49,'blue')
        for x in [-1.8,1.8]:
            box(x,-1.44,.56,1.45,1.12,1.04,'white')
            cyl(x,-1.44,1.11,.48,.08,'ink')
            cyl(x,-1.44,1.17,.11,.16,'steel')
            for j in range(5):
                box(x,-2.01,.36+j*.12,1.12,.045,.05,'steel')
        for j in range(6):
            box(0,-2.5+j*.49,.04,.14,.28,.018,'blue')
    if i==1:
        for j in range(4):
            x=-2.1+1.4*j
            box(x,2.55,2.08,1.32,.62,1,'white')
            box(x,2.22,2.09,1.15,.04,.78,'teal')
            box(x,2.18,2.09,.05,.05,.74,'steel')
            box(x,1.97,.53,1.32,1.13,1,'white')
        box(0,1.93,1.08,5.64,1.23,.13,'base')
        monitor(-1.76,1.89,1.16)
        for x in [-1.51,1.51]:
            box(x,-.84,.56,2.28,1.12,1.05,'white')
            box(x,-.84,1.13,2.56,1.44,.15,'base')
            for j in range(3):
                box(x,-1.42,.28+j*.31,2.07,.04,.27,'wall')
                box(x,-1.47,.31+j*.31,.58,.055,.05,'steel')
            cyl(x,-2.18,.4,.08,.7,'steel')
            cyl(x,-2.18,.78,.43,.15,'teal')
            cyl(x,-2.18,.08,.34,.07,'base')
        for x,y in [(-2,-.8),(.5,2),(1.7,-.9)]:
            for j,col in enumerate(['cyan','purple','mint']):
                a=x+j*.34
                cyl(a,y,1.42,.145,.41,col)
                cyl(a,y,1.7,.074,.19,'white')
                cyl(a,y,1.81,.09,.07,col)
        monitor(.93,-.62,1.22)
        box(-.76,-.82,1.27,.49,.61,.1,'white')
        box(-.76,-.63,1.6,.13,.15,.65,'white')
        cyl(-.76,-.86,1.92,.12,.58,'ink').rotation_euler.x=-.38
    if i==2:
        for x in [-2,-.49]:
            cyl(x,1.65,1.35,.66,2.56,'steel')
            for z in [.19,2.55,1.86]:
                cyl(x,1.65,z,.69,.16,'amber')
            cyl(x,1.65,2.76,.17,.28,'orange')
            cyl(x,.97,1.44,.2,.12,'white','Y')
            box(x,.89,1.44,.028,.03,.24,'red').rotation_euler.y=.6
        cyl(-1.24,1.65,2.9,.115,1.76,'orange','X')
        for x in [1.18,2.23]:
            box(x,1.98,1.19,.95,1.27,2.29,'white')
            box(x,1.32,1.61,.69,.08,.49,'ink')
            box(x,1.26,1.63,.5,.05,.22,'cyan')
            for j in range(5):
                box(x,1.32,.45+j*.1,.6,.08,.045,'steel')
        for x in [-1.58,1.42]:
            box(x,-1.12,.18,2.39,1.65,.3,'base')
            cyl(x,-1.12,.97,.62,1.84,'amber','X')
            for j in range(7):
                cyl(x-.7+j*.2,-1.12,.97,.66,.075,'orange','X')
            cyl(x+.93,-1.12,.97,.48,.15,'base','X')
            box(x,-1.12,1.68,.7,.68,.26,'amber')
        for j in range(22):
            box(-2.67+j*.25,-2.46,.05,.136,.46,.025,'amber' if j%2 else 'ink').rotation_euler.z=-.32
    # Layered plinth, recessed channels, service lights and corner posts
    box(0,0,-.55,6.18,6.18,.16,'ink')
    box(0,0,-.71,6.34,6.34,.18,'base')
    box(0,-3.18,-.68,6.16,.045,.05,accent)
    for side in (-1,1):
        box(side*3.1,0,-.52,.04,6,.05,accent)
        box(side*2.92,2.73,1.65,.19,.19,3.38,'base')
        box(side*2.92,2.62,1.66,.06,.05,3.15,accent)
        box(side*3,.68,1.61,.21,.19,3.2,'base')
        box(side*3,.56,1.93,.05,.06,2.45,'white')
        for j in range(11):
            box(side*(.9+j*.166),-3.14,-.35,.09,.055,.14,'black')
        for y in [1,2.3]:
            box(side*2.84,y,2.74,.12,1.15,.09,'white')
    for x in [-2,0,2]:
        box(x,2.84,3.16,1.66,.13,.21,'base')
    if i==0:
        for x in [-2.04,-.72,.6,1.92]:
            for j in range(2):
                cyl(x,1.34+j*.61,2.78,.25,.051,'black')
                cyl(x,1.34+j*.61,2.81,.15,.028,'steel')
                cyl(x,1.34+j*.61,2.83,.073,.03,'ink')
            for j in range(10):
                box(x-.134,.852,.27+j*.24,.41,.024,.02,'cyan' if j%4==1 else 'steel')
        for y in [-2.53,-1.7,-.87,-.04]:
            for side in [-1,1]:
                box(side*.48,y,.04,.52,.72,.02,'steel')
                for j in range(7):
                    box(side*.48,y-.26+j*.086,.06,.45,.04,.02,'ink')
        for side in [-1,1]:
            for j in range(3):
                cyl(side*2.65,-.12+j*.13,.64,.045,1.5,'blue' if j else 'cyan','Y')
    if i==1:
        for x in [-1.4,0,1.4]:
            box(x,2.8,1.47,.03,.04,.62,'steel')
        for x in [1.2,1.76,2.32]:
            box(x,2.06,1.41,.46,.54,.53,'white')
            box(x,1.78,1.48,.35,.04,.21,'ink')
            box(x,1.75,1.49,.26,.02,.1,'cyan')
            for j in [-1,1]:
                cyl(x+j*.09,1.73,1.3,.04,.03,'red' if j<0 else 'teal','Y')
        for x,y in [(-1.63,1.38),(.97,-1.28)]:
            box(x,y,1.225,.83,.32,.05,'steel')
            for j in range(3):
                box(x,y-.1+j*.094,1.26,.73,.05,.02,'ink')
        for x in [-1.51,1.51]:
            box(x,-2.53,.99,.64,.1,.43,'teal')
            for side in [-1,1]:
                box(x+side*.24,-2.48,.87,.035,.05,.43,'base')
        for j in range(6):
            cyl(-.63+.19*j,1.63,1.37,.066,.4,'purple' if j%2 else 'blue')
            cyl(-.63+.19*j,1.63,1.59,.077,.066,'white')
        box(-.15,1.63,1.2,1.2,.29,.1,'white')
    if i==2:
        for x in [-2,-.49]:
            for j in range(3):
                cyl(x,.967,2.08+j*.1,.031,.35,'ink','X')
        for x in [-1.58,1.42]:
            for j in [-1,1]:
                cyl(x+j*.83,-1.12,.97,.67,.09,'base','X')
                box(x+j*.62,-1.12,.43,.16,1.23,.29,'steel')
            box(x,-1.49,1.7,.43,.04,.14,'black')
            for j in range(3):
                box(x-.13+j*.13,-1.53,1.7,.061,.03,.047,'mint')
        for j in range(3):
            cyl(2.65-j*.17,.39,1.53,.06,2.77,'orange' if j==1 else 'steel')
            cyl(2.65-j*.17,1.61,2.92,.06,2.48,'orange' if j==1 else 'steel','Y')
    part('sensor_'+key,0,-3.14,-.21,1.1,.11,.24,'mint')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'facility.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(out/'facility.glb'),export_format='GLB')
