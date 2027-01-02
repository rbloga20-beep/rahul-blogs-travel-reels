"""Finds free photos and clips (CC0 / public domain / Pixabay), lets the AI look at them, and prepares the chosen ones.
Nothing is shown as a place unless the file's own title or tags name that place or its region."""
import io, os, pathlib, subprocess, urllib.parse, threading, time
import concurrent.futures as cf
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter
from net import *

UA = {'User-Agent': 'TravelGuideMediaFinder/1.0'}
norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()


BUSY = []                                                           # Wikimedia said "too many questions" twice: the other sites do the rest of this run


ONE = threading.Lock()


def commons(q):
    if len(BUSY) >= 2 and not q.startswith('File:'): return []
    u = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', format='json', **(dict(titles=q) if q.startswith('File:') else dict(generator='search', gsrsearch=q + ' haslicense:unrestricted filetype:bitmap', gsrnamespace=6, gsrlimit=20)), prop='imageinfo', iiprop='url|size|extmetadata|user', iiurlwidth=2560)); R = []
    with ONE:                                                      # Wikimedia wants one question at a time (four at once were refused, Aru Valley and Nishat Bagh stayed empty, 2026-12-28)
        ask = lambda: (lambda r: None if not r or '"error"' in r[:300] else r)(get(u, UA, tries=1, timeout=15)); x = ask()          # "Search is currently too busy" comes as a normal page
        if not x and (not BUSY or q.startswith('File:')): time.sleep(32); x = ask()
        if not x: BUSY.append(q)
        time.sleep(.4)
    for p in sorted(json.loads(x).get('query', {}).get('pages', {}).values(), key=lambda p: p.get('index', 0)) if x else []:
        if not p.get('imageinfo'): continue
        i = p['imageinfo'][0]; lic = i['extmetadata'].get('LicenseShortName', {}).get('value', '')
        # free for commercial use: CC0 / public domain, or CC BY with the name in CREDITS; never share-alike (it would bind the whole reel)
        if not re.search(r'CC0|Public domain|^PD|^CC BY [0-9.]+$', lic, re.I) or re.search('SA|NC|ND', lic) or min(i['width'], i['height']) < 1100: continue
        t = i.get('thumburl') or i['url']
        R.append(dict(kind='photo', small=re.sub(r'/\d+px-', '/500px-', t), url=t, page=i['descriptionurl'], name=p['title'][5:].rsplit('.', 1)[0], lic=lic, by=i['user']))
    return R[:8]


def unsplash(q):
    """Unsplash License: free for commercial use, no permission needed; the API asks to count each used photo (download_location) and to name the photographer."""
    k = env('UNSPLASH_ACCESS_KEY')
    if not k: return []
    x = get('https://api.unsplash.com/search/photos?' + urllib.parse.urlencode(dict(query=q[:100], per_page=12, content_filter='high')), dict(UA, Authorization='Client-ID ' + k), tries=2); R = []
    for i in json.loads(x).get('results', []) if x else []:
        if min(i['width'], i['height']) < 1100 or i.get('premium') or i.get('plus'): continue
        loc = ' '.join(filter(None, [(i.get('location') or {}).get('name'), (i.get('location') or {}).get('city')]))
        R.append(dict(kind='photo', small=i['urls']['small'], url=i['urls']['raw'] + '&w=2000&q=85&fm=jpg', page=i['links']['html'], name=' '.join(filter(None, [i.get('description'), i.get('alt_description'), loc, ' '.join(t.get('title', '') for t in i.get('tags', [])[:10])])),
                      lic='Unsplash License', by=(i.get('user') or {}).get('name', '?'), dl=i['links']['download_location']))
    return R[:6]


SLOW = []                                                           # Openverse hung for 90 s a question on 2026-12-24: after two silent answers it is left out for this run


def openverse(q):
    if len(SLOW) >= 2: return []
    x = get('https://api.openverse.org/v1/images/?' + urllib.parse.urlencode(dict(q=q, license='cc0,pdm', page_size=12)), UA, tries=1, timeout=8); R = []
    if not x: SLOW.append(q)
    for i in json.loads(x).get('results', []) if x else []:
        if min(i.get('width') or 0, i.get('height') or 0) < 1100: continue
        R.append(dict(kind='photo', small=i['thumbnail'], url=i['url'], page=i['foreign_landing_url'], name=(i.get('title') or '') + ' ' + ' '.join(t['name'] for t in (i.get('tags') or [])[:12]), lic='CC0' if i['license'] == 'cc0' else 'Public domain', by=i.get('creator') or '?'))
    return R[:6]


STOLEN = {8179327, 141457}                                                  # photos with a stock shop's watermark (Adobe Stock, found 2026-12-27)


def hand(f):
    """A picture chosen by hand in topics.json "photos": 'File:...' (Wikimedia) or 'unsplash:words|id' or 'pixabay:words|id' (found again by its words, so the same free-licence checks apply)."""
    o = load(HERE + '/hand/hand.json', {}).get(f)                  # kept in the project: Wikimedia refuses downloads when it is busy (2026-12-28)
    if o: u = pathlib.Path(HERE, 'hand', o['file']).as_uri(); return [dict(kind='photo', small=u, url=u, page=o['page'], name=o['file'], lic=o['lic'], by=o['by'])]
    if f.startswith('File:'): return commons(f)
    w, q = f.split(':', 1); q, i = q.split('|')
    return [x for x in (unsplash(q) if w == 'unsplash' else pix(q, False)) if x['page'].rstrip('/').endswith('-' + i)]


def pix(q, video):
    x = get(f"https://pixabay.com/api/{'videos/' if video else ''}?" + urllib.parse.urlencode(dict(key=env('PIXABAY_API_KEY'), q=q[:100], per_page=12, safesearch='true')), UA); R = []
    for h in json.loads(x).get('hits', []) if x else []:
        if h.get('id') in STOLEN or h.get('isAiGenerated') or re.search(r'\bai (generated|art)\b|ai-generated', h['tags'], re.I): continue
        slug = h['pageURL'].rstrip('/').split('/')[-1].rsplit('-', 1)[0].replace('-', ' ')
        if video:
            v = h['videos'].get('large') or {}; v = v if v.get('url') else h['videos']['medium']
            if h['duration'] < 5 or min(v['width'], v['height']) < 1000: continue
            R.append(dict(kind='clip', small=h['videos']['medium']['thumbnail'], url=v['url'], page=h['pageURL'], name=slug + ' ' + h['tags'], lic='Pixabay Content License', by=h['user'], sec=h['duration']))
        else:
            if min(h['imageWidth'], h['imageHeight']) < 1100: continue
            R.append(dict(kind='photo', small=h['webformatURL'], url=h['largeImageURL'], page=h['pageURL'], name=slug + ' ' + h['tags'], lic='Pixabay Content License', by=h['user']))
    return R[:6]


ASK = """You choose pictures for a travel guide about {name} ({region}, {country}). Each image is a sheet of numbered pictures for one subject; their titles and tags are listed below.
Return JSON {{"picks":[{{"sheet":0,"best":[{{"n":3,"x":0.5,"y":0.5}}]}}]}} with every sheet once. "best": up to {top} numbers, best first; [] when nothing fits. x and y (0 to 1) = the point that must be in the middle of the cut: the main subject's centre, for an animal its head (a tall 9:16 cut is made around it).
A picture fits only if it really shows the sheet's subject (check the title and tags, and what you see), is a real sharp photo or clip, bright and attractive, without watermark, text, borders, drawings, big faces, weapons, or anything unpleasant. For "scenery" sheets it must really be {name} or its region: a landscape, street, beach or landmark, never a single bird, animal, flower, person, statue or office building. For "sight" sheets that very sight must be visible (a temple sheet needs the temple building itself, not hills near it and not a statue or idol from anywhere). When unsure, leave it out.
{sheets}"""


def find(F, work, need=6):
    t = F['topic']; name, region = t['name'], t['region']; J = []; voy = t['voy'] if isinstance(t['voy'], str) else t['voy'][0]
    keys = {w for w in norm(name + ' ' + region + ' ' + voy + ' ' + ' '.join(x['name'] for x in t.get('stops', []))).split() if len(w) > 2 and w not in ('west', 'south', 'north', 'east', 'pradesh', 'nadu', 'mount')}
    J.append(('scenery: clips of ' + name, None, [('v', q) for q in F['clips'][:3] + [name, region + (' india' if t.get('country', 'India') == 'India' else '')]] + [('c', name), ('i', name), ('u', name)], 8))
    for d in F['days']:
        for s in d['spots'] + d.get('extra', []):
            e, c = s['en'], d.get('city') or name; q = [(k, f'{e} {c}') for k in 'coviu'] + [('i', m) for m in s.get('media', [])[:2]] + [('c', m) for m in s.get('media', [])[:1]] + [('v', m) for m in s.get('media', [])[:1]]          # Unsplash once per sight: 50 questions an hour are free
            J.append(('sight: ' + e, s, q, 2))
    for f in F['foods'][:2]: J.append(('food: ' + f['en'], f, [('i', f['en']), ('v', f['en']), ('c', f['en'] + ' food')], 2))

    def one(kq):
        k, q = kq
        try: return dict(c=commons, o=openverse, u=unsplash).get(k, lambda q: pix(q, k == 'v'))(q)
        except Exception as e: print('   search', k, q, type(e).__name__); return []

    def small(x):
        try: im = Image.open(io.BytesIO(get(x['small'], UA, tries=1, timeout=12, binary=True))).convert('RGB'); im.thumbnail((320, 225)); return im
        except Exception: return None
    plain = set('mall road bazaar street lane town village bridge tower house temple park valley lake national point view viewpoint museum water waterfall waterfalls falls fall pass dam fort palace beach garden gardens hill hills hot springs spring church monastery island river cave caves market station castle city old great folk culture museum'.split()) | keys
    sheets, imgs, info = [], [], []
    import time; t0 = time.time()
    with cf.ThreadPoolExecutor(3) as ex: ALL = list(ex.map(lambda j: sum(map(one, j[2]), []), J)); print(f'   searched in {time.time() - t0:.0f} s')          # three subjects at a time
    for (title, o, qs, top), found in zip(J, ALL):
        R, seen = [], set(); food = title.startswith('food'); sp = [w for w in norm(o['en']).split() if len(w) > 2] if o else []; own = [w for w in sp if w not in plain and len(w) > 3]        # a sight's picture must carry the sight's own name
        for x in found:
            n = norm(x['name']).split()
            named = any(w in n for w in norm(o['en']).split() if len(w) > 2) if food else (all(w in n for w in sp) and any(w in n for w in keys) if o and not own else any(any(q.startswith(w[:6]) for q in n) for w in own) if o else any(w in n for w in keys))
            if x['url'] in seen or not named: continue
            seen.add(x['url']); R.append(x)
        R = R[:16]
        with cf.ThreadPoolExecutor(5) as ex: T = [(x, i) for x, i in zip(R, ex.map(small, R)) if i]
        print(f'   {title}: {len(T)} candidates')
        if not T: continue
        W = Image.new('RGB', (4 * 330, -(-len(T) // 4) * 260), 'white'); d = ImageDraw.Draw(W)
        for i, (x, im) in enumerate(T): p = (i % 4 * 330, i // 4 * 260); W.paste(im, p); d.text((p[0] + 4, p[1] + 228), f'#{i} {x["kind"]}', fill='red', font_size=26)
        b = io.BytesIO(); W.save(b, 'JPEG', quality=80); imgs.append(b.getvalue()); K = [x for x, _ in T]; info.append((title, o, K))
        sheets.append(f'Sheet {len(info) - 1}, subject "{title}":\n' + '\n'.join(f'  #{i} {x["name"][:130]}' for i, x in enumerate(K)))
    P = []
    for a in range(0, len(info), 5):                              # a few sheets at a time, so the AI looks carefully
        part = list(range(a, min(a + 5, len(info))))
        r = gemini(ASK.format(name=name, region=region, country=t.get('country', 'India'), top=8, sheets='\n'.join(sheets[i] for i in part)), [imgs[i] for i in part], temp=.2, check=lambda j, part=part: '' if {p.get('sheet') for p in j.get('picks', [])} >= set(part) else f'sheets {part} once each')
        P += [p for p in r['picks'] if p['sheet'] in part]
    used, cred, clips = set(), [], []; by = {p['sheet']: p.get('best') or [] for p in P}
    for i, (title, o, K) in enumerate(info):                       # a sight whose sheet got no pick is looked at once more, alone
        if not title.startswith('sight') or by.get(i): continue
        try: by[i] = next(p for p in gemini(ASK.format(name=name, region=region, country=t.get('country', 'India'), top=3, sheets=sheets[i]), [imgs[i]], temp=.2, check=lambda j, i=i: '' if i in {p.get('sheet') for p in j.get('picks', [])} else f'sheet {i} is missing')['picks'] if p['sheet'] == i).get('best') or []
        except Exception as e: print('   second look', title, str(e)[:80])
        print('   second look:', title, len(by.get(i) or []), 'picks')

    def take(x, c, n):
        if x['url'] in used: return None
        try: m = prepare(x, float(c.get('x', .5)), float(c.get('y', .5)), n, work)
        except Exception as e: print('   media failed', x['page'], str(e)[:90]); return None
        if x.get('dl'): get(x['dl'], dict(UA, Authorization='Client-ID ' + env('UNSPLASH_ACCESS_KEY')), tries=1)      # Unsplash: count the download
        used.add(x['url']); cred.append([n, x['page'], x['by'], x['lic']]); return m
    for i in sorted(range(len(info)), key=lambda i: info[i][1] is None):        # the sights choose first, the rest is scenery
        title, o, K = info[i]
        for c in by.get(i, []):
            if not isinstance(c.get('n'), int) or not 0 <= c['n'] < len(K): continue
            if o is None and len(clips) >= 8: break
            m = take(K[c['n']], c, f'm{len(used)}')
            if m and o is not None: o['pic'] = m; break
            if m: clips.append(m)
    for turn in range(2):                                          # the picture as it will stand on the screen: is the sight really in it? (Japan 2026-12-24: Fuji and the castle were cut away)
        S = [(o, K, by.get(i, [])) for i, (title, o, K) in enumerate(info) if o is not None and o.get('pic') and title.startswith('sight')]
        if not S: break
        W = Image.new('RGB', (min(5, len(S)) * 290, -(-len(S) // 5) * 540), 'white'); d = ImageDraw.Draw(W)
        for n, (o, _, _) in enumerate(S):
            i = o['pic']['id']; f = f'{work}/assets/{i}.jpg' if o['pic']['kind'] == 'photo' else f'{work}/src/{i}_still.jpg'; W.paste(Image.open(f).convert('RGB').resize((280, 498)), (n % 5 * 290, n // 5 * 540)); d.text((n % 5 * 290 + 4, n // 5 * 540 + 502), f'#{n}', fill='red', font_size=30)
        b = io.BytesIO(); W.save(b, 'JPEG', quality=85)
        try: r = gemini(f'Each numbered picture is the background of one scene of a travel reel about {name}. The subjects: ' + '; '.join(f'#{n} {o["en"]}' for n, (o, _, _) in enumerate(S)) + '. For each number: does the picture clearly show that subject, whole enough to be recognised, bright and not mostly empty sky, dark, or cut away? Return JSON {"pictures":[{"n":0,"ok":true,"other":false,"why":"max 8 words"}]} with every number once; "other" is true only when it shows a different place or thing.', [b.getvalue()], temp=.1, check=lambda j: '' if {p.get('n') for p in j.get('pictures', [])} >= set(range(len(S))) else 'every number once')
        except Exception as e: print('   crop check left out', str(e)[:80]); break
        bad = [p for p in r['pictures'] if not p.get('ok') and 0 <= p['n'] < len(S)]; print('   crop check:', len(S) - len(bad), 'of', len(S), 'fine', [(S[p['n']][0]['en'], p.get('why')) for p in bad])
        for p in bad:
            o, K, B = S[p['n']]; new = None
            for c in B:
                if isinstance(c.get('n'), int) and 0 <= c['n'] < len(K) and not new: new = take(K[c['n']], c, f'm{len(used)}')
            if new: cred[:] = [q for q in cred if q[0] != o['pic']['id']]; o['pic'] = new
            elif turn and p.get('other'): o.pop('pic')             # a wrong place and nothing better: the sight counts as one without a picture; a weak picture of the right place stays
        if not bad: break
    for s in [s for d in F['days'] for s in d['spots']] + F['foods']:           # a picture looked at by hand (topics.json "photos") goes before what the AI chose (Udupi's temple had only a brass idol, 2026-12-28)
        for k, (f, cx, cy) in t.get('photos', {}).items():
            if k.lower() not in s['en'].lower(): continue
            if not f: s.pop('pic', None); continue                 # named as having no free picture: better none than a wrong one (dal puri came as dahi vada, 2027-01-02)
            try:
                x = next(iter(hand(f)), None); m = x and take(x, dict(x=cx, y=cy), f'm{len(used)}')
                if m: cred[:] = [q for q in cred if q[0] != (s.get('pic') or {}).get('id')]; s['pic'] = m; print('   hand-checked', x['page'])
            except Exception as e: print('   hand-checked picture not read', k, str(e)[:80])
    ab, fee = t.get('country', 'India') != 'India', lambda s: s.get('price') or s.get('single') or 0; must = [norm(m) for v in (t.get('famous') or {}).values() for m in v[1]]
    for d in F['days']:                                            # Rahul 2026-12-24: no drawn scene where a sight belongs; a sight without a real picture gives its place to one that has one
        for n, s in enumerate(d['spots']):
            if s.get('pic') or any(all(w in norm(s['en']).split() for w in m.split()) for m in must): continue
            x = next(((e, x) for e in F['days'] if e.get('city') == d.get('city') for x in e.get('extra', []) if x.get('pic') and x.get('line') and (ab or fee(x) <= fee(s))), None)
            if x: x[0]['extra'].remove(x[1]); print('   no picture of', s['en'], '->', x[1]['en']); d['spots'][n] = x[1]
    for d in F['days']:                                            # still none: a wider search only for this sight, before a drawn scene has to stand there
        for s in d['spots']:
            if not s.get('pic'): s['pic'] = other(F, work, cred, s, d.get('city') or name)
            if not s.get('pic'): s.pop('pic', None)
    for d in F['days']:                                            # still no free picture anywhere: left out, when the day keeps another sight with one and it is no must-see (Nishat Bagh, Pahalgam golf course)
        for s in [s for s in d['spots'] if not s.get('pic') and not any(all(w in norm(s['en']).split() for w in m.split()) for m in must)]:
            if any(o.get('pic') for o in d['spots']): d['spots'].remove(s); print('   no picture anywhere, left out:', s['en'])
    for d in F['days']: d.pop('extra', None)
    clips.sort(key=lambda m: m['kind'] != 'clip')                  # a moving opening when there is one
    spots = [s for d in F['days'] for s in d['spots']]; got = sum(1 for s in spots if s.get('pic'))
    if len(clips) < 5: clips += [s['pic'] for s in spots if s.get('pic')][:5 - len(clips)]
    print(f'   pictures: {got} of {len(spots)} sights, {len(clips)} scenery')
    if len(clips) < min(2, need) or len(used) < need: raise RuntimeError(f'too few real pictures of {name}')
    return dict(clips=clips, credits=cred)


def other(F, work, cred, s, city):
    """One more real picture of a sight: many search words, a strict look at the finished cut. None when no free one exists. Adds its line to `cred`."""
    t, e = F['topic'], s['en']; had = {c[1] for c in cred} | set(s.get('not', [])); words = [w for w in norm(e).split() if len(w) > 2]; plain = set('the and temple road park lake valley national point view museum waterfall falls fort palace beach garden hill market city old'.split()) | set(norm(city + ' ' + t['name']).split())
    own = [w for w in words if w not in plain and len(w) > 3]; here = set(norm(f'{city} {t["name"]} {t["region"]}').split()); R, seen = [], set()
    for k, (f, cx, cy) in t.get('photos', {}).items():             # looked at by hand (topics.json "photos"): taken as it is
        if not f or k.lower() not in e.lower(): continue
        x = next(iter(hand(f)), None)
        if x and x['page'] not in had:
            try: n = f'h{len(cred)}{len(e)}'; m = prepare(x, cx, cy, n, work); cred.append([n, x['page'], x['by'], x['lic']]); print('   hand-checked', x['page']); return m
            except Exception as ex: print('   media failed', x['page'], str(ex)[:90])
    also = next((v for k, v in t.get('pics', {}).items() if k.lower() in e.lower()), [])          # words by which photographers call it (the Lidder is 'river in Pahalgam')
    Q = [(f, q) for q in dict.fromkeys([e, f'{e} {city}', *also, *s.get('media', []), ' '.join(own + [city])]) for f in (commons, unsplash, lambda q: pix(q, False), lambda q: pix(q, True), openverse) if f is commons or not q.startswith('File:')]
    def ask(x):
        try: return x[0](x[1])
        except Exception: return []
    with cf.ThreadPoolExecutor(4) as ex: found = sum(ex.map(ask, Q), [])
    for x in found:
        n = norm(x['name']).split()
        if x['page'] in had or x['url'] in seen or not (any(all(w in n for w in norm(a).split()) for a in also) or any(q.startswith(w[:6]) for w in own for q in n) if own else all(w in n for w in words) and here & set(n)): continue
        seen.add(x['url']); R.append(x)
    T = []
    for x in R[:20]:
        try: im = Image.open(io.BytesIO(get(x['small'], UA, tries=1, timeout=12, binary=True))).convert('RGB'); im.thumbnail((320, 225)); T.append((x, im))
        except Exception: pass
    print(f'   wider search {e}: {len(T)} candidates')
    if not T: return None
    W = Image.new('RGB', (4 * 330, -(-len(T) // 4) * 260), 'white'); d = ImageDraw.Draw(W)
    for i, (x, im) in enumerate(T): p = (i % 4 * 330, i // 4 * 260); W.paste(im, p); d.text((p[0] + 4, p[1] + 228), f'#{i}', fill='red', font_size=26)
    b = io.BytesIO(); W.save(b, 'JPEG', quality=80)
    try: best = gemini(ASK.format(name=t['name'], region=t['region'], country=t.get('country', 'India'), top=4, sheets=f'Sheet 0, subject "sight: {e}":\n' + '\n'.join(f'  #{i} {x["name"][:130]}' for i, (x, _) in enumerate(T))), [b.getvalue()], temp=.1, check=lambda j: '' if j.get('picks') else 'sheet 0 once')['picks'][0].get('best') or []
    except Exception as ex: print('   wider search', str(ex)[:80]); return None
    for c in best[:4]:
        if not isinstance(c.get('n'), int) or not 0 <= c['n'] < len(T): continue
        x = T[c['n']][0]; n = f'w{len(cred)}{len(e)}{c["n"]}'
        try:
            m = prepare(x, float(c.get('x', .5)), float(c.get('y', .5)), n, work); f = f'{work}/assets/{n}.jpg' if m['kind'] == 'photo' else f'{work}/src/{n}_still.jpg'; o = io.BytesIO(); im = Image.open(f).convert('RGB'); im.thumbnail((720, 1280)); im.save(o, 'JPEG', quality=85)
            r = gemini(f'This picture stands in a travel reel about {t["name"]} under the title "{e}" ({city}). Title and tags of the file: {x["name"][:200]}. Does it really show {e}, recognisable, not cut away, bright and attractive, without watermark? Return JSON {{"ok":true,"why":"max 8 words"}}', [o.getvalue()], temp=0, check=lambda j: '' if isinstance(j.get('ok'), bool) else 'ok: true or false')
        except Exception as ex: print('   media failed', x['page'], str(ex)[:90]); continue
        if not r['ok']: print('   not taken', x['page'], r.get('why')); continue
        if x.get('dl'): get(x['dl'], dict(UA, Authorization='Client-ID ' + env('UNSPLASH_ACCESS_KEY')), tries=1)
        cred.append([n, x['page'], x['by'], x['lic']]); print('   found', x['page']); return m
    return None


def stamped(ims):
    """Numbers of the pictures that carry the pale repeated watermark of a stock shop. People upload stolen pictures to free sites
    (Jaisalmer 2026-12-26: a Pixabay photo with "Adobe Stock" all over it); at a small size nobody sees it, so the fine detail is made strong first."""
    out = []
    for a in range(0, len(ims), 4):
        B = []
        for i, im in enumerate(ims[a:a + 4]):
            im = im.convert('RGB'); im.thumbnail((1280, 1280)); g = im.convert('L'); e = Image.blend(g, ImageChops.add(ImageChops.subtract(g, g.filter(ImageFilter.GaussianBlur(9)), .28, 128), Image.new('L', g.size, 0)), .8)
            b = io.BytesIO(); e.save(b, 'JPEG', quality=88); B.append(b.getvalue())
        r = gemini(f'These {len(B)} grey pictures (number 0 to {len(B) - 1}, in this order) are photos with their fine detail made strong. Which of them carry a WATERMARK of a stock photo shop: a pale word such as "Adobe Stock", "shutterstock", "iStock", "Getty", "alamy", "dreamstime", "depositphotos", "123RF", often repeated and tilted over the whole picture? Signs, shop names, boards and writing on buildings that belong to the scene are NOT a watermark; neither is grain. Return JSON {{"marked":[{{"n":0,"word":"the word you can read"}}]}}, [] when none.',
                   B, temp=0, models=MODELS[::-1], check=lambda j: '' if isinstance(j.get('marked'), list) and all(isinstance(m, dict) and isinstance(m.get('n'), int) for m in j['marked']) else 'marked: list of n and word')
        out += [a + m['n'] for m in r['marked'] if 0 <= m['n'] < len(B) and re.search(r'adobe|stock|getty|alamy|dreamstime|deposit|123 ?rf|vecteezy|freepik|envato|pond5|bigstock|canva', str(m.get('word')), re.I)]
    return out


def probe(s, what): return subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', what, '-of', 'csv=p=0:s=x', s], capture_output=True, text=True, check=True).stdout.strip()


def prepare(x, cx, cy, n, work):
    os.makedirs(work + '/src', exist_ok=True); os.makedirs(work + '/assets', exist_ok=True); s = f'{work}/src/{n}' + ('.mp4' if x['kind'] == 'clip' else '.img')
    b = get(x["url"], UA, tries=4 if x["kind"] == "clip" else 2, timeout=180 if x["kind"] == "clip" else 45, binary=True)          # a photo has other candidates: no minutes of waiting for one
    if not b: raise RuntimeError('download')
    open(s, 'wb').write(b)
    if x['kind'] == 'photo':
        im = Image.open(s).convert('RGB'); w, h = im.size; cw, ch = min(w, h * 9 / 16), min(h, w * 16 / 9)
        if 'pixabay' in x['page']:                                 # anybody can upload there; the other sites look at each photo first
            try: bad = stamped([im])
            except RuntimeError as e: bad = []; print('   watermark check left out', str(e)[:80])
            if bad: raise RuntimeError('watermark of a stock shop')
        l = min(max(0, cx * w - cw / 2), w - cw); t = min(max(0, cy * h - ch * .5), h - ch)
        im = im.crop((round(l), round(t), round(l + cw), round(t + ch))).resize((1200, 2134), Image.LANCZOS); im.save(f'{work}/assets/{n}.jpg', quality=90)
        im.crop((0, 440, 1200, 1640)).resize((700, 700)).save(f'{work}/src/{n}_pdf.jpg', quality=85); soft(im, n, work)
        return dict(kind='photo', id=n)
    w, h = map(int, probe(s, 'stream=width,height').replace('x', ' ').split()[:2]); cw, ch = min(w, h * 9 / 16), min(h, w * 16 / 9); l = min(max(0, cx * w - cw / 2), w - cw)
    crop = f'{int(cw) // 2 * 2}:{int(ch) // 2 * 2}:{int(l)}:(ih-oh)/2'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '2', '-i', s, '-frames:v', '1', '-vf', f'crop={crop},scale=1080:1920', f'{work}/src/{n}_still.jpg'], check=True)
    im = Image.open(f'{work}/src/{n}_still.jpg').convert('RGB'); im.crop((0, 420, 1080, 1500)).save(f'{work}/src/{n}_pdf.jpg', quality=88); soft(im, n, work)
    return dict(kind='clip', id=n, crop=crop, sec=x['sec'])


def soft(im, n, work):
    """Blurred scenery: the background for a sight that has no free picture of its own (so no wrong place is ever shown as it)."""
    ImageEnhance.Brightness(im.resize((600, 1067)).filter(ImageFilter.GaussianBlur(9))).enhance(.82).resize((1200, 2134), Image.BICUBIC).save(f'{work}/assets/{n}_s.jpg', quality=85)


def cut(m, out, need, work, start=0):
    """A clip exactly as long as its scene. Too short: slowed down a little, then repeated."""
    s = f'{work}/src/{m["id"]}.mp4'; have = float(probe(s, 'format=duration')); ss = min(start, max(0, have - need - .3)); k = min(1.6, max(1, need / max(1, have - ss - .15)))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-stream_loop', '3', '-ss', f'{ss:.2f}', '-i', s, '-t', f'{need:.2f}', '-an', '-vf', f"setpts={k:.3f}*PTS,crop={m['crop']},scale=1080:1920:flags=lanczos,fps=30,setsar=1",
                    '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-g', '15', '-pix_fmt', 'yuv420p', out], check=True)
