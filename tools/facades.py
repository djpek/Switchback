import numpy as np,cv2; from PIL import Image
r=np.random.default_rng(12); N=1024
def lin2(c): return (np.clip(c,0,1)*255).astype(np.uint8)
def noise(cells,seed,n=N):
    g=np.random.default_rng(seed); o=np.zeros((n,n),np.float32); a=1.
    for c in cells: q=g.random((c,c)).astype(np.float32); q=np.pad(q,2,mode='wrap'); s=n/c; o+=a*cv2.warpAffine(q,np.float32([[s,0,-1.5*s],[0,s,-1.5*s]]),(n,n),flags=cv2.INTER_CUBIC); a*=.55
    o-=o.min(); return o/o.max()
def wall(kind):
    n=noise((4,11,40),3)[...,None]; f=r.random((N,N,1)).astype(np.float32)
    if kind=='brick':
        im=np.full((N,N,3),.62,np.float32); bh,bw=N/ (13.2/.075),N/(12/.215)
        for i in range(int(N/bh)+1):
            y=int(i*bh); off=(i%2)*bw/2
            for j in range(-1,int(N/bw)+2): x=int(j*bw+off); im[y+1:int(y+bh),max(0,x+1):int(x+bw)]=.80+.24*r.random()
        return im*(.82+.3*n)
    return np.ones((N,N,3),np.float32)*(.86+.18*n)*(.96+.07*f)
def make(name,kind,bays,floors,win,sill,mull=(1,2),frame=.32,band=0,pil=0):
    im=wall(kind); rm=np.zeros((N,N,3),np.float32); rm[...,0]=1; rm[...,1]=.86; h=np.full((N,N),.5,np.float32); bw,fh=N/bays,N/floors
    if pil:
        for b in range(bays): x=int(b*bw); im[:,max(0,x-pil):x+pil]*=1.10; h[:,max(0,x-pil):x+pil]=.8
    if band:
        for f in range(floors): y=int((f+1)*fh)-1; im[max(0,y-band):y+2]*=1.08; h[max(0,y-band):y+2]=.8; im[y+2:y+8]*=.72
    for f in range(floors):
        for b in range(bays):
            w,hh=win[0]*bw,win[1]*fh; x0=int(b*bw+(bw-w)/2); y0=int((f+1)*fh-sill*fh-hh); x1,y1=int(x0+w),int(y0+hh); 
            im[max(0,y0-5):y0,max(0,x0-3):x1+3]*=.62; im[y1:y1+7,max(0,x0-5):x1+5]=np.minimum(1,im[y1:y1+7,max(0,x0-5):x1+5]*1.2); im[y1+7:y1+13,max(0,x0-3):x1+3]*=.7
            t=r.random(); base=np.array([.10,.13,.155])*(.55+.9*r.random()); g=np.linspace(1.5,.7,y1-y0)[:,None,None]*base; im[y0:y1,x0:x1]=g
            if t<.42: k=int((y1-y0)*r.uniform(.15,.8)); c=.42+.32*r.random(); im[y0:y0+k,x0+2:x1-2]=np.array([c,c*.97,c*.9])*(.9+.1*(np.arange(k)%5>1))[:,None,None]
            elif t<.5: im[y0:y1,x0:x1]=np.array([.62,.50,.30])*(.55+.4*r.random())
            rm[y0:y1,x0:x1,1]=.10; rm[y0:y1,x0:x1,2]=0; h[y0:y1,x0:x1]=.1; q=max(2,int(bw*.02))
            fr=np.array([frame]*3)
            for m in range(mull[0]+1): x=int(x0+(x1-x0)*m/mull[0]); im[y0:y1,max(x0,x-q):min(x1,x+q)]=fr; rm[y0:y1,max(x0,x-q):min(x1,x+q),1]=.5; h[y0:y1,max(x0,x-q):min(x1,x+q)]=.3
            for m in range(mull[1]+1): y=int(y0+(y1-y0)*m/mull[1]); im[max(y0,y-q):min(y1,y+q),x0:x1]=fr; rm[max(y0,y-q):min(y1,y+q),x0:x1,1]=.5
    st=noise((3,60),9)[...,None]; im*=.88+.2*st; Image.fromarray(lin2(im)).save(f'app/assets/c_{name}.webp',quality=80,method=6); Image.fromarray(lin2(rm)).resize((512,512)).save(f'app/assets/c_{name}_r.webp',quality=80)
    gx=(np.roll(h,-1,1)-np.roll(h,1,1))*3; gy=(np.roll(h,-1,0)-np.roll(h,1,0))*3; n=np.dstack([-gx,gy,np.ones_like(h)]); n/=np.linalg.norm(n,axis=2,keepdims=True); Image.fromarray(lin2(n*.5+.5)).resize((512,512)).save(f'app/assets/c_{name}_n.webp',quality=80)
make('brick','brick',5,4,(.42,.50),.24,(1,2),.75)
make('stone','stone',4,4,(.46,.60),.17,(2,2),.22,band=8,pil=14)
make('conc','stone',4,4,(.84,.46),.28,(3,1),.30,band=6)
# glass tower
im=np.zeros((N,N,3),np.float32); rm=np.zeros((N,N,3),np.float32); rm[...,0]=1; rm[...,1]=.06; rm[...,2]=.55; B,F=8,4
for f in range(F):
    for b in range(B):
        x0,x1=int(b*N/B),int((b+1)*N/B); y0,y1=int(f*N/F),int((f+1)*N/F); s=int(y0+(y1-y0)*.76); v=.8+.35*r.random(); im[y0:s,x0:x1]=np.array([.30,.40,.46])*v*np.linspace(1.12,.9,s-y0)[:,None,None]; im[s:y1,x0:x1]=np.array([.20,.26,.30])*(.95+.1*r.random()); rm[s:y1,x0:x1,1]=.25
        if r.random()<.18: im[y0:s,x0:x1]=np.array([.60,.56,.47])*(.7+.3*r.random())
for b in range(B+1): x=int(b*N/B); im[:,max(0,x-4):x+4]=.50; rm[:,max(0,x-4):x+4]=(1,.35,.8)
for f in range(F):
    for q in (0,.76): y=int((f+q)*N/F); im[max(0,y-3):y+4]=.46; rm[max(0,y-3):y+4]=(1,.35,.8)
Image.fromarray(lin2(im)).save('app/assets/c_glass.webp',quality=82); Image.fromarray(lin2(rm)).resize((512,512)).save('app/assets/c_glass_r.webp',quality=82)
# shopfronts, 24 m x 4.6 m
W,H=2048,400; im=np.full((H,W,3),.34,np.float32); rm=np.zeros((H,W,3),np.float32); rm[...,0]=1; rm[...,1]=.8; x=0; pal=[(.55,.10,.08),(.08,.16,.36),(.07,.27,.17),(.78,.74,.64),(.09,.09,.10),(.70,.43,.08),(.30,.10,.26),(.85,.85,.83)]; k=0
while x<W:
    w=int(r.uniform(230,430)); w=W-x if W-x-w<200 else w; c=np.array(pal[k%8]); k+=1; im[26:104,x+10:x+w-10]=c*(.85+.2*r.random()); im[104:112,x+10:x+w-10]=.08
    cc=(.92,.90,.84) if c.mean()<.45 else (.1,.1,.1); L=int((w-90)*r.uniform(.4,.85)); X=x+(w-L)//2
    while X<x+(w+L)//2-12: g=int(r.uniform(9,20)); im[46:84,X:X+g]=cc; im[56:74,X+3:X+g-3]=c if r.random()<.6 else np.array(cc); X+=g+5
    inside=np.array([.62,.52,.36])*r.uniform(.25,.9); n=max(2,w//120)
    for q in range(n):
        a,b=x+16+int(q*(w-32)/n),x+16+int((q+1)*(w-32)/n)-6; door=q==n//2; y1=392 if door else 352; g=np.linspace(1.25,.45,y1-118)[:,None,None]; im[118:y1,a:b]=inside*g*(.6+.8*cv2.resize(r.random((6,5)).astype(np.float32),(b-a,y1-118),interpolation=cv2.INTER_CUBIC))[...,None]; rm[118:y1,a:b,1]=.07; im[118:y1,a:a+5]=.16; im[118:122,a:b]=.16
    im[:,x:x+10]=.42; x+=w
Image.fromarray(lin2(im)).save('app/assets/c_shop.webp',quality=82); Image.fromarray(lin2(rm)).resize((1024,200)).save('app/assets/c_shop_r.webp',quality=80)
# sidewalk flags 6 m, roof 8 m
im=np.ones((N,N,3),np.float32)*(.58+.14*noise((5,17,60),21))[...,None]*(.94+.1*r.random((N,N,1))); g=N//4
for i in range(4):
    for j in range(4): im[i*g:(i+1)*g,j*g:(j+1)*g]*=.93+.13*r.random()
for i in range(4): im[i*g:i*g+3]*=.62; im[:,i*g:i*g+3]*=.62
for _ in range(70): cv2.circle(im,(int(r.integers(N)),int(r.integers(N))),int(r.integers(2,5)),(.42,.42,.41),-1,cv2.LINE_AA)
Image.fromarray(lin2(im)).save('app/assets/c_walk.webp',quality=78)
im=np.ones((N,N,3),np.float32)*(.36+.22*noise((4,9,33),22))[...,None]*(.9+.16*r.random((N,N,1)))
for i in range(0,N,128): im[i:i+4]*=.75
Image.fromarray(lin2(im)).resize((512,512)).save('app/assets/c_roof.webp',quality=76)
A=Image.new('RGB',(2000,500)); [A.paste(Image.open(f'app/assets/c_{n}.webp').convert('RGB').resize((398,398)),(i*400,0)) for i,n in enumerate(['brick','stone','conc','glass','walk'])]; A.paste(Image.open('app/assets/c_shop.webp').resize((1024,100)).convert('RGB').crop((0,0,1024,100)),(0,400)); A.save('fac.jpg')
