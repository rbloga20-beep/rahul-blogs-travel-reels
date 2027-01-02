"""The whole factory: picks the next place, collects and checks facts, voice, pictures, video and PDF, checks the result and puts it into the stock.
usage: run.py [slug] [--keep]     --keep = make everything but publish nothing
Nothing reaches the stock unless every check passes. A place that fails is skipped and tried again on another day."""
import hashlib, datetime, io, os, re, shutil, subprocess, sys, traceback
from PIL import Image
from net import *
import budget, build, facts, media, pdf, plan, voice_make
from hindi import inr

REPO = os.environ.get('GITHUB_REPOSITORY') or 'rbloga20-beep/rahul-blogs-travel-reels'
SELF = 'https://rahul-blogs-dm.rbloga20.workers.dev'; HF = 'hyperframes@0.10.56'; TARGET = int(os.environ.get('STOCK_TARGET') or 15)
STATE = HERE + '/state.json'; STOCK = ROOT + '/stock.json'
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5.5))); today = now.strftime('%Y-%m-%d')
waiting = lambda s: [g for g in s if g.get('approved') and not g.get('tried')]


def sh(*a, cwd=None, env=None, timeout=3600):
    r = subprocess.run(a, cwd=cwd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, shell=os.name == 'nt' and a[0] == 'npx')
    if r.returncode: raise RuntimeError(f'{a[0]} {a[1]}: ' + (r.stderr or r.stdout)[-700:])
    return r.stdout + r.stderr


def voice(W, P):
    """One take for the whole script; at most two takes, the clearer one must pass."""
    e = dict(os.environ, WORK=W); best = None
    for n in (1, 2):
        voice_make.tts(P['script'], W + '/voice/full1.wav'); tempo = 1.05
        while True:
            print('  ' + sh(sys.executable, '-X', 'utf8', HERE + '/voice.py', str(tempo), env=e).strip().splitlines()[-1]); end = load(W + '/voice/cues.json')['_end']
            if end <= 172: break
            tempo = round(tempo * end / 170, 3)
            if tempo > 1.27: raise RuntimeError(f'voice too long: {end} s')
        q = voice_make.heard(W); low, mean = min(q.values()), sum(q.values()) / len(q); print('  heard', q)
        if low >= .6 and mean >= .72: return
    raise RuntimeError(f'voice not clear enough: {q}')


LOOK = """These are frames from a finished Hindi travel reel about {name}, {country}, in order (numbers in red). The style is a cartoon guide boy in front of real photos, clips and drawn scenes.
Report only real defects that a viewer would notice: text cut off at the edge, text covering other text, unreadable text, a broken or empty scene, a picture that is ugly, offensive or clearly not from {name}/{region} or not the thing named in the title (a title naming a temple, fort, museum or waterfall over a sharp photo that does not show it is serious).
NOT defects: city names standing on or beside the dashed flight lines of a map while they can be read, a plain coloured scene with a title and a drawn map pin, ticket, bed or bus instead of a photo (made so on purpose when no free photo exists; it is not empty and not a missing photo), blurred backgrounds behind a map pin, scenery of the place behind a tip, a price or a closing line (only a title that NAMES a sight must match its picture), a snowy or green picture of the same place, the guide boy standing in front of a picture, animation poses, empty space, the same title or counter ("3 / 6") on two or more frames in a row, mixed Hindi and English, prices you cannot verify.
Return JSON {{"problems":[{{"frame":3,"what":"short English","serious":true}}]}} - empty list when fine. serious = the reel must not be published like this."""


def look(W, F, shots):
    b = []
    for a in range(0, len(shots), 8):
        G = Image.new('RGB', (4 * 400, 2 * 711))
        for i, s in enumerate(shots[a:a + 8]):
            from PIL import ImageDraw
            G.paste(Image.open(s).convert('RGB').resize((400, 711)), (i % 4 * 400, i // 4 * 711)); ImageDraw.Draw(G).text((i % 4 * 400 + 8, i // 4 * 711 + 4), str(a + i), fill='red', font_size=40)
        o = io.BytesIO(); G.save(o, 'JPEG', quality=86); b.append(o.getvalue())
    j = gemini(LOOK.format(name=F['topic']['name'], region=F['topic']['region'], country=F['topic'].get('country', 'India')), b, temp=0, check=lambda j: '' if isinstance(j.get('problems'), list) else 'problems list'); print('  look', j['problems'])
    return [p for p in j['problems'] if p.get('serious') and not re.search(r'overlap', str(p.get('what')), re.I)]          # overlaps are measured to the pixel before the render; the AI only imagines them (tips reel, 2026-12-27)


def probe(f, lo=60):
    x = json.loads(sh('ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height', '-of', 'json', f)); v = next(s for s in x['streams'] if s['codec_type'] == 'video'); sec = float(x['format']['duration'])
    r = sh('ffmpeg', '-hide_banner', '-i', f, '-vf', 'blackdetect=d=0.4:pix_th=0.06', '-af', 'silencedetect=n=-50dB:d=1.6,ebur128', '-f', 'null', '-'); bad = re.findall(r'black_start:[\d.]+', r) + [s for s in re.findall(r'silence_start: ([\d.]+)', r) if float(s) < sec - 2]
    l = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r)[-1])
    if (v['width'], v['height']) != (1080, 1920) or not any(s['codec_type'] == 'audio' for s in x['streams']): bad.append('format')
    if not lo < sec < 178: bad.append(f'length {sec}')
    if not -16 < l < -12: bad.append(f'loudness {l}')
    if bad: raise RuntimeError(f'finished video: {bad}')
    return sec


def theme(n):
    """Rahul's rule 2026-12-21: the Thailand reel's look (bold colours, white outlined titles) is the main one, two reels of three;
    the third reel takes one of the older looks, so the feed stays mixed."""
    T = load(HERE + '/themes.json')
    if n % 5 != 3: return next(t for t in T if t.get('main'))         # Rahul 2026-12-24: most reels exactly like the Thailand one (same rhythm as plan.concept)
    n //= 5; T = [t for t in T if not t.get('main')]; thai = [t for t in T if t.get('look') == 'thai']; other = [t for t in T if t.get('look') != 'thai']
    return other[(n // 3 * 3) % len(other)] if n % 3 == 2 else thai[(n - n // 3) % len(thai)]


def make(t, turn):
    W = f'{HERE}/work/{t["slug"]}'; shutil.rmtree(W, ignore_errors=True)
    for d in ('assets', 'voice', 'src', 'out'): os.makedirs(f'{W}/{d}')
    F = facts.collect(t); save(W + '/facts.json', F); m = media.find(F, W); facts.tally(F); budget.again(F); save(W + '/facts.json', F); save(W + '/media.json', m)          # a sight may have changed, so the sums run again
    P = plan.make(F, turn, m); F['concept'] = P['concept']; save(W + '/facts.json', F); P['media'] = m; save(W + '/plan.json', P); save(W + '/script.json', P['script']); print('  plan', P['concept'], len(P['scenes']), 'scenes'); [print('   ', *x) for x in P['script']]
    th = theme(turn); pdf.make(F, m, th, W, W + '/out/itinerary.pdf'); budget.texts(F, caption(F), W + '/out/itinerary.pdf')          # cheap steps first, the voice quota is small
    return finish(W, F, P, th, turn, m)


def finish(W, F, P, th, turn, m, lo=60, again=False):
    """voice -> page -> layout checks -> render -> watermark -> video checks -> frames looked at"""
    if not again: voice(W, P)
    songs = sorted(f for f in os.listdir(ROOT + '/music') if f.endswith('.mp3')); song = songs[turn * 5 % len(songs)]
    D = build.build(W, F, P, th, f'{ROOT}/music/{song}'); C = load(W + '/voice/cues.json'); ts = [C[s['at'][0]][P['at'][f"{s['at'][0]}.{s['at'][1]}"]][0] for s in P['scenes']] + [D]
    shots = [max(0, x - .45) for x in ts[1:]]; o = build.boxes(W); print('  overlaps', o)
    if [x for x in o if x[0] != 'character' or x[-1] - x[-2] > 2.5]: raise RuntimeError(f'texts overlap: {o}')
    l = sh('npx', '--yes', HF, 'lint', cwd=W); n = re.search(r'(\d+) error', l)
    if not n or int(n[1]): raise RuntimeError('lint: ' + l[-600:])
    print('  rendering', datetime.datetime.now().strftime('%H:%M')); sh('npx', '--yes', HF, 'render', '--quality', os.environ.get('QUALITY') or 'high', '--fps', '30', '--output', 'out/raw.mp4', cwd=W, timeout=7200); print('  rendered ', datetime.datetime.now().strftime('%H:%M'))
    f = W + '/out/final.mp4'; print('  ' + sh(sys.executable, '-X', 'utf8', HERE + '/watermark.py', W + '/out/raw.mp4', f, ROOT + '/brand', env=dict(os.environ, WORK=W)).strip()); sec = probe(f, lo); L = []
    for i, s in enumerate(shots): L.append(f'{W}/src/f{i}.jpg'); sh('ffmpeg', '-v', 'error', '-y', '-ss', f'{min(s, sec - .3):.2f}', '-i', f, '-frames:v', '1', '-q:v', '3', L[-1])
    bad = look(W, F, L)
    if bad: two = {str(p.get('frame')) for p in look(W, F, L)}; bad = [p for p in bad if str(p.get('frame')) in two]          # a real defect is seen twice; false alarms (Dubai map, 2026-12-24) are not
    # one wrong picture must not throw a whole reel away (Dubai, 5 times, 2026-12-22..24): another real picture of that sight, a drawn scene only when there is none; same voice, one more render
    S = P['scenes']; at = lambda p: S[int(p['frame'])] if str(p.get('frame', '')).isdigit() and int(p['frame']) < len(S) else None
    # a drawn scene is ours on purpose: 'missing photo' about it threw away Puri, Varanasi, Udaipur, Jaisalmer, Gokarna (2026-12-26/27)
    ours = lambda p: (at(p) or dict(bg={}))['bg'].get('k') == 'toon' and re.search(r'photo|picture|image|pin\b|icon|empty|blank|placeholder|missing', str(p.get('what')), re.I) and not re.search(r'cut off|overlap|unreadable|covers|broken text', str(p.get('what')), re.I)
    for p in bad:
        if ours(p): print('  drawn on purpose:', p['what'])
    bad = [p for p in bad if not ours(p)]; fix = list({id(s): s for s in map(at, bad) if s}.values())
    if bad and not again and all(map(at, bad)) and len(fix) <= 3 and all(s['bg']['k'] in ('photo', 'clip') for s in fix):
        spots = [(d, s) for d in F.get('days', []) for s in d['spots']]; new = 0
        for i, s in enumerate(fix):
            d, o = next(((d, o) for d, o in spots if s.get('day') and (o.get('pic') or {}).get('id') == s['bg']['id']), (None, None)); was = s['bg']['id']
            if o:
                x = media.other(F, W, m['credits'], o, d.get('city') or F['topic']['name']); m['credits'][:] = [c for c in m['credits'] if c[0] != was]; new += 1
                if x: o['pic'] = x
                else: o.pop('pic')
            else: x = next((c for c in m['clips'] if c['id'] != was and c['id'] not in {q['bg'].get('id') for q in S}), None) or next((c for c in m['clips'] if c['id'] != was), None)
            s['bg'] = dict(k=x['kind'], id=x['id']) if x else dict(k='toon', n=i + 1, art='pin'); print('  other scene for', s['titles'][0]['a'], '->', x['id'] if x else 'drawn')
        save(W + '/plan.json', P); save(W + '/media.json', m)
        if new and F.get('money'): save(W + '/facts.json', F); pdf.make(F, m, th, W, W + '/out/itinerary.pdf')          # the wrong picture leaves the PDF too
        return finish(W, F, P, th, turn, m, lo, True)
    if bad: raise RuntimeError(f'frames: {bad}')
    return dict(W=W, F=F, video=f, pdf=W + '/out/itinerary.pdf', seconds=round(sec, 2), cover=int(shots[0] * 1000), song=song, media=m, concept=P['concept'])


def make_series(p, kind, turn):
    """One short reel of the series of a place (see series.py)."""
    import series
    W = f'{HERE}/work/{p["slug"]}-{kind}'; shutil.rmtree(W, ignore_errors=True)
    for d in ('assets', 'voice', 'src', 'out'): os.makedirs(f'{W}/{d}')
    j = load(f'{os.environ.get("SAVED")}/{p["slug"]}-{kind}/research.json') if os.environ.get('SAVED') else None          # a preview made again from research that was already checked
    j = j or series.research(p, kind); save(W + '/research.json', j)
    t = dict(name=p['name'], region=p['region'], voy=p['voy'], country=p.get('country', 'India'), slug=p['slug'])
    pts = j['a']['points'] + j['b']['points'] if kind == 'choose' else []
    F = dict(topic=t, clips=(j.get('clips') or [])[:3] + [f'{p["name"]} travel', f'{p["name"]} landscape'], days=[dict(spots=pts)], foods=[])
    m = media.find(F, W, need=3); save(W + '/media.json', m); save(W + '/research.json', j)
    P = series.plan(p, kind, j, turn, m); P['media'] = m; save(W + '/plan.json', P); save(W + '/script.json', P['script']); [print('   ', *x) for x in P['script']]
    th = theme(turn * 3 + series.KINDS.index(kind) + 1)
    r = finish(W, F, P, th, turn + series.KINDS.index(kind), m, lo=30); r.update(p=p, kind=kind, research=j); return r


def series_name(p, kind): return f'{p["name"]} ' + dict(choose='Where to go', pack='Packing', apps='Apps')[kind]


def place_pdf(p, git):
    """The place's itinerary PDF with the series pages at the end. The first PDF is kept as <name>-base.pdf, so the pages are never added twice."""
    import series, pdf as pdfm, pymupdf
    D = load(f'{HERE}/series/{p["slug"]}.json', {}); G = load(ROOT + '/guides.json', []) + [g['guide'] for g in load(STOCK, [])]
    main = next((g for g in G if g['country'] == p['name'] and not g.get('id') and g.get('file')), None)
    if not main: raise RuntimeError('no itinerary of ' + p['name'])
    name = re.sub(r'[^a-z0-9]+', '-', p['name'].lower()).strip('-') + '.pdf'; base = name[:-4] + '-base.pdf'; W = f'{HERE}/work/{p["slug"]}-pdf'; os.makedirs(W, exist_ok=True)
    u = f'https://github.com/{REPO}/releases/download/itinerary/{base}'; b = get(u, tries=2, timeout=300, binary=True)
    if not b or b[:4] != b'%PDF':
        b = get(main['file'], tries=3, timeout=300, binary=True)
        if not b or b[:4] != b'%PDF': raise RuntimeError('itinerary PDF of ' + p['name'] + ' does not open')
        open(f'{W}/{base}', 'wb').write(b)
        if git: release('itinerary', f'{W}/{base}', base)
    open(f'{W}/base.pdf', 'wb').write(b)
    pages = series.pdf_pages(p, D); th = load(HERE + '/themes.json')[0]; T = W + '/x'; shutil.rmtree(T, ignore_errors=True); os.makedirs(T + '/fonts'); shutil.copy(HERE + '/assets/fonts/Baloo2-Variable.ttf', T + '/fonts/')
    x = f'<!doctype html><html lang="hi"><head><meta charset="utf-8"><style>{pdfm.CSS.replace("AA", th["a"]).replace("BB", th["b"])}</style></head><body>' + ''.join(f'<section class="p">{q}<div class="f"><span>Rahul Blogs · @rahulblogsyt</span><span>{p["name"]}</span></div></section>' for q in pages) + '</body></html>'
    open(T + '/i.html', 'w', encoding='utf-8').write(x)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel='chrome'); g = br.new_page(); g.goto('file:///' + (T + '/i.html').replace('\\', '/').lstrip('/')); g.evaluate('document.fonts.ready.then(()=>1)')
        bad = g.evaluate("[...document.querySelectorAll('.p')].map((s,i)=>{const f=s.querySelector('.f').getBoundingClientRect().top;return [i+1,Math.round(Math.max(...[...s.children].filter(e=>!e.matches('.f')).map(e=>e.getBoundingClientRect().bottom))-f)]}).filter(a=>a[1]>0)")
        if bad: raise RuntimeError(f'series PDF page too full: {bad}')
        g.pdf(path=T + '/x.pdf', prefer_css_page_size=True, print_background=True); br.close()
    d = pymupdf.open(f'{W}/base.pdf'); d.insert_pdf(pymupdf.open(T + '/x.pdf')); out = f'{W}/{name}'; d.save(out, garbage=3, deflate=True, use_objstms=1); d.close()
    if os.path.getsize(out) > 3_000_000: raise RuntimeError('PDF too big')
    print(f'  PDF of {p["name"]}: base + {len(pages)} pages, {os.path.getsize(out) // 1024} KB')
    return out, name


def publish_series(r, git):
    import series
    p, kind, j = r['p'], r['kind'], r['research']; key = series_name(p, kind); slug = re.sub(r'[^a-z0-9]+', '-', key.lower()).strip('-')
    v = release('stock', r['video'], slug + '.mp4')
    def keepdata():
        D = load(f'{HERE}/series/{p["slug"]}.json', {}); D[kind] = j; save(f'{HERE}/series/{p["slug"]}.json', D)
    keepdata(); f, name = place_pdf(p, git); fu = release('itinerary', f, name) if git else f; link = f'{SELF}/itinerary/{name}'
    G = load(ROOT + '/guides.json', []) + [g['guide'] for g in load(STOCK, [])]; main = next((g for g in G if g['country'] == p['name'] and not g.get('id')), {})
    entry = dict(approved=True, auto=True, series=dict(place=p['slug'], kind=kind), not_before=(now + datetime.timedelta(days=1)).strftime('%Y-%m-%d'), video=v, bytes=os.path.getsize(r['video']),
                 seconds=r['seconds'], cover_ms=r['cover'], guide=dict(country=p['name'], id=key, title=f'{p["name"]} ' + dict(choose='Kahan Jayein', pack='Packing List', apps='Travel Apps')[kind],
                 words=main.get('words') or sorted({p['name'].lower(), p['hi']}), link=link, file=fu))

    def change():
        keepdata(); s = load(STOCK, []); s = [g for g in s if g['guide'].get('id') != key or g.get('tried')] + [entry]
        for g in s:
            if g['guide']['country'] == p['name']: g['guide']['file'], g['guide']['link'] = fu, link
        save(STOCK, s); gl = load(ROOT + '/guides.json', [])
        for g in gl:
            if g['country'] == p['name']: g['file'], g['link'] = fu, link
        save(ROOT + '/guides.json', gl)
        open(f'{ROOT}/guides/{key.lower()}.txt', 'w', encoding='utf-8', newline='\n').write(series.caption(p, kind, j) + '\n')
        st = load(STATE, dict(turn=0, used=[], failed={})); st['turn'] += 1; st.setdefault('series', {}).setdefault(p['slug'], {})[kind] = dict(date=today, done=True); save(STATE, st)
        c = HERE + '/CREDITS.md'; old = open(c, encoding='utf-8').read() if os.path.exists(c) else '# Credits of the automatic guides\n'
        if 'Noto Emoji' not in old: old += '\nIcons in the series reels: Noto Emoji by Google (Apache License 2.0), github.com/googlefonts/noto-emoji\n'
        open(c, 'w', encoding='utf-8', newline='\n').write(old + f'\n## {key}, {today}\n\nMusic: {r["song"]} (Mixkit Stock Music Free License)\n\n| Page | By | Licence |\n|---|---|---|\n' + ''.join(f'| {u} | {str(b).replace("|", " ")} | {l} |\n' for _, u, b, l in r['media']['credits']))
    put(git, change, f'stock: {key}'); print(f'IN STOCK: {key}, {r["seconds"]} s')


AUTO_KINDS = (os.environ.get("SERIES_KINDS") or "pack").split(",")          # Rahul approved the packing reels on 2026-12-27; choose and apps wait until he has seen them


def series_todo(st):
    """(place, kind) still to make: places whose main guide went out come first (newest first), then the ones waiting in the stock."""
    import series
    s = load(STOCK, []); gl = load(ROOT + '/guides.json', []); T = load(HERE + '/topics.json'); names = {a['name']: a['slug'] for a in series.ABROAD} | {t['name']: t['slug'] for t in T}
    order = [g['country'] for g in gl[::-1] if not g.get('id')] + [g['guide']['country'] for g in s if not g.get('series') and g.get('approved') and not g.get('tried')]
    out, seen = [], set()
    for c in order:
        sl = names.get(re.sub(r' [A-Z][a-z]+ \d{4}$', '', c))
        if not sl or sl in seen: continue
        seen.add(sl); have = st.get('series', {}).get(sl, {})
        for k in AUTO_KINDS:
            h = have.get(k) or {}
            if h.get('done') or h.get('n', 0) >= 3: continue
            if h.get('date') and (now.date() - datetime.date.fromisoformat(h['date'])).days < {1: 1, 2: 4}.get(h.get('n', 0), 20): continue
            out.append((sl, k))
    return out


def series_run(git, keep, only=None):
    """Keeps one series reel ready in the stock (the guides stay the main reels). True when something was made."""
    import series
    if not only and any(g.get('series') for g in waiting(load(STOCK, []))): return False
    st = load(STATE, dict(turn=0, used=[], failed={})); todo = [only] if only else series_todo(st)[:1]; made = False
    for sl, kind in todo:
        p = series.place(sl); print(f'=== {series_name(p, kind)}', flush=True)
        try:
            r = make_series(p, kind, st['turn'] + len(todo))
            if keep: print('KEPT', r['video'], r['seconds']); made = True; continue
            publish_series(r, git); made = True
        except Exception as e:
            why = f'{type(e).__name__}: {e}'[:400]; print('FAILED', sl, kind, why); traceback.print_exc()
            if keep: sys.exit(1)
            def change():
                s = load(STATE, dict(turn=0, used=[], failed={})); h = s.setdefault('series', {}).setdefault(sl, {}).get(kind) or {}
                s['series'][sl][kind] = dict(n=h.get('n', 0) + 1, date=today, why=why); save(STATE, s)
            put(git, change, f'maker: {sl} {kind} not made')
            if why.startswith('RuntimeError: voice: 429'): print('voice quota is used up for today'); break
    return made



# ------------------------------------------------------------------ tips reels (tips.py), one a week on a weekday
def make_tips(t, turn):
    import tips
    W = f'{HERE}/work/tips-{t["slug"]}'; shutil.rmtree(W, ignore_errors=True)
    for d in ('assets', 'voice', 'src', 'out'): os.makedirs(f'{W}/{d}')
    j = tips.research(t); save(W + '/research.json', j); m = tips.clips(j, W); save(W + '/media.json', m)
    F = dict(topic=dict(name='travel rules for Indians: ' + t['en'], region='airports and travel', voy='India', country='India', slug=t['slug']), clips=[], days=[dict(spots=[])], foods=[])
    P = tips.plan(t, j, turn, m); P['media'] = m; save(W + '/plan.json', P); save(W + '/script.json', P['script']); [print('   ', *x) for x in P['script']]
    tips.pdf(t, j, W + '/out/itinerary.pdf')
    r = finish(W, F, P, theme(turn), turn, m, lo=25); r.update(t=t, research=j); return r


def publish_tips(r, git):
    import tips
    t, j = r['t'], r['research']; key = 'Tips ' + t['slug']; slug = 'tips-' + t['slug']
    v = release('stock', r['video'], slug + '.mp4'); fu = release('itinerary', r['pdf'], slug + '.pdf') if git else r['pdf']
    entry = dict(approved=True, auto=True, tips=dict(slug=t['slug']), not_before=(now + datetime.timedelta(days=1)).strftime('%Y-%m-%d'), video=v, bytes=os.path.getsize(r['video']),
                 seconds=r['seconds'], cover_ms=r['cover'], guide=dict(country='Travel Tips', id=key, title=j['screen'], what=f'"{j["screen"]}" की पूरी Checklist', words=[], link=f'{SELF}/itinerary/{slug}.pdf', file=fu))

    def change():
        s = load(STOCK, []); s = [g for g in s if g['guide'].get('id') != key or g.get('tried')] + [entry]; save(STOCK, s)
        open(f'{ROOT}/guides/{key.lower()}.txt', 'w', encoding='utf-8', newline='\n').write(tips.caption(t, j) + '\n')
        st = load(STATE, dict(turn=0, used=[], failed={})); st['turn'] += 1; st.setdefault('tips', {})[t['slug']] = dict(date=today, done=True); save(STATE, st)
        c = HERE + '/CREDITS.md'; old = open(c, encoding='utf-8').read()
        if 'Noto Emoji' not in old: old += '\nIcons in the series and tips reels: Noto Emoji by Google (Apache License 2.0), github.com/googlefonts/noto-emoji\n'
        open(c, 'w', encoding='utf-8', newline='\n').write(old + f'\n## {key}, {today}\n\nMusic: {r["song"]} (Mixkit Stock Music Free License)\nFacts: ' + ', '.join(j['sources'].values()) + '\n\n| Page | By | Licence |\n|---|---|---|\n' + ''.join(f'| {u} | {str(b).replace("|", " ")} | {l} |\n' for _, u, b, l in r['media']['credits']))
    put(git, change, f'stock: {key}'); print(f'IN STOCK: {key}, {r["seconds"]} s')


def tips_run(git, keep, only=None):
    """Keeps two tips reels ready in the stock (one goes out a week). True when one was made."""
    import tips
    st = load(STATE, dict(turn=0, used=[], failed={})); S = load(STOCK, []); T = st.get('tips', {})
    if not only and sum(1 for g in S if g.get('tips') and g.get('approved') and not g.get('tried')) >= 2: return False
    ok = lambda h: not h.get('done') and h.get('n', 0) < 3 and (not h.get('date') or (now.date() - datetime.date.fromisoformat(h['date'])).days >= {1: 1, 2: 4}.get(h.get('n', 0), 20))
    L = [tips.topic(only)] if only else [t for t in tips.TOPICS if ok(T.get(t['slug']) or {})]
    for t in L[:1]:
        print(f'=== tips {t["slug"]}', flush=True)
        try:
            r = make_tips(t, st['turn'])
            if keep: print('KEPT', r['video'], r['seconds']); return True
            publish_tips(r, git); return True
        except Exception as e:
            why = f'{type(e).__name__}: {e}'[:400]; print('FAILED tips', t['slug'], why); traceback.print_exc()
            if keep: sys.exit(1)
            def change():
                s = load(STATE, dict(turn=0, used=[], failed={})); h = s.setdefault('tips', {}).get(t['slug']) or {}
                s['tips'][t['slug']] = dict(n=h.get('n', 0) + 1, date=today, why=why); save(STATE, s)
            put(git, change, f'maker: tips {t["slug"]} not made')
    return False


def put(git, change, msg):
    """Saves small files into the repository; the newest version is fetched first, so nobody's change is lost."""
    for a in range(6):
        if git: sh('git', 'fetch', '-q', 'origin', 'main', cwd=ROOT); sh('git', 'reset', '-q', '--hard', 'origin/main', cwd=ROOT)
        change()
        if not git: return
        sh('git', 'add', 'stock.json', 'guides.json', 'guides', 'maker/state.json', 'maker/CREDITS.md', *(['maker/series'] if os.path.isdir(HERE + '/series') else []), *(f for f in ('maker/costs.json', 'maker/trend.json', 'maker/trend_topics.json') if os.path.exists(f'{ROOT}/{f}')), cwd=ROOT)
        if not sh('git', 'status', '--porcelain', '-uno', cwd=ROOT).strip(): return
        sh('git', 'commit', '-q', '-m', msg, cwd=ROOT)
        try: sh('git', 'push', '-q', 'origin', 'HEAD:main', cwd=ROOT); return
        except RuntimeError as e: print('  push again', str(e)[-120:]); time.sleep(8 * (a + 1))
    raise RuntimeError('could not save to the repository')


def release(tag, file, name):
    d = os.path.dirname(file) + '/' + name
    if d != file: shutil.copy(file, d)
    try: sh('gh', 'release', 'view', tag, '-R', REPO)
    except RuntimeError: sh('gh', 'release', 'create', tag, '-R', REPO, '--title', tag, '--notes', 'Files for the daily guide reels', '--latest=false')
    sh('gh', 'release', 'upload', tag, d, '-R', REPO, '--clobber'); u = f'https://github.com/{REPO}/releases/download/{tag}/{name}'
    for a in range(6):
        b = get(u + f'?t={int(time.time())}', tries=2, timeout=300, binary=True)
        if b == open(file, 'rb').read(): return u
        time.sleep(10)
    raise RuntimeError('uploaded file is not the same: ' + u)


def caption(F):
    """Price first, then the line of the AI, Save, the DM line and five hashtags."""
    t, M, L = F['topic'], F['money'], F.get('rail'); tag = re.sub(r'[^A-Za-z]', '', t['name']); reg = ''.join(w.capitalize() for w in t['region'].split()[:2])
    how = f'{L["base"]["city"]} से train, hotel, खाना और घूमना मिलाकर।' + (' Flight कहाँ से सस्ती मिलेगी, वो भी बताया है।' if M['flight'] else '') if L else f'{M["home"]} से flight, hotel, खाना और घूमना मिलाकर।'
    tags = list(dict.fromkeys([tag, tag + 'Trip', *([x['name'].replace(' ', '') for x in t['stops']] if t.get('stops') else [reg]), 'BudgetTravel', 'TravelGuide', 'RahulBlogs']))
    if F.get('concept') == 'guide':                                   # the caption of the two reels that did best
        sp = list(dict.fromkeys(x['name'] for x in t['stops'])) if t.get('stops') and not t.get('title') else [s['screen'] for d in F['days'] for s in d['spots']][:3]; ab = t.get('country', 'India') != 'India'
        return f'📍 {t.get("title", t["name"])} का पूरा {t["nights"] + 1} दिन का Guide: {" + ".join(sp)} {"✈️" if M["flight"] else "🚆"}\n{"Visa, flight" if ab else "Train का किराया" if not M["flight"] else "Train, flight" if L else "Flight"}, hotel, घूमने की जगहें और पूरा खर्चा ({inr(M["round"])} से शुरू), सब एक ही वीडियो में।\n\n🔖 Save कर लो, trip पर काम आएगा।\n📩 पूरी Itinerary PDF चाहिए? Follow करके कुछ भी Comment कर दो, मैं तुमको DM कर दूँगा!\n\n' + ' '.join('#' + x for x in tags if x)
    return f'📍 {t["name"]}: {t["nights"] + 1} दिन का पूरा trip, लगभग {inr(M["round"])} से शुरू 😍\n{how}\n{F["caption"].strip()}\n\n🔖 Save कर लो, booking के time काम आएगा।\n📩 पूरी Itinerary PDF चाहिए? Follow करके कुछ भी Comment कर दो, मैं तुमको DM कर दूँगा!\n\n' + ' '.join('#' + x for x in tags if x)


def publish(r, git, again):
    F = r['F']; t = F['topic']; name = t['name'] + (now.strftime(' %B %Y') if again else ''); slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    v, p = release('stock', r['video'], slug + '.mp4'), release('itinerary', r['pdf'], slug + '.pdf')
    budget.texts(F, caption(F), r['pdf'])
    entry = dict(approved=True, auto=True, budget=F['money']['stamp'], style=F.get('concept', ''), not_before=(now + datetime.timedelta(days=1)).strftime('%Y-%m-%d'), video=v, bytes=os.path.getsize(r['video']), seconds=r['seconds'], cover_ms=r['cover'],
                 fare=dict(iata=t['iata'], cities=F['money']['cities_en'], range=F['money']['flight'], date=today, slug=t['slug']) if F['money']['flight'] else None, guide=dict(country=name, words=sorted({w.lower() for w in [t['name'], t['hi'], *F['words']]}), link=f'{SELF}/itinerary/{slug}.pdf', file=p))

    def change():
        s = load(STOCK, []); old = [g['not_before'] for g in s if g['guide']['country'] == name and not g.get('tried') and not g.get('series') and g.get('not_before')]; entry['not_before'] = max(min(old + [entry['not_before']]), F['topic'].get('not_before', ''))          # a remade reel keeps its place, so no evening stays empty
        s = [g for g in s if g['guide']['country'] != name or g.get('tried') or g.get('series')] + [entry]; save(STOCK, s); open(f'{ROOT}/guides/{name.lower()}.txt', 'w', encoding='utf-8', newline='\n').write(caption(F) + '\n')
        st = load(STATE, dict(turn=0, used=[], failed={})); st['turn'] += 1; st['used'] = [u for u in st['used'] if u['name'] != name] + [dict(slug=t['slug'], date=today, name=name)]; st['failed'].pop(t['slug'], None); st['first'] = [x for x in st.get('first', []) if x != t['slug']]; save(STATE, st); c = HERE + '/CREDITS.md'
        old = open(c, encoding='utf-8').read() if os.path.exists(c) else '# Credits of the automatic guides\n\nEverything is free for commercial use. Fonts: Baloo 2 (SIL OFL 1.1). Map: Natural Earth (public domain).\n'
        open(c, 'w', encoding='utf-8', newline='\n').write(old + f'\n## {name}, {today}\n\nMusic: {r["song"]} (Mixkit Stock Music Free License)\n\n| Page | By | Licence |\n|---|---|---|\n' + ''.join(f'| {u} | {str(b).replace("|", " ")} | {l} |\n' for _, u, b, l in r['media']['credits']))
    put(git, change, f'stock: {name} guide'); print(f'IN STOCK: {name}, {r["seconds"]} s')


def recheck(git):
    """The next two waiting automatic reels: when the fares moved a lot since they were made, take the reel out and make it again."""
    for g in [g for g in waiting(load(STOCK, [])) if g.get('fare')][:2]:
        a = g['fare']
        if (now.date() - datetime.date.fromisoformat(a.get('checked') or a['date'])).days < 3: continue
        R = [r for r in facts.flights(a['iata']) if r['city'] in a['cities']]
        if not R: continue
        lo, hi = min(r['lo'] for r in R), max(r['top'] for r in R); mid, was = (lo + hi) / 2, sum(a['range']) / 2; ok = .77 < mid / was < 1.27; print('  fares', g['guide']['country'], a['range'], '->', [lo, hi], 'fine' if ok else 'CHANGED')

        def change():
            s = load(STOCK, [])
            for x in s:
                if x['video'] != g['video'] or x.get('tried'): continue
                if ok: x['fare']['checked'] = today
                else: x['approved'] = False; x['why'] = f'fares changed to {lo}-{hi}'
            if not ok: st = load(STATE); st['used'] = [u for u in st['used'] if u['name'] != g['guide']['country']]; save(STATE, st)
            save(STOCK, s)
        put(git, change, f'fares checked: {g["guide"]["country"]}')


def costs(git, most=6):
    """Keeps the daily costs of every place in the repository, a few a run, so a silent price site stops no reel any more (2026-12-25)."""
    C = load(HERE + '/costs.json', {}); age = lambda k: (now.date() - datetime.date.fromisoformat(C[k]['date'])).days if k in C else 999; Q = {'india': False}
    for t in load(HERE + '/topics.json') + load(HERE + '/trend_topics.json', []):
        for x in t.get('stops') or [t]: Q.setdefault(x['byt'], t.get('country', 'India') != 'India')
    real = facts.get; new = {}; facts.get = lambda u, *a, **k: real(u, *a, **dict(k, tries=1)); none = C.get('_none', {}); miss = {}
    try:
        for k in sorted((k for k in Q if age(k) > 20 and not (none.get(k, '') > str(now.date() - datetime.timedelta(days=10)))), key=lambda k: (k != 'india', -age(k)))[:most]:
            x = text(facts.get('https://www.budgetyourtrip.com/' + k)); v = facts.byt_read(k, x, Q[k]) if x else None; time.sleep(3)
            if v: new[k] = dict(date=today, v=v)
            else: miss[k] = today                                  # no page of its own: asked again after ten days
    except Exception as e: print('  costs:', str(e)[:120])
    finally: facts.get = real
    print('  cost pages read:', list(new))

    def change(): D = load(HERE + '/costs.json', {}); D.update(new); D['_none'] = {**D.get('_none', {}), **miss}; save(HERE + '/costs.json', D)
    if new or miss: put(git, change, f'daily costs of {len(new)} places')


def covers(git, only=None, most=6):
    """Every waiting reel gets its own cover (thumb.py, Rahul 2026-12-27). A reel without one still goes out, with a frame of the video as before."""
    import thumb
    for g in sorted([g for g in load(STOCK, []) if g.get('approved') and not g.get('tried') and not g.get('cover')], key=lambda g: g.get('not_before') or '')[:most]:
        key = g['guide'].get('id') or g['guide']['country']; slug = re.sub(r'[^a-z0-9]+', '-', key.lower()).strip('-')
        if only and slug not in only: continue
        W = f'{HERE}/work/cover-{slug}'; shutil.rmtree(W, ignore_errors=True)
        for d in ('assets', 'src'): os.makedirs(f'{W}/{d}')
        try:
            tip = None
            if g.get('tips'): tip = dict(load(f'{HERE}/tips_facts/{g["tips"]["slug"]}.json', {}), en=next((t.get('en', '') for t in load(HERE + '/tips.json') if t['slug'] == g['tips']['slug']), ''))
            f, x = thumb.cover(g, open(f'{ROOT}/guides/{key.lower()}.txt', encoding='utf-8').read(), sum(map(ord, slug)), W, tip)
            u = release('stock', f, f'{slug}-cover-{hashlib.md5(open(f, "rb").read()).hexdigest()[:6]}.jpg')

            def change():
                s = load(STOCK, [])
                for q in s:
                    if q['video'] == g['video'] and not q.get('tried') and q['bytes'] == g['bytes']: q['cover'] = u
                save(STOCK, s); c = HERE + '/CREDITS.md'; old = open(c, encoding='utf-8').read()
                if x['page'] not in old: open(c, 'w', encoding='utf-8', newline='\n').write(old + f'\n## Cover of {key}, {today}\n\n| Page | By | Licence |\n|---|---|---|\n| {x["page"]} | {str(x["by"]).replace("|", " ")} | {x["lic"]} |\n')
            put(git, change, f'cover: {key}'); print('COVER', key, u)
        except Exception as e: print('cover not made:', key, type(e).__name__, str(e)[:300])


def main():
    keep = '--keep' in sys.argv; one = next((a for a in sys.argv[1:] if not a.startswith('-')), ''); git = bool(os.environ.get('GITHUB_ACTIONS')); T = [t for t in load(HERE + '/topics.json') + load(HERE + '/trend_topics.json', []) if not t.get('hold')]
    if not keep:
        try: recheck(git)
        except Exception as e: print('fare check failed:', e)
        try: costs(git)
        except Exception as e: print('cost pages failed:', str(e)[:200])
        try: budget.stock(put, git)                                   # the strict budget inspector looks at every waiting reel (Rahul 2027-01-02)
        except Exception as e: print('budget check failed:', str(e)[:200])
    n = len([g for g in waiting(load(STOCK, [])) if not g.get('series') and not g.get('tips')]); st = load(STATE, dict(turn=0, used=[], failed={})); print(f'stock {n} of {TARGET}, made so far {st["turn"]}')
    if '--series' in sys.argv and sys.argv[sys.argv.index('--series') + 1] == 'tips': tips_run(git, keep, one or None); return
    if '--series' in sys.argv: series_run(git, keep, (one, sys.argv[sys.argv.index('--series') + 1])); return
    first = [] if one else [t for s in st.get('first', []) for t in T if t['slug'] == s]          # places Rahul asked for (state.json "first") go before everything else
    if first: print('asked for:', [t['name'] for t in first])
    if not one and not first and os.environ.get('TIPS', 'off') == 'on' and tips_run(git, keep): return
    # Rahul's rule 2026-12-21: at least one reel from abroad always waits in the stock; when none is left, the next run makes one, even when the stock is full
    away = {t['name'] for t in T if t.get('country', 'India') != 'India'} | {'Thailand', 'Vietnam', 'Bali', 'Singapore', 'Sri Lanka'}
    need_abroad = not one and not any(g['guide']['country'].split(' ')[0] in away or g['guide']['country'] in away for g in waiting(load(STOCK, [])) if not g.get('series') and not g.get('tips'))
    if need_abroad: print('no reel from abroad in the stock: making one'); T = [t for t in T if t['name'] in away]
    if n >= TARGET and not one and not need_abroad and not first: print('stock is full'); return
    if not one and not first and os.environ.get('SERIES', 'off') == 'on' and series_run(git, keep): return
    used = {u['slug']: u['date'] for u in st['used']}; age = lambda s: (now.date() - datetime.date.fromisoformat(used[s])).days if s in used else 999
    L = [t for t in T if t['slug'] == one] if one else [t for t in T if t['slug'] not in used] + sorted((t for t in T if t['slug'] in used and age(t['slug']) >= 60), key=lambda t: used[t['slug']])
    wait = lambda f: {1: 1, 2: 4}.get(f['n'], 20)                # days until a failed place is tried again
    if not one: L = [t for t in L if t['slug'] not in st['failed'] or (now.date() - datetime.date.fromisoformat(st['failed'][t['slug']]['date'])).days >= wait(st['failed'][t['slug']])]
    if not one:                                                  # one day abroad, next day India (Rahul 2026-12-24): make the kind that is fewer in the stock
        W8 = [g['guide']['country'] for g in waiting(load(STOCK, [])) if not g.get('series') and not g.get('tips')]; far = lambda name: any(name == a or name.startswith(a + ' ') for a in away)
        a, h = sum(map(far, W8)), sum(not far(x) for x in W8); print(f'waiting: {a} abroad, {h} India'); L.sort(key=lambda t: far(t['name']) != (a <= h))
        # the place Indians want most comes first (Rahul 2026-12-24, trend.py); the country of the last reels waits, so two Thailand or Dubai reels never follow each other
        try: import trend; sc = trend.refresh(T, lambda c: put(git, c, 'trend: where Indians want to go now')).get('score', {})
        except Exception as e: print('  trend: not used,', str(e)[:120]); sc = {}
        try: import viral; sc = viral.boost(sc)                        # what goes viral this week counts too (viral.py, Rahul 2026-12-27)
        except Exception as e: print('  research: not used,', str(e)[:120])
        L += [t for t in load(HERE + '/trend_topics.json', []) if t['slug'] not in used and t['slug'] not in st['failed'] and t['slug'] not in {x['slug'] for x in L}]
        land = {t['name']: t.get('country', '') for t in T}; near = [land.get(u['name'], '') for u in sorted(st['used'], key=lambda u: u['date']) if land.get(u['name'], 'India') not in ('', 'India')][-2:] + [land.get(x, x) for x in W8]
        L.sort(key=lambda t: (far(t['name']) != (a <= h), t.get('country', '') in near and far(t['name']), t['slug'] in used, -sc.get(t['slug'], 0))); print('next places:', [(t['slug'], sc.get(t['slug'], 0)) for t in L[:6]])
        L = first + [t for t in L if t not in first]
        if '--pick' in sys.argv: print('goes first:', L[0]['slug'] if L else None); return
    import visa
    for t in L[:3]:
        if not visa.still(t):                                       # the entry rule for Indians changed since it was written: a new one is taken when it is certain, else no reel
            e = visa.entry(t['country']); print('  visa rule changed for', t['name'], '->', e and e['title'])
            if not e: continue
            t['entry'] = e
        print(f'=== {t["name"]}', flush=True)
        try:
            r = make(t, st['turn'] + (1 if (one or t in first) and st['turn'] % 5 == 3 else 0))          # a place asked for by name always gets the Thailand style
            if keep: print('KEPT', r['video'], r['seconds']); return
            publish(r, git, any(g.get('tried') and g['guide']['country'] == t['name'] for g in load(STOCK, []))); return
        except Exception as e:
            why = f'{type(e).__name__}: {e}'[:400]; print('FAILED', t['name'], why); traceback.print_exc()
            if keep: sys.exit(1)
            if why.startswith('RuntimeError: voice: 429'): print('voice quota is used up for today, the place comes again next time'); break          # not the place's fault: it is not counted

            def change(): s = load(STATE, dict(turn=0, used=[], failed={})); f = s['failed'].get(t['slug'], dict(n=0)); s['failed'][t['slug']] = dict(n=f['n'] + 1, date=today, why=why); s['first'] = [x for x in s.get('first', []) if x != t['slug'] or f['n'] < 6]; save(STATE, s)
            put(git, change, f'maker: {t["name"]} not made')
    print('nothing new this time'); sys.exit(1 if n < 4 else 0)     # GitHub sends an email only when the stock gets low


if __name__ == '__main__':
    sys.stdout.reconfigure(line_buffering=True)
    if '--covers' in sys.argv: covers(bool(os.environ.get('GITHUB_ACTIONS')), [a for a in sys.argv[1:] if not a.startswith('-')], 99); sys.exit()
    try: main()
    finally:
        if not {'--keep', '--pick'} & set(sys.argv): covers(bool(os.environ.get('GITHUB_ACTIONS')))
