import sys,json,struct,io,re
from pathlib import Path
import numpy as np
sys.path.insert(0,'/tmp/w/isl/tools')
import kaemesh, kaemap
d=open('/tmp/w/spike/t.glb','rb').read(); n=struct.unpack_from('<I',d,12)[0]; j=json.loads(d[20:20+n]); B=d[28+n:]
def acc(i):
    a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]
    c={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]; t={5126:'<f4',5123:'<u2',5125:'<u4',5121:'u1'}[a['componentType']]
    return np.frombuffer(B,t,a['count']*c,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,c)
def mtx(x):
    q=x.get('rotation',[0,0,0,1]); X,Y,Z,W=q
    R=np.array([[1-2*(Y*Y+Z*Z),2*(X*Y-Z*W),2*(X*Z+Y*W)],[2*(X*Y+Z*W),1-2*(X*X+Z*Z),2*(Y*Z-X*W)],[2*(X*Z-Y*W),2*(Y*Z+X*W),1-2*(X*X+Y*Y)]])
    return R*np.array(x.get('scale',[1,1,1])), np.array(x.get('translation',[0,0,0]))
out=[];k=0
for x in j['nodes']:
    if 'mesh' not in x: continue
    M,t=mtx(x)
    for p in j['meshes'][x['mesh']]['primitives']:
        a=p['attributes']; P=acc(a['POSITION'])@M.T+t; N=acc(a['NORMAL'])@np.linalg.inv(M); I=acc(p['indices']).reshape(-1,3).astype(int)
        if np.linalg.det(M)<0: I=I[:,::-1]
        g=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]); print(x['name'],'faces agree with normals:',bool(((g*N[I[:,0]]).sum(1)>0).all()),'y',P[:,1].min().round(3),P[:,1].max().round(3),'z',P[:,2].min().round(2),P[:,2].max().round(2))
# ---- the proposed route: .glb -> the map builder's own input
from PIL import Image
S=next(x for x in j['nodes'] if x['name']=='oot_spawn'); SM,St=mtx(S); SM=SM/np.linalg.norm(SM,axis=0)
o=Path('/tmp/w/spike/out'); o.mkdir(exist_ok=True)
files={'both':[],'look':[],'col':[]}
for x in j['nodes']:
    if 'mesh' in x:
        e=x.get('extras',{}); vis=e.get('oot_visible',True) and not x['name'].endswith('-colonly')
        M,t=mtx(x)
        for p in j['meshes'][x['mesh']]['primitives']:
            a=p['attributes']; P=(acc(a['POSITION'])@M.T+t-St)@SM; N=acc(a['NORMAL'])@np.linalg.inv(M)@SM; N/=np.linalg.norm(N,axis=1)[:,None]
            U=acc(a['TEXCOORD_0']); I=acc(p['indices']).reshape(-1,3).astype(int)
            if np.linalg.det(M)<0: I=I[:,::-1]
            files['both' if vis else 'col'].append((P,N,U,I,p.get('material')))
names=[re.sub('[^A-Za-z0-9]','',m['name'])[:16] for m in j['materials']]
toml='scene = "KaeGae_Spike"\nname = "Spike"\n'
for k,parts in files.items():
    if not parts: continue
    s=[];c=1
    for P,N,U,I,m in parts:
        s.append('usemtl '+(names[m] if m is not None else 'collision'))
        s+=['v %.6f %.6f %.6f'%tuple(q) for q in P]+['vn %.5f %.5f %.5f'%tuple(q) for q in N]+['vt %.6f %.6f'%(u,1-v) for u,v in U]
        s+=['f '+' '.join('%d/%d/%d'%(i+c,)*3 if 0 else f'{i+c}/{i+c}/{i+c}' for i in f) for f in I]; c+=len(P)
    (o/f'{k}.obj').write_text('\n'.join(s)); toml+=f'[[mesh]]\nfile = "{k}.obj"\n'+('visible = false\n' if k=='col' else '')
for m,nm in zip(j['materials'],names):
    i=j['images'][j['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]; v=j['bufferViews'][i['bufferView']]
    (o/f'{nm}.png').write_bytes(B[v.get('byteOffset',0):][:v['byteLength']])
    toml+=f'[[material]]\nname = "{nm}"\nalbedo = "{nm}.png"\nroughness = {m["pbrMetallicRoughness"]["roughnessFactor"]:.3f}\nsurface = "{m["extras"]["oot_surface"]}"\n'
Image.new('RGB',(4,4)).save(o/'c.png'); toml+='[[material]]\nname = "collision"\nalbedo = "c.png"\n'
(o/'map.toml').write_text(toml)
