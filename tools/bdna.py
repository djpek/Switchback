import struct,re
class Blend:
    def __init__(s,path):
        b=s.b=open(path,'rb').read(); assert b[:9]==b'BLENDER17',b[:20]; o=17; s.blk=[]
        while True:
            code,sd,old,ln,nr=struct.unpack_from('<4sIQqq',b,o); s.blk.append([code.rstrip(b'\0').decode(),sd,old,ln,nr,o+32]); o+=32+ln
            if code[:4]==b'ENDB': break
        d=next(x for x in s.blk if x[0]=='DNA1'); s._dna(b[d[5]:d[5]+d[3]]); s.by={x[2]:i for i,x in enumerate(s.blk) if x[2]}
    def _dna(s,d):
        o=8; n,=struct.unpack_from('<i',d,o); o+=4; N=[]
        for _ in range(n): e=d.index(b'\0',o); N.append(d[o:e].decode()); o=e+1
        o=(o+3)&~3; o+=4; n,=struct.unpack_from('<i',d,o); o+=4; T=[]
        for _ in range(n): e=d.index(b'\0',o); T.append(d[o:e].decode()); o=e+1
        o=(o+3)&~3; o+=4; L=struct.unpack_from(f'<{n}h',d,o); o+=2*n; o=(o+3)&~3; o+=4; n,=struct.unpack_from('<i',d,o); o+=4; s.S=[]; s.size=dict(zip(T,L)); s.st={}
        for _ in range(n):
            t,c=struct.unpack_from('<hh',d,o); o+=4; F=[]; off=0
            for _ in range(c):
                a,m=struct.unpack_from('<hh',d,o); o+=4; nm=N[m]; k=8 if nm[0] in '*(' else L[a]
                for q in re.findall(r'\[(\d+)\]',nm): k*=int(q)
                F.append((T[a],nm,off,k)); off+=k
            s.S.append(T[t]); s.st[T[t]]=F
    def off(s,st,path):
        o=0
        for p in path.split('.'):
            for ty,nm,of,k in s.st[st]:
                if re.sub(r'[\*\(\)]|\[.*','',nm)==p: o+=of; st=ty; break
            else: raise KeyError((st,p,[f[1] for f in s.st[st]]))
        return o
    def ty(s,i): return s.S[s.blk[i][1]]
    def u(s,i,o,f='Q'): return struct.unpack_from('<'+f,s.b,s.blk[i][5]+o)[0]
    def ptr(s,i,o): return s.by.get(s.u(i,o))
    def cstr(s,i,o=0,n=300): a=s.blk[i][5]+o; return s.b[a:s.b.index(b'\0',a)].decode()
    def groups(s):
        G=[]
        for i,x in enumerate(s.blk):
            if x[0]=='DATA': G[-1][3]+=1
            else: G.append([x[0],s.cstr(i,s.off('ID','name')) if len(x[0])==2 else '',i,1])
        return G
if __name__=='__main__':
    import sys; B=Blend(sys.argv[1]); print(len(B.blk)); print([(g[0],g[1],g[3]) for g in B.groups()])
    for st in ('Mesh','AttributeStorage','Attribute','AttributeArray','Collection','CollectionObject','PackedFile','ImagePackedFile','FCurve','BezTriple'): print(st,B.size.get(st),[(a,b,c) for a,b,c,_ in B.st.get(st,[])][:70])
    i=next(g[2] for g in B.groups() if g[1]=='MEMM')
    for k in range(i,i+40):
        if k>i and B.blk[k][0]!='DATA': break
        print(k,B.ty(k),B.blk[k][1:5])
