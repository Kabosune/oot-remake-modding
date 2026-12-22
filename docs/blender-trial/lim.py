import sys,time,numpy as np
sys.path.insert(0,'/tmp/w/isl/tools'); import phsh,kaemesh
for r in (8,16,32,64,128,256):
    x=np.random.default_rng(1).uniform(r/2,r,100000); print('reach',r,'m worst rounding cm',round(abs(x-x.astype('<f2')).max()*100,2))
# vertices snapped to 1/64 m, stored from two different tile origins 64 m apart
x=np.round(np.random.default_rng(2).uniform(-32,32,100000)*64)/64
a=(x).astype('<f2').astype(float); b=(x+0-0).astype(float)
ok=all((((x+32)-c).astype('<f2').astype(float)+c==x+32).all() for c in (0.,32.,) for x in [np.round(np.random.default_rng(3).uniform(max(-32,c-64),0,50000)*64)/64])
print('1/64 m grid exact from both sides of a tile edge:',ok)
for n in (100,224,316):
    g=np.linspace(-60,60,n+1); X,Z=np.meshgrid(g,g,indexing='ij'); Y=np.sin(X/7)*np.cos(Z/9)*4
    v=np.c_[X.ravel(),Y.ravel(),Z.ravel()]; i=np.arange((n+1)**2).reshape(n+1,n+1)
    A,b,c,d=i[:-1,:-1].ravel(),i[1:,:-1].ravel(),i[:-1,1:].ravel(),i[1:,1:].ravel()
    t=np.r_[np.c_[A,c,b],np.c_[b,c,d]]
    s=time.time()
    try: r=phsh.generate(v,t,b"",bytes(0x40),bytes(16),b"\xff"*16); print(len(t),'triangles',len(r)//1024,'KB',round(time.time()-s,1),'s')
    except Exception as e: print(type(e),e)
