import time,subprocess,sys,numpy as np
from PIL import Image
src=Image.open('assets/library/skeleton_full/'+__import__('os').listdir('assets/library/skeleton_full')[0]).convert('RGB')
print(src.size)
W,H=1920,1080
sc=max(2400/src.width,1)
s=src.resize((int(src.width*sc),int(src.height*sc)),Image.LANCZOS) if sc>1 else src.copy()
if s.width>2600: s=s.resize((2400,int(s.height*2400/s.width)),Image.LANCZOS)
print(s.size)
vig=np.ones((H,W,1),np.float32)
t0=time.time(); N=60
for i in range(N):
    z=1.0+0.1*i/N
    cw=min(s.width,s.height*16/9)/z; ch=cw*9/16
    x0=(s.width-cw)/2+i; y0=(s.height-ch)/2
    f=s.transform((W,H),Image.EXTENT,(x0,y0,x0+cw,y0+ch),Image.BICUBIC)
    a=np.asarray(f); b=a.tobytes()
print('ms/frame transform+bytes',(time.time()-t0)/N*1000)
enc=sys.argv[1]
args={'x264':['-c:v','libx264','-preset','veryfast','-crf','20'],'qsv':['-c:v','h264_qsv','-global_quality','22','-preset','veryfast']}[enc]
p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','24','-i','-']+args+['-pix_fmt','yuv420p' if enc=='x264' else 'nv12','review/b.mp4'],stdin=subprocess.PIPE)
fr=b
t0=time.time()
for i in range(240): p.stdin.write(fr)
p.stdin.close(); p.wait()
print(enc,'encode fps',240/(time.time()-t0))
