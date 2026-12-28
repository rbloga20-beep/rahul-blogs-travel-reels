"""plan + voice + media -> index.html (HyperFrames), mixed sound, map and measured layout."""
import math, os, shutil, subprocess
import numpy as np
from net import *
from coords import AIR
from facts import CITY
import media

SR = 48000; h = SR // 100
rms = lambda x: float(np.sqrt((x ** 2).mean()) + 1e-9); db = lambda x: 10 ** (x / 20)
uri = lambda p: 'file:///' + p.replace('\\', '/').lstrip('/')


def snd(path, af='anull'): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-af', af, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32).copy()


def mixdown(W, P, C, T, D, music):
    def fit(x): y = np.zeros(int(D * SR), np.float32); n = min(len(y), len(x)); y[:n] = x[:n]; return y
    v = fit(np.fromfile(W + '/voice/voice.f32', np.float32))
    v = fit(np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', 'lowpass=f=7500,lowpass=f=7500,lowpass=f=7500', '-f', 'f32le', '-'], input=v.tobytes(), capture_output=True, check=True).stdout, np.float32).copy())
    e = np.array([rms(v[i:i + h]) for i in range(0, len(v) - h + 1, h)]); loud = e > db(-42)
    en = [rms(v[int(i / 30 * SR):int((i + 1) / 30 * SR)]) for i in range(int(D * 30))]; m = np.percentile(en, 92); en = [round(min(1, x / m), 2) for x in en]
    clean = 'highpass=f=60,lowpass=f=5000,afftdn=nf=-25'; m1 = snd(music, clean); f = 2 * SR; a = np.abs(m1) > db(-45); m1 = m1[a.argmax():len(a) - a[::-1].argmax()]; mu = m1
    while len(mu) < D * SR: k = np.linspace(0, 1, f); mu = np.concatenate([mu[:-f], mu[-f:] * np.sqrt(1 - k) + m1[:f] * np.sqrt(k), m1[f:]])
    mu = fit(mu); mu *= db(-31) / rms(mu); sp = np.zeros(len(mu), np.float32); s = np.repeat(loud.astype(np.float32), h); sp[:len(s)] = s
    w = int(.25 * SR); c = np.cumsum(np.insert(np.pad(sp, (w, w), 'edge'), 0, 0)); sm = (c[2 * w:] - c[:-2 * w])[:len(mu)] / (2 * w); mu *= np.power(10, 5 * (1 - sm) / 20); mu[-SR:] *= np.linspace(1, 0, SR); mu[:7200] *= np.linspace(0, 1, 7200)
    fx = np.zeros_like(v); last = {}

    def put(n, t, peak, dur=1.1):
        if t - last.get(n, -9) < .5: return
        last[n] = t; x = snd(f'{HERE}/assets/sfx/{n}.mp3', clean)[:int(dur * SR)]; x *= db(peak) / max(1e-6, abs(x).max()); q = min(len(x), int(.2 * SR)); x[-q:] *= np.linspace(1, 0, q); i = int(max(0, t) * SR); q = min(len(x), len(fx) - i); fx[i:i + q] += x[:q]
    ev = [('whoosh-short', T(s['at']) - .2, -23, .45) for s in P['scenes'] if s.get('wipe')] + [('click', T(q) + .3, -18, 1.1) for q, _ in P['pay']]
    ev += [('impact-bass-1', T(c['at']), -16, 1.1) if c['st'] == 'stamp' else ('pop', T(c['at']), -22, 1.1) for s in P['scenes'] for c in s['cards']]
    for x in sorted(ev, key=lambda x: x[1]): put(*x)
    raw = (v + mu + fx).astype(np.float32).tobytes(); g = 0.; out = W + '/assets/mix.wav'
    for _ in range(4):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', f'volume={g}dB,alimiter=limit=0.8:level=false', '-ac', '2', '-c:a', 'pcm_s16le', out], input=raw, check=True)
        l = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', subprocess.run(['ffmpeg', '-hide_banner', '-i', out, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True).stderr.decode(errors='ignore'))[-1]); g += -14 - l
    print('  sound', l, 'LUFS,', D, 's'); return en


def the_map(F):
    """India with the flight lines. The whole map sits right of the character."""
    m = lambda la: math.degrees(math.log(math.tan(math.pi / 4 + math.radians(la) / 2))); A = AIR.setdefault(F['topic']['iata'], tuple(F['topic'].get('air') or (0, 0)))
    lon0, lon1, la1, la0, X, Y, wd = min(67.5, A[0] - 5), max(97.6, A[0] + 5), max(37.4, A[1] + 5), min(6, A[1] - 5), 215, 655, 855      # India, and a place abroad too
    S = min(wd / (lon1 - lon0), 1000 / (m(la1) - m(la0))); X += (wd - (lon1 - lon0) * S) / 2
    pr = lambda lo, la: (round(X + (lo - lon0) * S, 1), round(Y + (m(la1) - m(la)) * S, 1)); o = dict(land='', india='')
    for k, R in load(HERE + '/assets/region.json'):
        for r in R:
            q = [pr(*c) for c in r]
            if max(a for a, _ in q) < -60 or min(a for a, _ in q) > 1140 or max(b for _, b in q) < -60 or min(b for _, b in q) > 1980: continue
            z = [q[0]]
            for c in q[1:]:
                if math.dist(c, z[-1]) >= 1.2: z.append(c)
            if len(z) > 2: o['india' if k == 'IND' else 'land'] += 'M' + 'L'.join(f'{a},{b}' for a, b in z) + 'Z'
    d = pr(*F['at']); air = pr(*AIR[F['topic']['iata']]); d = air if math.dist(d, air) < 40 else d; names = {v[0]: v for v in CITY.values()}; B = []; fr = []

    def label(p, text, fs):                                        # nearest free place around the dot, else the one that covers least
        w = len(text) * fs * .58; best = None; hit = lambda b, c: max(0, min(b[2], c[2]) - max(b[0], c[0])) * max(0, min(b[3], c[3]) - max(b[1], c[1]))
        spots = [(x, y, an) for y in range(-130, 171, 12) for x, an in ((26, 'start'), (-26, 'end'), (70, 'start'), (-70, 'end'))] + [(0, y, 'middle') for y in (-64, -104, 72, 100)]
        for dx, dy, an in sorted(spots, key=lambda q: abs(q[0]) + 1.3 * abs(q[1] - 14)):
            x = p[0] + dx - (w if an == 'end' else w / 2 if an == 'middle' else 0); b = (x - 8, p[1] + dy - fs * 1.08, x + w + 8, p[1] + dy + fs * .56)
            cost = sum(hit(b, c) for c in B) + 1e6 * (b[0] < 190 or b[2] > 1065)
            if best is None or cost < best[0]: best = (cost, b, [p[0] + dx, p[1] + dy, an])
            if not cost: break
        B.append(best[1]); return best[2]
    hot = F['money']['cities_en']; L = [n for n in ('Delhi', 'Bengaluru') if n not in hot and math.dist(pr(*names[n][2:]), d) > 12] + hot
    for n in L: p = pr(*names[n][2:]); B.append((p[0] - 18, p[1] - 18, p[0] + 18, p[1] + 18))
    B += [(490, 1565, 1080, 1920), (0, 1130, 400, 1920)]            # the fare card and the guide boy
    B.append((d[0] - 34, d[1] - 92, d[0] + 34, d[1] + 6)); o['dl'] = label(d, F['topic']['name'], 52); o['dn'] = F['topic']['name']; o['dest'] = d
    for i, n in enumerate(L): p = pr(*names[n][2:]); fr.append(dict(n=n, p=p, l=label(p, n, 42), hot=n in hot, bend=round((1 if p[0] < d[0] else -1) * (.22 + .1 * (i % 2)) * math.dist(p, d))))
    o['train'] = not F['money']['flight']; o['from'] = fr; far = [n for n in ('Delhi', 'Bengaluru', 'Mumbai') if n in names]; o['start'] = max((pr(*names[n][2:]) for n in far), key=lambda p: math.dist(p, d)) if math.dist(pr(*names[far[0]][2:]), d) < 150 else pr(*names[far[0]][2:])
    if F['topic'].get('country', 'India') != 'India':                 # the country itself in green on the opening map
        x, y = AIR[F['topic']['iata']]; inside = lambda r: sum((a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0] for a, b in zip(r, r[1:] + r[:1])) % 2
        near = lambda R: min(math.dist((x, y), c) for r in R for c in r)
        k, R = min(((k, R) for k, R in load(HERE + '/assets/region.json') if k != 'IND'), key=lambda q: -1 if any(inside(r) for r in q[1]) else near(q[1]))
        o['home'] = ''.join('M' + 'L'.join('%s,%s' % pr(*c) for c in r) + 'Z' for r in R)
    return o


def build(W, F, P, th, music):
    from playwright.sync_api import sync_playwright
    C = load(W + '/voice/cues.json'); end = C.pop('_end'); D = round(end + 1, 2); at = P['at']; T = lambda q: C[q[0]][at[f'{q[0]}.{q[1]}']][0]; P['days'] = len(F['days'])
    os.makedirs(W + '/fonts', exist_ok=True); shutil.copy(HERE + '/assets/fonts/Baloo2-Variable.ttf', W + '/fonts/'); shutil.copy(HERE + '/assets/gsap.min.js', W + '/assets/'); shutil.copy(HERE + '/assets/rb.png', W + '/assets/')
    if os.path.isdir(W + '/assets/e'): shutil.rmtree(W + '/assets/e')
    shutil.copytree(HERE + '/assets/e', W + '/assets/e')
    en = mixdown(W, P, C, T, D, music); M = {m['id']: m for m in P['media']['clips'] + [s['pic'] for d in F['days'] for s in d['spots'] if s.get('pic')] + [f['pic'] for f in F['foods'] if f.get('pic')]}
    ts = [T(s['at']) for s in P['scenes']]; assert ts == sorted(ts), 'scene order'; V = []; seen = {}
    for n, s in enumerate(P['scenes']):
        if s['bg']['k'] != 'clip': continue
        i = s['bg']['id']; a = max(0, ts[n] - .25); b = min(D, (ts[n + 1] if n + 1 < len(ts) else D) + .3); k = seen.get(i, 0); seen[i] = k + 1
        media.cut(M[i], f'{W}/assets/v{n}.mp4', b - a + .1, W, start=.5 + 4 * k); V.append((f'v{n}', a, b - a))
    x = open(HERE + '/template.html', encoding='utf-8').read(); js = lambda v: json.dumps(v, ensure_ascii=False)
    vids = '\n'.join(f'  <div class="sc" id="{v}"><div class="full" id="z_{v}"><video id="{v}_m" src="assets/{v}.mp4" muted playsinline data-start="{a:.2f}" data-duration="{d:.2f}" data-track-index="{2 + k % 2}"></video></div></div>' for k, (v, a, d) in enumerate(V))
    for k, v in dict(CHARACTER=open(HERE + '/character.js', encoding='utf-8').read(), MAP=js(the_map(F) if any(s['bg']['k'] in ('map', 'go') for s in P['scenes']) else {}), ENV=js(en), CUES=js(C), PLAN=js({k: P.get(k) for k in ('concept', 'start', 'scenes', 'pay', 'at', 'days', 'strip')}), THEME=js(th), VIDS=js([v[0] for v in V]),
                     D=str(D), NAME=F['topic']['name'].replace('&', 'and'), A=th['a'], B=th['b'], C=th['c'], TX=th['tx'], VIDEOS=vids).items(): x = x.replace(f'__{k}__', v)
    page = W + '/index.html'
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome'); g = b.new_page(viewport={'width': 1080, 'height': 1920}); err = []; g.on('pageerror', lambda e: err.append(str(e)[:300]))
        open(page, 'w', encoding='utf-8').write(x.replace('__LAY__', '{}')); g.goto(uri(page)); g.evaluate("document.fonts.load('800 100px \"Baloo 2\"','अA').then(()=>document.fonts.ready).then(()=>Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))).then(()=>1)")
        if err: raise RuntimeError('page: ' + ' | '.join(err))
        lay = g.evaluate('window.__layout()'); b.close()
    open(page, 'w', encoding='utf-8').write(x.replace('__LAY__', js({k: [round(a, 3) for a in v] for k, v in lay.items()})))
    return D


BOX = '''(t)=>{const tl=window.__timelines.main; tl.seek(t,false); const out=[],ch=[];
const vis=(e)=>{let o=1;for(let p=e;p&&p.id!=='root';p=p.parentElement){const s=getComputedStyle(p);if(s.display==='none'||s.visibility==='hidden')return 0;o*=+s.opacity;}return o;};
const seen=new Set(); const w=document.createTreeWalker(document.getElementById('root'),NodeFilter.SHOW_TEXT);
while(w.nextNode()){const n=w.currentNode;if(!n.data.trim())continue;let e=n.parentElement;if(/^(SCRIPT|STYLE)$/i.test(e.tagName))continue;if(e.closest('#c1'))continue;   // the name on the character's shirt is part of the drawing

 const box=e.closest('.card,.stamp,.rw,.mon,.title')||e; if(seen.has(box))continue;seen.add(box); if(vis(box)<.03)continue;
 const r=box.getBoundingClientRect();if(r.width<2||r.height<2)continue;const pad=14;const b=[r.left-pad,r.top-pad,r.right+pad,r.bottom+pad].map(Math.round);if(b[2]<0||b[0]>1080||b[3]<0||b[1]>1920)continue;out.push([...b,n.data.trim().slice(0,18)]);}
const c=document.getElementById('c1');if(vis(c)>.1){const r=c.getBoundingClientRect();ch.push(Math.round(r.left),Math.round(r.top),Math.round(r.right),Math.round(r.bottom));}
return {b:out,c:ch};}'''


def boxes(W, shots=()):
    """Where every text stands, ten times a second. Returns the real overlaps (empty list = fine)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome'); g = b.new_page(viewport={'width': 1080, 'height': 1920}); g.goto(uri(W + '/index.html')); g.evaluate('document.fonts.ready.then(()=>1)')
        n = int(g.evaluate('window.__timelines.main.duration()') * 10); R = [g.evaluate(BOX, i / 10) for i in range(n + 1)]
        for i, t in enumerate(shots): g.evaluate('t=>{window.__timelines.main.seek(t,false)}', t); g.screenshot(path=f'{W}/src/shot{i}.png')
        b.close()
    json.dump(R, open(W + '/voice/boxes.json', 'w', encoding='utf-8'), ensure_ascii=False); s = {}
    for i, f in enumerate(R):
        b = f['b']
        for q in b:
            if q[0] + 14 < 4 or q[2] - 14 > 1076: s.setdefault(('edge', q[4]), []).append(i / 10)
            if f['c']:
                c = f['c']; w = min(q[2] - 14, c[2] - 110) - max(q[0] + 14, c[0] + 110); e = min(q[3] - 14, c[3]) - max(q[1] + 14, c[1] + 50)
                if w > 40 and e > 30: s.setdefault(('character', q[4]), []).append(i / 10)
        for a in range(len(b)):
            for c in range(a + 1, len(b)):
                A, B = b[a], b[c]; w = min(A[2], B[2]) - max(A[0], B[0]) - 28; e = min(A[3], B[3]) - max(A[1], B[1]) - 28
                if w > 8 and e > 8: s.setdefault(('over', A[4], B[4]), []).append(i / 10)
    return [(*k, v[0], v[-1]) for k, v in s.items() if len(v) > 5]
