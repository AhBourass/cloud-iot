"""Build the editable facility and its web asset with Blender in background mode."""
import bpy, bmesh, math
from mathutils import Matrix
from pathlib import Path

out = Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
colors = dict(base='243549', wall='a7c0d0', tile='cfdee5', white='f2f7fc', steel='718799',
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
            for k in range(5):
                box(x,-1.44,1.16,.87,.047,.04,'steel').rotation_euler.z=k*math.pi/5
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
    part('sensor_'+key,0,-3.14,-.21,1.1,.11,.24,'mint')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'facility.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(out/'facility.glb'),export_format='GLB')
