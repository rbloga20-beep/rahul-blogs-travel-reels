"""TTS chunks -> one clean, tight voice track + start time of every phrase.
Cuts the spoken prompt at the start and the noise burst at the end, caps pauses, speeds up a little."""
import json,os,re,subprocess,sys
import numpy as np
P=os.environ['WORK']; SR=48000; h=SR//100; TEMPO=float(sys.argv[1]) if len(sys.argv)>1 else 1.05
START=[.12]        # one single take = one voice all the way
S=json.load(open(P+'/script.json',encoding='utf-8')); G=[S]
db=lambda x:10**(x/20); rms=lambda x:float(np.sqrt((x**2).mean())+1e-9)
def ff(x,af):
    return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar',str(SR),'-ac','1','-i','-','-af',af,'-f','f32le','-'],input=x.astype(np.float32).tobytes(),capture_output=True,check=True).stdout,np.float32).copy()
def lev(x): return 20*np.log10(np.array([rms(x[i:i+h]) for i in range(0,len(x)-h+1,h)]))
def gaps(l,th,mn):
    s=l>th; r=[];a=None
    for i,v in enumerate(np.append(s,True)):
        if not v and a is None:a=i
        if v and a is not None:
            if i-a>=mn:r.append((a,i))
            a=None
    return r
def heard_starts(y,words):
    """Forced alignment: Whisper gets the real script and tells where each phrase is spoken (25 s windows)."""
    from faster_whisper import WhisperModel
    from faster_whisper.tokenizer import Tokenizer
    from faster_whisper.audio import pad_or_trim
    a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar',str(SR),'-ac','1','-i','-','-ar','16000','-f','f32le','-'],input=y.astype(np.float32).tobytes(),capture_output=True,check=True).stdout,np.float32)
    m=WhisperModel('small',device='cpu',compute_type='int8',cpu_threads=os.cpu_count()); tk=Tokenizer(m.hf_tokenizer,True,task='transcribe',language='hi')
    rate=len(a)/16000/sum(len(w)+1.5 for w in words); res=[]; n=0; t0=0.
    while n<len(words):
        k=n; d=0
        while k<len(words) and d+(len(words[k])+1.5)*rate<19: d+=(len(words[k])+1.5)*rate; k+=1
        last=k==len(words); seg=a[int(t0*16000):int((t0+28)*16000)]
        if not last: seg=seg[:int((d+3)*16000)]
        f=m.feature_extractor(seg); enc=m.encode(pad_or_trim(f,3000)); toks=[tk.encode(' '+w) for w in words[n:k]]
        al=m.find_alignment(tk,[sum(toks,[])],enc,min(f.shape[-1],3000))[0]
        ends=np.cumsum([len(t) for t in toks]); pos=0; st={}
        for w in al:
            q=int(np.searchsorted(ends,pos,side='right')); st.setdefault(q,w['start']); pos+=len(w['tokens'])
        use=(k-n) if last else max(1,k-n-3)
        res+=[t0+float(st.get(q,0)) for q in range(use)]
        if last: break
        n+=use; t0=max(0,t0+float(st[use])-.12)
    return res
out=[];cues={};T=0.
for n,g in enumerate(G):
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-ss',str(START[n]-.12),'-i',f'{P}/voice/full1.wav','-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout,np.float32).copy()
    e=len(x)-1                                   # trailing burst: drop everything after the last quiet gap if it is noise
    L=lev(x); z=len(L)-1
    while L[z]<-100 or True:
        F=abs(np.fft.rfft(x[z*h:z*h+h]*np.hanning(h)))**2+1e-14; q=np.fft.rfftfreq(h,1/SR); k=F[(q>300)&(q<11000)]
        if L[z]>-100 and np.exp(np.log(k).mean())/k.mean()<.28 and (len(L)-z)>3 and L[z]>-40: break
        z-=1
    tail=(len(L)-z)*.01; x=x[:(z+1)*h+int(.02*SR)]; x[-960:]*=np.linspace(1,0,960)
    x=ff(np.clip(x,-1,1),"volume=-5dB,adeclick,deesser=i=0.5,afftdn=nf=-30,highpass=f=80,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1:g=3.5,lowpass=f=10500,acompressor=threshold=-21dB:ratio=3:attack=8:release=120:makeup=2")
    L=lev(x); keep=np.convolve(L>-42,np.ones(11),'same')>0
    y=[];i=0;runs=[]
    while i<len(keep):
        j=i
        while j<len(keep) and keep[j]==keep[i]: j+=1
        runs.append((keep[i],i,j)); i=j
    f=np.linspace(0,1,480)
    for k,a,b in runs:
        if k:
            s=x[a*h:b*h].copy(); s[:480]*=f; s[-480:]*=f[::-1]; y.append(s)
        elif a>0: y.append(np.zeros(int(min((b-a)*.01,.16)*SR),np.float32))
    y=ff(np.concatenate(y),f"rubberband=tempo={TEMPO}:transients=mixed:pitchq=quality"); y=y[:len(y)//h*h]; L=lev(y); y*=db(-17)/rms(y[np.repeat(L>-42,h)]); L=lev(y)
    ph=[(sc,[w.strip() for w in re.split(r'(?<=[,।?!])\s+',t) if w.strip()]) for sc,t in g]; fl=[(sc,i,w) for sc,ws in ph for i,w in enumerate(ws)]
    dur=len(L)*.01; W=np.array([len(re.sub(r'[ ,।?!]','',w))+1.5 for _,_,w in fl]); ex=W/W.sum()*dur
    est=heard_starts(y,[w for _,_,w in fl])+[dur]
    json.dump(est,open(P+"/voice/est.json","w"))
    C=[(0,0)]+[((a+b)/200,(b-a)/100) for a,b in gaps(L,-40,4) if a>5 and b<len(L)-5]+[(dur,0)]
    best={(0,0):(0,None)}
    for i in range(len(fl)):
        for j in range(1,len(C)):
            if i==len(fl)-1 and j!=len(C)-1: continue
            for k in range(j):
                if (i,k) in best:
                    d=C[j][0]-C[k][0]; c=best[(i,k)][0]+(d-ex[i])**2/ex[i]*.8+min(40,(C[j][0]-est[i+1])**2*30)-min(C[j][1],.3)*2.2
                    if (i+1,j) not in best or c<best[(i+1,j)][0]: best[(i+1,j)]=(c,k)
    j=len(C)-1; st=[]
    for i in range(len(fl),0,-1): j=best[(i,j)][1]; st.append(C[j][0]+(C[j][1]/2 if j else 0))
    st=[g if abs(g-q)<=.3 else q for g,q in zip(st[::-1],est)]; st=[max(st[:i+1]) for i in range(len(st))][::-1]   # no pause there: trust the heard time
    b=st[::-1]+[dur]; gn=[]                       # same loudness for every phrase, changed smoothly inside the pauses
    for a,c in zip(b,b[1:]):
        q0=y[int(a*SR):int(c*SR)]; l0=L[int(a*100):int(c*100)]; q0=q0[:len(l0)*h]; q0=q0[np.repeat(l0>-38,h)[:len(q0)]]; gn.append(float(np.clip(-17-20*np.log10(rms(q0)),-4,4)) if len(q0)>2*h else (gn[-1] if gn else 0.))   # very short phrase: keep the last gain, never NaN
    mid=[(a+c)/2 for a,c in zip(b,b[1:])]; y=y*db(np.interp(np.arange(len(y))/SR,sum([[a+.04,c-.04] for a,c in zip(b,b[1:])],[]),sum([[g0,g0] for g0 in gn],[]))).astype(np.float32); print('phrase gains',min(gn),max(gn))
    for (sc,i,w),t in zip(fl,st[::-1]): cues.setdefault(sc,[]).append([round(T+t,2),w])
    gap=np.zeros(int(.16*SR),np.float32); out+= [y,gap]; T+=len(y)/SR+.16
    print('chunk',n,'tail cut',round(tail,2),'len',round(len(y)/SR,2))
v=np.concatenate(out); assert np.isfinite(v).all(),'damaged audio'; v.astype(np.float32).tofile(P+'/voice/voice.f32'); cues['_end']=round(T,2)
json.dump(cues,open(P+'/voice/cues.json','w',encoding='utf-8'),ensure_ascii=False,indent=0); print('total',round(T,2))
