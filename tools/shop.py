import numpy as np,cv2,glob; from PIL import Image,ImageDraw,ImageFont
r=np.random.default_rng(31); W,H=4096,3200
fonts=[f for f in glob.glob('/usr/share/fonts/**/*.ttf',recursive=True) if 'Bold' in f and 'Mono' not in f and 'Italic' not in f and 'Oblique' not in f and any(k in f for k in('Liberation','DejaVu','Open','Lato','Roboto','Montserrat','Carlito','Caladea'))][:12]; print(len(fonts))
words=['CORNER DELI','PIZZA','COFFEE','PHARMACY','LAUNDRY','BOOKS','NAIL SALON','FLOWERS','HARDWARE','NOODLES','OPTICIAN','CLEANERS','BAKERY','','WINE & SPIRITS','BARBER']
pal=[(140,26,20),(20,40,92),(18,70,44),(226,218,196),(24,24,26),(196,120,24),(76,26,66),(232,230,226),(16,84,96),(120,20,34)]
im=Image.new('RGB',(W,H),(92,90,87)); rm=np.zeros((H,W,3),np.uint8); rm[...,0]=255; rm[...,1]=205; d=ImageDraw.Draw(im); x=0;k=0; L=[]
big=im; brm=rm; H=800
for cell in range(16):
    im=Image.new('RGB',(1024,H),(92,90,87)); rm=np.zeros((H,1024,3),np.uint8); rm[...,0]=255; rm[...,1]=205; d=ImageDraw.Draw(im); x,w=0,1024
    c=pal[k%len(pal)]; word=words[k%len(words)]; k+=1; lit=r.uniform(.55,1.15); warm=np.array([1.,.86,.64]) if r.random()<.65 else np.array([.92,.97,1.])
    n=[3,3,4,2][cell%4]; X0,X1=x+30,x+w-30
    for q in range(n):
        a,b=int(X0+q*(X1-X0)/n),int(X0+(q+1)*(X1-X0)/n)-10; door=q==n//2; y0,y1=236,784 if door else 690; hh,ww=y1-y0,b-a
        g=np.zeros((hh,ww,3),np.float32); yy=np.linspace(0,1,hh)[:,None,None]; g[:]=(.34-.22*yy)*lit*warm            # back wall, brighter near the ceiling
        for _ in range(3): lx=int(r.uniform(.1,.9)*ww); cv2.ellipse(g,(lx,int(hh*.06)),(int(ww*.09),6),0,0,360,tuple(float(v) for v in 1.5*lit*warm),-1,cv2.LINE_AA)
        if not door:
            for sy in np.arange(.34,.9,.155):                                                                        # shelves with goods
                Y=int(sy*hh); px=int(ww*.05)
                while px<ww*.93:
                    gw=int(r.uniform(9,30)); gh=int(r.uniform(.05,.125)*hh); col=np.array(r.choice([[.5,.12,.09],[.1,.22,.42],[.62,.52,.32],[.12,.32,.18],[.65,.62,.56],[.5,.34,.08],[.2,.18,.17]]))*lit*r.uniform(.5,.95); 
                    if r.random()<.86: g[Y-gh:Y,px:px+gw]=col*np.linspace(1.1,.75,gh)[:,None,None]
                    px+=gw+int(r.uniform(1,6))
                g[Y:Y+5]=.12*lit
        else: g[int(hh*.1):,int(ww*.2):int(ww*.8)]*=.7; cv2.rectangle(g,(8,int(hh*.12)),(ww-9,hh-10),(.10,.10,.10),6); cv2.rectangle(g,(ww-40,int(hh*.5)),(ww-32,int(hh*.66)),(.6,.6,.6),-1)
        g=cv2.GaussianBlur(g,(0,0),1.3); ref=np.linspace(0,1,ww)[None,:,None]; g+= .05*np.array([.8,.95,1.1])+.07*np.clip(np.sin((ref*5+yy*2.2)+r.random()*6),0,1)**4            # faint street reflection
        im.paste(Image.fromarray((np.clip(g,0,1)**(1/1.5)*255).astype(np.uint8)),(a,y0)); rm[y0:y1,a:b,1]=16; d.rectangle((a-6,y0-6,b+6,y1),outline=(44,44,45),width=7)
    if r.random()<.45: # striped or plain awning
        for s in range(X0-14,X1+14,46): d.rectangle((s,196,min(s+45,X1+14),276),fill=c if (s//46)%2 or r.random()<0 else tuple(min(255,int(v*.25+190)) for v in c))
        d.rectangle((X0-14,270,X1+14,276),fill=(30,30,30))
    d.rectangle((x+16,52,x+w-16,196),fill=c); d.rectangle((x+16,190,x+w-16,198),fill=(20,20,20)); dark=sum(c)<330; f=fonts[k%len(fonts)]; z=104
    while True:
        F=ImageFont.truetype(f,z); bb=d.textbbox((0,0),word,font=F)
        if bb[2]-bb[0]<w-90 or z<30: break
        z-=4
    word and d.text((x+w/2,124),word,font=F,fill=(244,240,226) if dark else (28,26,26),anchor='mm'); d.rectangle((x-9,0,x+9,H),fill=(104,101,97))
    big.paste(im,((cell%4)*1024,(cell//4)*H)); brm[(cell//4)*H:(cell//4+1)*H,(cell%4)*1024:(cell%4+1)*1024]=rm
im=big; rm=brm; H=3200; a=np.asarray(im).astype(np.float32); st=cv2.resize(r.random((100,128)).astype(np.float32),(W,H),interpolation=cv2.INTER_CUBIC)[...,None]; a*=.90+.16*st
Image.fromarray(np.clip(a,0,255).astype(np.uint8)).resize((2048,1600),Image.LANCZOS).save('app/assets/c_shop.webp',quality=80,method=6); Image.fromarray(rm).resize((1024,800)).save('app/assets/c_shop_r.webp',quality=80); im.resize((1400,1094)).save('shop.jpg')
