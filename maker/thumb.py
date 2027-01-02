"""Cover picture of a reel: real photo of the place, very big name, our own boy, one number. 1080x1920; everything that matters stays inside the 4:5 middle (profile grid)."""
import io, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/')
uri = lambda p: 'file:///' + p.replace('\\', '/').lstrip('/')
LOOKS = [dict(slab='#ffd21f', ink='#111a3d', pop='#e5162d'), dict(slab='#ff4d2e', ink='#ffffff', pop='#0f2f8f'), dict(slab='#19c37d', ink='#06251a', pop='#e5162d'), dict(slab='#ffd21f', ink='#111a3d', pop='#0b7a4b')]
POSES = dict(point=[22, 12, 118, 34], both=[128, 30, 128, 30], chin=[24, 8, 150, -128], wow=[58, 112, 58, 112])
PAGE = '''<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Pop;src:url("__F__/brand/Poppins-Black.ttf")}
@font-face{font-family:Baloo;src:url("__F__/maker/assets/fonts/Baloo2-Variable.ttf");font-weight:400 800}
*{box-sizing:border-box;margin:0}body{width:1080px;height:1920px;overflow:hidden;position:relative;background:#111a3d;font-family:Baloo;font-weight:800}
.bg{position:absolute;inset:0;background-size:cover;filter:saturate(1.28) contrast(1.07) brightness(1.04)}
.top{position:absolute;inset:0;background:linear-gradient(180deg,rgba(9,14,44,.58) 0,rgba(9,14,44,.42) 26%,rgba(9,14,44,0) 44%),linear-gradient(0deg,rgba(9,14,44,.6) 0,rgba(9,14,44,0) 26%)}
#name{position:absolute;left:0;right:0;top:300px;text-align:center}
.l{display:block;width:max-content;margin:0 auto;font-family:Pop,Baloo;line-height:.98;color:#fff;white-space:nowrap;-webkit-text-stroke:26px #0d1438;paint-order:stroke fill;text-shadow:0 12px 0 #0d1438,0 26px 34px rgba(0,0,0,.45)}
.l.hi{font-family:Baloo;font-weight:800;line-height:1.12}.l.y{color:#ffd21f}
#slab{position:absolute;left:50%;padding:8px 44px 0;background:__SLAB__;color:__INK__;font-size:128px;line-height:1.2;white-space:nowrap;border:9px solid #0d1438;border-radius:26px;box-shadow:0 14px 0 #0d1438;transform:translateX(-50%) rotate(-3deg)}
#c1{position:absolute;left:-150px;top:940px;transform-origin:0 0;filter:drop-shadow(9px 0 0 #fff) drop-shadow(-9px 0 0 #fff) drop-shadow(0 9px 0 #fff) drop-shadow(0 -9px 0 #fff) drop-shadow(0 18px 26px rgba(0,0,0,.5))}
#c1 svg{width:700px;height:1400px;display:block;overflow:visible}
#tag{position:absolute;right:50px;bottom:300px;transform:rotate(4deg);text-align:center;color:#fff;background:__POP__;border:10px solid #fff;border-radius:38px;padding:16px 36px 10px;box-shadow:0 18px 34px rgba(0,0,0,.5)}
#tag .s{font-size:70px;line-height:1.15;white-space:nowrap}#tag .n{font-family:Pop,Baloo;font-size:150px;line-height:1.08;white-space:nowrap;color:#ffe14a}#tag .n.hi{font-family:Baloo;font-weight:800;line-height:1.3;font-size:138px}
</style><div class="bg" style="background-image:url('__IMG__');background-position:__AT__"></div><div class="top"></div>
<div id="name">__LINES__</div><div id="slab">__SUB__</div><div id="c1"></div><div id="tag">__TAG__</div>
<script>const TH=__TH__,ENV=[1];__CHAR__
pose(1,.35,__POSE__);K[1].mouth.setAttribute('transform','translate(0 2) scale(1.12 1.3)');K[1].mouth.style.display='';K[1].smile.style.display='none';
K[1].head.insertAdjacentHTML('beforeend','<path d="M-66-122Q-42-138-20-124M22-124Q44-138 68-122" fill="none" stroke="#231a2b" stroke-width="11" stroke-linecap="round"/>');
document.fonts.ready.then(async()=>{await Promise.all([document.fonts.load('10px Pop'),document.fonts.load('800 10px Baloo','अ')]);
 for(const e of document.querySelectorAll('.l')){let s=__MAX__;e.style.fontSize=s+'px';while(e.offsetWidth>960)e.style.fontSize=(s-=4)+'px'}
 const n=document.getElementById('name'),b=document.getElementById('slab');let q=128;while(b.offsetWidth>960)b.style.fontSize=(q-=4)+'px';
 b.style.top=(n.offsetTop+n.offsetHeight+34)+'px';
 const t=document.querySelector('#tag .n');q=parseInt(getComputedStyle(t).fontSize);while(document.getElementById('tag').offsetWidth>620)t.style.fontSize=(q-=4)+'px';window.bad=[];if(b.offsetTop+b.offsetHeight>985)bad.push('title too low');if(n.offsetTop<285)bad.push('title too high');for(const e of document.querySelectorAll('.l,#slab,#tag')){const r=e.getBoundingClientRect();if(r.left<8||r.right>1072)bad.push('outside: '+e.textContent)}window.ok=1});</script>'''


def html(d, turn=0):
    k = LOOKS[turn % len(LOOKS)]; th = json.load(open(HERE + '/themes.json', encoding='utf-8')); th = th[turn % len(th)]
    line = lambda s, i: f'<span class="l{" hi" if re.search("[ऀ-ॿ]", s) else ""}{" y" if i else ""}">{s}</span>'
    x = PAGE; ch = open(HERE + '/character.js', encoding='utf-8').read().replace('assets/rb.png', uri(HERE + '/assets/rb.png'))
    for a, b in dict(F=uri(os.path.dirname(HERE)), SLAB=k['slab'], INK=k['ink'], POP=k['pop'], IMG=uri(d['img']), AT=d.get('at', '50% 50%'), LINES=''.join(line(s, i) for i, s in enumerate(d['lines'])), SUB=d['sub'],
                     TAG=f'<div class="s">{d["tag"][0]}</div><div class="n{" hi" if re.search("[ऀ-ॿ]", d["tag"][1]) else ""}">{d["tag"][1]}</div>' + (f'<div class="s">{d["tag"][2]}</div>' if len(d['tag']) > 2 else ''), TH=json.dumps(th), CHAR=ch, POSE=json.dumps(POSES[d.get('pose', 'point')]), MAX='250' if len(d['lines']) == 1 else '190').items(): x = x.replace(f'__{a}__', b)
    return x


def draw(jobs):
    """jobs = [(data, turn, out.jpg)]"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome'); g = b.new_page(viewport={'width': 1080, 'height': 1920}); g.on('pageerror', lambda e: print('page error', e))
        for d, turn, out in jobs:
            page = out.rsplit('.', 1)[0] + '.html'; open(page, 'w', encoding='utf-8').write(html(d, turn)); g.goto(uri(page)); g.wait_for_function('window.ok'); g.wait_for_timeout(150); bad = g.evaluate('window.bad')
            if bad: raise RuntimeError(f'cover {out}: {bad}')
            g.screenshot(path=out, type='jpeg', quality=93)
        b.close()


# ------------------------------------------------------------------ covers of the reels that wait in the stock (Rahul's yes, 2026-12-27)
PICK = """You choose the background photo of the cover (thumbnail) of a vertical travel reel about "{what}". The numbered pictures and their titles:
{names}
The cover has a very big title across the top third, a cartoon boy at the bottom left and a price sign at the bottom right; the photo must still say "{what}" at one glance on a small phone screen.
Return JSON {{"best":[{{"n":3}}]}}: up to 4 numbers, best first. Best = the most famous, instantly recognised sight or scenery of the place (for a travel tip: the thing the tip is about), one clear big subject, very bright and colourful: a sunny daytime picture always goes before a night picture.
Never: food, animals as the only subject, blurred or dark pictures, crowds without a sight, statues or pictures of gods cut in half, drawings, pictures with writing or a watermark, a wrong place, or an empty sky. The photo is cut to a tall 9:16 shape, so a subject that is only recognisable in its full width is a bad choice."""
WHERE = """Find the main subject ({what}: {name}) in this photo. Return JSON {{"box":[ymin,xmin,ymax,xmax]}} with numbers from 0 to 1000 relative to this photo."""
LOOK = """This is the finished cover of a travel reel about "{what}". The cartoon boy, the title and the sign are wanted. Judge only the photo behind them: is it bright (not a dark night picture), sharp, attractive, clearly about "{what}", and does its main subject stand near the middle or the right, not cut at the edge and not mostly hidden behind the boy? Be strict. Return JSON {{"ok":true,"why":"max 8 words"}}"""


def words(g, caption, tip=None):
    """The texts of the cover: the same numbers as in the reel's caption."""
    name = g['guide']['country']
    if g.get('tips'):
        j = tip or {}; t = j.get('thumb')
        if t: return dict(t)
        c = j.get('cover') or [g['guide']['title']]; return dict(lines=[c[0]], sub=c[1] if len(c) > 1 else 'ये ज़रूर जान लो', tag=[f'ये {len(j.get("items") or [])} बातें', 'जान लो!'])
    if g.get('series'):
        k = g['series']['kind']; return dict(lines=[name.upper()], **dict(pack=dict(sub='Packing List', tag=['क्या ले जाएँ,', 'क्या नहीं?']), choose=dict(sub='कहाँ जाएँ?', tag=['सही जगह', 'चुन लो!']), apps=dict(sub='काम की Apps', tag=['जाने से पहले', 'डाल लो!']))[k])
    m = re.search(r'📍 (.+?)(?: का पूरा|:)', caption); title = re.sub(r'\s+(January|February|March|April|May|June|July|August|September|October|November|December) \d{4}$', '', m[1].strip() if m else name)
    L = [x.strip().upper() for x in title.split(' + ')]; L = L if len(L) == 1 else [L[0] + ' +', ' + '.join(L[1:])]
    return dict(lines=L, sub='जा रहे हो?', tag=[re.search(r'(\d+) दिन', caption)[1] + ' दिन का खर्चा', *((m[1], 'से शुरू') if (m := re.search(r'(₹[\d,]+) से शुरू', caption)) else ((re.search(r'₹\d[\d,]*\d', caption) or ['पूरा हिसाब'])[0], 'में पूरा!'))])


def photos(key, name, tip=None, spots=()):
    """The reel's own checked photos (from CREDITS.md) and a few more of the same place."""
    import urllib.parse, media; from net import get, env
    s = open(HERE + '/CREDITS.md', encoding='utf-8').read(); s = ('\n' + s).split(f'\n## {key}, '); rows = re.findall(r'^\| (https?://\S+) \| (.*?) \| (.*?) \|$', s[-1].split('\n## ')[0], re.M) if len(s) > 1 else []; R = []
    kept = {o['page']: n for n, o in media.load(HERE + '/hand/hand.json', {}).items()}
    for page, by, lic in rows:
        try:
            if page in kept: R += [dict(x, name=re.sub(r'[-_.]', ' ', x['name'])) for x in media.hand(kept[page])]; continue          # its copy lies in the project: no hourly limit (Maldives, 2027-01-02)
            if '/videos/' in page or any(f'-{n}/' in page for n in media.STOLEN): continue
            if m := re.search(r'pixabay\.com/photos/(?:([a-z0-9-]+)-)?(\d+)/', page):
                h = json.loads(get(f'https://pixabay.com/api/?key={env("PIXABAY_API_KEY")}&id={m[2]}', media.UA))['hits'][0]; R.append(dict(kind='photo', small=h['webformatURL'], url=h['largeImageURL'], page=page, by=by, lic=lic, name=(m[1] or '') + ' ' + h['tags']))
            elif m := re.search(r'unsplash\.com/photos/(\S+)', page):
                i = json.loads(get('https://api.unsplash.com/photos/' + m[1][-11:], dict(media.UA, Authorization='Client-ID ' + env('UNSPLASH_ACCESS_KEY')), tries=2)); R.append(dict(kind='photo', small=i['urls']['small'], url=i['urls']['raw'] + '&w=2400&q=88&fm=jpg', page=page, by=by, lic=lic, name=m[1][:-12].replace('-', ' '), dl=i['links']['download_location']))
        except Exception as e: print('   cover photo left out', page[-50:], type(e).__name__)
    have = {r['page'] for r in R}; Q = (tip.get('clips') or [])[:2] + [x['pic'] for x in tip.get('items', [])[:2]] if tip else [name + ' landmark', name, name + ' hills' if 'India' in str(g_country(name)) else name + ' beach', *spots]
    for q in Q:
        for f in (lambda q: media.pix(q, False), media.unsplash):
            try: R += [x for x in f(q) if x['page'] not in have and not have.add(x['page']) and (tip or any(w in media.norm(x['name']) for w in media.norm(name if q.startswith(name) else q).split() if len(w) > 3))]
            except Exception as e: print('   cover search', q, type(e).__name__)
    return R[:28]


def cover(g, caption, turn, W, tip=None):
    """One finished cover (jpg path, the photo's credit)."""
    import concurrent.futures as cf, media; from net import get, gemini, MODELS; from PIL import Image, ImageDraw
    key = g['guide'].get('id') or g['guide']['country']; d = words(g, caption, tip); what = d['lines'][0].title() if len(d['lines']) == 1 and not g.get('tips') else ' '.join(d['lines']); what += ' (' + tip.get('en', g['guide'].get('title', '')) + ')' if tip else ''
    def small(x):
        try: i = Image.open(io.BytesIO(get(x['small'], media.UA, tries=2, timeout=15, binary=True))).convert('RGB'); i.thumbnail((380, 300)); return i
        except Exception: return None
    m = re.search(r'Guide: (.+?) ✈', caption); P = photos(key, g['guide']['country'], tip, [f'{x.strip()} {g["guide"]["country"]}' for x in m[1].split(' + ')][:3] if m else ())
    with cf.ThreadPoolExecutor(5) as ex: T = [(x, i) for x, i in zip(P, ex.map(small, P)) if i]
    if not T: raise RuntimeError('no photo for the cover of ' + key)
    S = Image.new('RGB', (4 * 390, -(-len(T) // 4) * 340), 'white'); q = ImageDraw.Draw(S)
    for n, (x, i) in enumerate(T): S.paste(i, (n % 4 * 390, n // 4 * 340)); q.text((n % 4 * 390 + 4, n // 4 * 340 + 302), f'#{n}', fill='red', font_size=32)
    b = io.BytesIO(); S.save(b, 'JPEG', quality=84); fine = lambda j: '' if j.get('best') and all(isinstance(p.get('n'), int) and 0 <= p['n'] < len(T) for p in j['best']) else 'best: numbers from the sheet'
    B = gemini(PICK.format(what=what, names='\n'.join(f'#{n} {x["name"][:110]}' for n, (x, _) in enumerate(T))), [b.getvalue()], temp=.1, check=fine)['best']; first = None
    for n, p in enumerate(B[:3]):
        x = T[p['n']][0]; out = f'{W}/{re.sub("[^a-z0-9]+", "-", key.lower()).strip("-")}-cover{n}.jpg'
        cx = cy = .5
        try:
            i = Image.open(io.BytesIO(get(x['small'], media.UA, tries=2, timeout=15, binary=True))).convert('RGB'); o = io.BytesIO(); i.save(o, 'JPEG', quality=90)
            q = gemini(WHERE.format(what=what, name=x['name'][:90]), [o.getvalue()], temp=0, check=lambda j: '' if isinstance(j.get('box'), list) and len(j['box']) == 4 and all(isinstance(v, (int, float)) and 0 <= v <= 1000 for v in j['box']) else 'box of 4 numbers')['box']
            cw = min(1, i.height * 9 / 16 / i.width); cx, cy = (q[1] + q[3]) / 2000 - .1 * cw, (q[0] + q[2]) / 2000          # a little right of the middle: the boy stands on the left
        except Exception as e: print('   cover: middle of the photo', type(e).__name__)
        try: media.prepare(x, cx, cy, f'c{n}', W)
        except Exception as e: print('   cover photo failed', x['page'], str(e)[:80]); continue
        draw([(dict(d, img=f'{W}/assets/c{n}.jpg', pose=['both', 'point', 'wow'][turn % 3]), turn, out)]); first = first or (out, x)
        try: j = gemini(LOOK.format(what=what), [open(out, 'rb').read()], temp=0, models=MODELS[::-1], check=lambda j: '' if isinstance(j.get('ok'), bool) else 'ok true or false')
        except Exception: j = dict(ok=True)
        print('   cover', key, d['lines'], x['page'][-60:], j)
        if j['ok']: first = (out, x); break
    if not first: raise RuntimeError('no cover for ' + key)
    if first[1].get('dl'): get(first[1]['dl'], dict(media.UA, Authorization='Client-ID ' + env_key()), tries=1)
    return first


def g_country(name):
    from net import load
    return next((t.get('country', 'India') for t in load(HERE + '/topics.json') + load(HERE + '/trend_topics.json', []) if t['name'] == name), '')


def env_key():
    from net import env
    return env('UNSPLASH_ACCESS_KEY')
