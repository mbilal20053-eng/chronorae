import time,numpy as np
from PIL import Image
W,H=1920,1080
s=Image.open('assets/library/skull_trex/'+sorted(__import__('os').listdir('assets/library/skull_trex'))[0]).convert('RGB')
s=s.resize((2400,int(s.height*2400/s.width)),Image.LANCZOS)
print(s.size)
for name,flt in (('bilinear',Image.BILINEAR),('bicubic',Image.BICUBIC)):
    N=40;t0=time.time()
    for i in range(N):
        z=1.0+0.1*i/N
        ch=min(s.height,s.width*9/16)/z; cw=ch*16/9
        x0=(s.width-cw)/2+i*0.7; y0=(s.height-ch)/2
        f=s.resize((W,H),flt,box=(x0,y0,x0+cw,y0+ch))
        b=np.asarray(f).tobytes()
    print(name,(time.time()-t0)/N*1000,'ms')
# with extra numpy grain add
t0=time.time()
g=(np.random.default_rng(1).integers(-4,5,(H,W,1))).astype(np.int16)
for i in range(20):
    a=np.clip(np.asarray(f,np.int16)+g,0,255).astype(np.uint8)
print('grain ms',(time.time()-t0)/20*1000)
