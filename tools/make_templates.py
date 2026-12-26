# Builds the .blend templates that the web page fills in. Run after changing app/src/switchback_blender.py, from the repo folder,
# with the bpy module (pip install bpy) at the Blender version you want to support:
#   for c in 0 1; do i=0; for n in 1000 7000 13000; do python tools/make_templates.py $c $n app/assets/tpl_$c$i; i=$((i+1)); done; done
import sys,os,json,runpy,struct,zlib,re; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import numpy as np
CITY,LEN,OUT=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]; sys.argv=['x']
import bpy; from PIL import Image; D='/tmp/tpl'; os.makedirs(D+'/textures',exist_ok=True); L=json.load(open('tools/lib.json')); B=bytearray()
def put(a): o=len(B); B.extend(a.tobytes()); B.extend(b'\0'*((4-len(B)%4)%4)); return [o,a.size]
P=np.array([[0,0,0],[1,0,0],[0,1,0]],'f4'); I=np.array([0,1,2],'u4'); U=np.array([[0,0],[1,0],[0,1]],'f4'); K=[('road','asphalt',0),('line','paint_white',0),('line','paint_yellow',0),('l','litter',0),('l','loose',0),('l','cracks',0),('g','steel',0),('verge','ground',None),('lawn','ground',None),('terrain','ground',0),('terrain','ground',3),('hills','ground',5)]+[('building '+k,'c_'+k,0) for k in('brick','stone','conc','glass','shop','roof')]+[('building base','c_walk',0),('sidewalk','c_walk',0),('building collision','wallcol',0)]
M=[]
for n,m,r in K:
    e=dict(name=n,mat=m,ring=r,part='0',p=put(P),uv=put(U),i=put(I))
    if m=='asphalt': e['uv2']=put(U)
    if m in('asphalt','ground') or m.startswith('c_'): e['c']=put(np.array([90,100,110]*3,'u1'))
    if m=='ground': e['w']=put(np.array([10,20,30,40,50,60,70,80,90,100,110,120],'u1'))
    M.append(e)
part=dict(p=put(P),n=put(np.array([[0,1,0]]*3,'f4')),u=put(U),c=put(np.array([[.1,.2,.3],[.4,.5,.6],[.7,.8,.9]],'f4')),i=put(I)); mat=sorted(L['mats'])[0]
KN=dict(tree='fir0',fern='fern0',rock='rock0',grass='grass0',under='PG 1',twig='twig0',post='post',sign='sign0',prop='lamp',clump='clump'); models={v:[[dict(part,mat=mat)] for _ in range(len(L['lib'][v]))] for v in KN.values()}
inst=[[v,1,2,3,.5,1,1,2,k] for k,v in KN.items()]; path=[[i,0,0,1,0,0,3,0] for i in range(LEN)]
json.dump(dict(version=1,city=bool(CITY),oneway=False,name='SB_ROOT',left=False,meshes=M,models=models,heights={v:9 for v in KN.values()},materials=list(L['mats'].values()),inst=inst,path=path),open(D+'/scene.json','w')); open(D+'/scene.bin','wb').write(bytes(B))
tx=set(re.findall(r'"([\w]+\.(?:webp|hdr))"',open('app/src/switchback_blender.py').read()))|{f'c_{k}{s}.webp' for k in('brick','stone','conc','glass','shop','roof','walk') for s in('','_n','_r')}|{d[q] for d in L['mats'].values() for q in('map','nmap') if d.get(q)}
for t in tx:
    if t.endswith('.webp'): Image.new('RGBA',(1,1)).save(D+'/textures/'+t,lossless=True)
    else: open(D+'/textures/'+t,'wb').write(open('app/assets/'+t,'rb').read())
ns=runpy.run_path('app/src/switchback_blender.py',run_name='sb')
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for x in (bpy.data.meshes,bpy.data.cameras,bpy.data.lights,bpy.data.materials,bpy.data.worlds):
    for d in list(x): x.remove(d)
ns['build'](D); S=bpy.context.scene; S['switchback']='Switchback road'
for i in bpy.data.images:
    if i.packed_file: i.filepath='//textures/'+os.path.basename(i.filepath)
for me in bpy.data.meshes:
    for a in [a.name for a in me.attributes]:
        if a.startswith('.select') or a in('sharp_face','sharp_edge','custom_normal'): me.attributes.remove(me.attributes[a])
    if re.search(r' L\d$',me.name): a=me.attributes.new('custom_normal','FLOAT_VECTOR','POINT'); a.data.foreach_set('vector',[0,0,1]*3)
    if me.name in('verge','lawn','terrain','terrain far','far hills'): me.uv_layers.remove(me.uv_layers[0])
    if me.name=='trunk collision': pass
PR={o.name:(o.data.name,[c.name for c in o.users_collection]) for o in bpy.data.objects if o.type=='MESH'}
for m in bpy.data.materials: m.use_fake_user=True
bpy.ops.wm.save_as_mainfile(filepath='/tmp/tpl/t.blend',compress=False)
from bdna import Blend; T=Blend('/tmp/tpl/t.blend'); O=lambda s,p:T.off(s,p)
off={k:O(*k.split(':')) for k in ['ID:name','Mesh:totvert','Mesh:totedge','Mesh:totpoly','Mesh:totloop','Mesh:poly_offset_indices','Mesh:attribute_storage.dna_attributes','Mesh:attribute_storage.dna_attributes_num','Mesh:mat','Mesh:totcol','Attribute:name','Attribute:data_type','Attribute:domain','Attribute:storage_type','Attribute:data','AttributeArray:data','AttributeArray:size','Collection:gobject','CollectionObject:next','CollectionObject:prev','CollectionObject:ob','Object:data','Object:mat','Object:matbits','Object:totcol','Object:loc','Object:rot','PackedFile:size','PackedFile:data','FCurve:bezt','FCurve:totvert','FCurve:rna_path','FCurve:array_index','ViewLayer:object_bases','ViewLayer:basact','Scene:r.sfra','Scene:r.efra','Scene:r.cfra','Scene:cursor.location','BezTriple:vec']}
man=dict(images=[i.name for i in bpy.data.images if i.packed_file],off=off,size={k:T.size[k] for k in('CollectionObject','Attribute','BezTriple')},sdna={k:T.S.index(k) for k in('CollectionObject','AttributeArray','PackedFile','FCurve','ViewLayer','Collection','Mesh','Object','Scene','Attribute','ImagePackedFile')},objects=PR,mats=L['mats'],blender=bpy.app.version_string,extra={m.name:sorted({n.image.name for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}) for m in bpy.data.materials})
BB=bytearray(T.b)
for g in T.groups():
    if g[0]=='IM':
        for k in range(g[2],g[2]+g[3]):
            x=T.blk[k]
            if x[3]>100000: BB[x[5]:x[5]+x[3]]=bytes(x[3])
T.b=bytes(BB); c=zlib.compressobj(9,zlib.DEFLATED,-15); 
open(OUT+'.tpl','wb').write(c.compress(T.b)+c.flush()); json.dump(man,open(OUT+'.json','w'),ensure_ascii=False); print(OUT,len(T.b),os.path.getsize(OUT+'.tpl'),len(T.blk)); print([(g[0],g[1]) for g in T.groups() if g[0] in('OB','ME','GR','CA','LA','AC','IM')][:90]); print(PR)
