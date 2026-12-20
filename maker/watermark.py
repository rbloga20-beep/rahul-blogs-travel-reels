"""Puts logo + @rahulblogsyt on a finished video, only in text-free space. usage: watermark_place.py IN.mp4 OUT.mp4 BRAND_DIR [preview]"""
import sys,json,subprocess,os
from PIL import Image
P=os.environ['WORK']; V,OUT,BR=sys.argv[1:4]; pre=len(sys.argv)>4
W,H=Image.open(BR+'/watermark.png').size; B=json.load(open(P+'/voice/boxes.json',encoding='utf-8')); N=len(B); M=22
D=float(subprocess.run(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=duration','-of','csv=p=0',V],capture_output=True,text=True).stdout)
X=(30,60,120,200,(1080-W)//2,1080-W-200,1080-W-120,1080-W-60,1080-W-30); A=[(x,y) for y in range(420,1801,20) for x in X]
hit=lambda p,b:p[0]-M<b[2] and p[0]+W+M>b[0] and p[1]-M<b[3] and p[1]+H+M>b[1]
free=[[not any(hit(p,b) for b in s['b']) and not (s['c'] and hit(p,s['c'])) for p in A] for s in B]
seg=[];i=0
while i<N:
    best=None
    for k,p in enumerate(A):
        j=i
        while j<N and free[j][k]: j+=1
        if j>i:
            v=(j-i)/10+2*(-abs(p[1]-1050)/1500-(.5 if p[1]>1500 else 0))
            if not best or v>best[0]: best=(v,k,j)
    if not best: i+=1; continue
    seg.append([i/10,min(best[2]/10,D),*A[best[1]]]); i=best[2]
seg=[s for s in seg if s[1]-s[0]>=.7]
bad=sum(1 for i,s in enumerate(B) for a,b,x,y in seg if a<=i/10<b for q in s['b'] if q[0]<x+W and q[2]>x and q[1]<y+H and q[3]>y)
lg=[(i/10,q[4]) for i,s in enumerate(B) for q in s['b'] if q[0]+12<190 and q[2]>40 and q[1]+12<185 and q[3]>58]
print('spots',len(seg),'covered %.1f of %.1f s'%(sum(s[1]-s[0] for s in seg),D),'| text overlaps',bad,'| logo overlaps',lg[:3]); assert not bad and not lg
fc='[1:v]scale=150:-1:flags=lanczos,format=rgba,colorchannelmixer=aa=0.95[l];[0:v][l]overlay=40:58:format=auto[v0];[2:v]format=rgba,split=%d%s;'%(len(seg),''.join(f'[s{k}]' for k in range(len(seg))))
for k,(a,b,x,y) in enumerate(seg):
    fc+=f"[s{k}]trim=0:{b-a-.1:.2f},setpts=PTS-STARTPTS,fade=t=in:st=0:d=0.2:alpha=1,fade=t=out:st={b-a-.3:.2f}:d=0.2:alpha=1,setpts=PTS+{a+.05:.2f}/TB[w{k}];[v{k}][w{k}]overlay={x}:{y}:eof_action=pass:format=auto[v{k+1}];"
fc+=f'[v{len(seg)}]'+('scale=720:-2,' if pre else '')+'format=yuv420p[v]'; open(P+'/voice/fc.txt','w').write(fc)
q=['-preset','veryfast','-crf','24'] if pre else ['-preset','fast','-crf','17','-maxrate','8M','-bufsize','16M','-profile:v','high']
subprocess.run(['ffmpeg','-v','error','-y','-i',V,'-loop','1','-framerate','30','-i',BR+'/logo.png','-loop','1','-framerate','30','-i',BR+'/watermark.png','-filter_complex',fc,'-map','[v]','-map','0:a','-t',str(D),'-r','30','-c:v','libx264',*q,'-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','copy','-movflags','+faststart',OUT],check=True)
