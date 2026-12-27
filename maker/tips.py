"""Tips reels (Rahul's ask 2026-12-21): besides the guides, 4-5 short reels a month with rules and tips Indian travellers must know
(cash limits, duty-free, fast-track immigration, flight rights...), in our own cartoon look. They go out on a weekday only, never Saturday or Sunday.
Facts only from official pages listed in tips.json; every tip carries a quote that code finds in its page, every number on screen stands in that quote,
and a second AI call reads every spoken line against the pages."""
import datetime, os, re, shutil
from net import *
from hindi import N
import facts, series, media

TOPICS = load(HERE + '/tips.json', [])
EMO = dict(series.EMO, gold='1fa99', police='1f46e', clock='23f0', warning='26a0', check='2705', customs='1f6c3', baggage='1f6c4', receipt='1f9fe', document='1f4c4',
           embassy='1f3db', selfie='1f933', moneybag='1f4b0', fine='1f4b8', banned='1f6ab', departure='1f6eb')
DIGITS = re.compile(r'\d[\d,.]*')


def topic(slug):
    t = next((x for x in TOPICS if x['slug'] == slug), None)
    if not t: raise RuntimeError('unknown tip ' + slug)
    return t


def pages(t):
    import pymupdf
    P = {}
    for k, u in zip('ABCD', t['sources']):
        b = get(u, BROWSER, tries=3, timeout=90, binary=True)
        if not b: print('   page failed', u); continue
        x = ' '.join(p.get_text() for p in pymupdf.open(stream=b, filetype='pdf')) if b[:4] == b'%PDF' else facts.text(b.decode('utf-8', 'ignore'))
        x = re.sub(r'\s+', ' ', x)
        if len(x) > 1500: P[k] = dict(url=u, site=re.sub(r'^www\.', '', u.split('/')[2]), text=x[:80000], n=facts.norm(x[:80000]))
    return P


ASK = """You write a short Hindi reel for Indian travellers: "{en}" ({hi}). Use only facts that stand in the official pages below, the newest rules when pages differ.
Return JSON {{"items":[{{"key":"one key from KEYS","screen":"the rule on screen, English, max 26 characters (numbers allowed, e.g. 'Rs 25,000 max')","hi":"the tip's headline as spoken, Devanagari, 2 to 6 words",
"say":"one Hindi line, 8 to 20 words, the rule and what to do (numbers as Hindi words, e.g. पच्चीस हज़ार रुपये)","warn":true when breaking it brings a fine, seizure, a refusal or a lost trip,
"pic":"2 to 4 English words to find a real stock video of exactly this thing or place, e.g. 'counting indian money', 'passport control airport'",
"quote":"words from one page that state this rule, copied exactly, 6 to 35 words","src":"page letter"}}],
"hook":"one Hindi question of 4 to 10 words that makes a traveller stop scrolling, Devanagari","screen":"reel title, English or Hindi, max 24 characters",
"clips":["2 English search phrases for real stock videos that fit (e.g. 'airport passport check')"]}}
Rules: 4 to 6 items, each a different point, the most useful and surprising first. A number on screen must stand in its quote. Plain tips a traveller can act on, no history of the law.
Hindi lines: Devanagari only, natural spoken Hindi like a friend (तुम form: ले जाओ, देखो), English words people use (पासपोर्ट, कस्टम्स, फ़ॉर्म) in Devanagari letters, NO digits.
Write the way people really talk: वेबसाइट or पेज (never पन्ना), कैश (never नकद), वैलिड (never वैध), फ़िंगरप्रिंट. English screen lines must have one meaning only ("Hiding cash = Penalty", not "Hide it = fine").
KEYS: {keys}"""


def check(P):
    def c(j):
        I, e = j.get('items') or [], []
        if not 4 <= len(I) <= 6: return '4 to 6 items'
        if not series.hindi(j.get('hook', ''), 3, 12) or not 2 <= len(j.get('screen', '')) <= 26: e.append('hook: Devanagari 4-10 words, no digits; screen max 24')
        for x in I:
            n = x.get('screen') or '?'
            if x.get('key') not in EMO: e.append(f'{n}: key must be one of KEYS')
            if not series.quoted(P, x): e.append(f'{n}: its quote is not in page {x.get("src")}, copy it exactly')
            elif any(d.replace(',', '').rstrip('.') not in x['quote'].replace(',', '') for d in DIGITS.findall(n)): e.append(f'{n}: a number on screen is not in its quote')
            if len(str(x.get('quote', '')).split()) > 40: e.append(f'{n}: quote max 35 words')
            if not 1 <= len(str(x.get('pic') or '').split()) <= 6: e.append(f'{n}: pic = 2 to 4 English words')
            if not 3 <= len(n) <= 28: e.append(f'{n}: screen max 26 characters')
            if not series.hindi(x.get('hi', ''), 2, 7) or not series.hindi(x.get('say', ''), 6, 22): e.append(f'{n}: hi 2-6 and say 8-20 Devanagari words, no digits')
        return '; '.join(e[:8])
    return c


def ready(t, P):
    """Facts already read from the official pages (tips_facts/<slug>.json, no AI quota needed). They count only while every quote still stands on its page;
    a page that does not open today is trusted for 120 days after the day it was read."""
    j = load(f'{HERE}/tips_facts/{t["slug"]}.json')
    if not j or str(datetime.date.today()) > j.get('until', '9999'): return None          # until = rules that are known to change soon
    old = (datetime.date.today() - datetime.date.fromisoformat(j['read'])).days; bad = []
    for x in j['items']:
        if (x['src'] in P and not series.quoted(P, x)) or (x['src'] not in P and old > 120): bad.append(x['screen'])
    full = {k: P.get(k) or dict(site='', text='', n=facts.norm(' '.join(x['quote'] for x in j['items'] if x['src'] == k))) for k in 'ABCD'}
    e = check(full)(j)
    if bad or e: print('   saved facts not used:', bad, e); return None
    print('   saved facts of', j['read'], 'still stand,', len(P), 'pages opened')
    j['sources'] = dict(zip('ABCD', t['sources'])); return j


def research(t):
    P = pages(t); print('  pages', {k: (x['site'], len(x['text'])) for k, x in P.items()})
    j = ready(t, P)
    if j: j.update(date=str(datetime.date.today()), slug=t['slug'], en=t['en']); return j
    if not P: raise RuntimeError('no source page opened')
    body = '\n\n'.join(f'=== PAGE {k} ({x["site"]}) ===\n{x["text"][:70000]}' for k, x in P.items())
    j = gemini(ASK.format(en=t['en'], hi=t['hi'], keys=' '.join(EMO)) + '\n\nPAGES:\n' + body, check=check(P), temp=.4, models=series.BIG)
    series.review(dict(name=t['en']), P, j['items']); j['items'] = [x for x in j['items'] if not x.get('drop')]
    if len(j['items']) < 3: raise RuntimeError('tips: too few left after the review')
    j['sources'] = {k: x['url'] for k, x in P.items()}; j['date'] = str(datetime.date.today()); j['slug'] = t['slug']; j['en'] = t['en']
    return j


PICK = """You choose the background picture for each tip of a reel for Indian travellers: "{en}". Each image is a sheet of numbered pictures for one tip; titles and tags are listed below.
Return JSON {{"picks":[{{"sheet":0,"best":[3,1]}}]}} with every sheet once; "best" = up to 3 numbers, best first, [] when nothing fits.
A picture fits only when a viewer sees at once what the tip is about. Real, sharp, bright; a clip is better than a photo. Indian money must be today's notes (Rs 500, 200, 100), never the withdrawn pink Rs 2000 note. Never: animated or falling money, another country's flag, police or money presented as Indian, guns, readable names on documents, big faces looking into the camera, text, watermarks, drawings, anything sad or unpleasant.
{sheets}"""


def clips(j, W):
    """A real clip or photo for every tip where a good one exists (Pixabay, Unsplash), and two for the opening and the end. An AI looks at the candidates first."""
    import io, concurrent.futures as cf
    from PIL import Image, ImageDraw
    J = [(q, None) for q in (j.get('clips') or [])[:2]] + [(x['pic'], x) for x in j['items']]
    def find(q):
        R = []
        for f in (lambda: media.pix(q, True), lambda: media.pix(q, False)[:4], lambda: media.unsplash(q)[:4]):
            try: R += f()
            except Exception as e: print('   search', q, type(e).__name__)
        T = []
        for x in R[:12]:
            try: im = Image.open(io.BytesIO(get(x['small'], media.UA, tries=1, timeout=12, binary=True))).convert('RGB'); im.thumbnail((320, 225)); T.append((x, im))
            except Exception: pass
        return T
    with cf.ThreadPoolExecutor(3) as ex: L = list(ex.map(find, [q for q, _ in J]))
    imgs, txt = [], []
    for n, ((q, x), T) in enumerate(zip(J, L)):
        S = Image.new('RGB', (4 * 330, max(1, -(-len(T) // 4)) * 260), 'white'); d = ImageDraw.Draw(S)
        for i, (c, im) in enumerate(T): S.paste(im, (i % 4 * 330, i // 4 * 260)); d.text((i % 4 * 330 + 4, i // 4 * 260 + 228), f'#{i} {c["kind"]}', fill='red', font_size=26)
        b = io.BytesIO(); S.save(b, 'JPEG', quality=80); imgs.append(b.getvalue())
        txt.append(f'Sheet {n}, ' + (f'tip "{x["screen"]}"' if x else 'opening of the reel (an airport or travel mood)') + f', searched "{q}":\n' + '\n'.join(f'  #{i} {c["name"][:120]}' for i, (c, _) in enumerate(T)))
    a = gemini(PICK.format(en=j.get('en', ''), sheets='\n'.join(txt)), imgs, temp=.2, models=MODELS[::-1], check=lambda a: '' if {p.get('sheet') for p in a.get('picks', [])} >= set(range(len(J))) else 'every sheet once')
    best = {p['sheet']: p.get('best') or [] for p in a['picks']}; C, cred, op = [], [], []
    for n, ((q, x), T) in enumerate(zip(J, L)):
        mine = [i for i, (c, _) in enumerate(T) if x and x.get('use') and c['page'] == x['use']]          # a picture already looked at and chosen in tips_facts
        for i in mine + [i for i in best.get(n, []) if isinstance(i, int) and 0 <= i < len(T) and i not in mine]:
            c = T[i][0]
            if any(z['url'] == c['url'] for z in cred): continue
            try: m = media.prepare(c, .5, .5, f'm{len(cred)}', W)
            except Exception as e: print('   media failed', str(e)[:80]); continue
            if c.get('dl'): get(c['dl'], dict(media.UA, Authorization='Client-ID ' + env('UNSPLASH_ACCESS_KEY')), tries=1)
            cred.append(dict(url=c['url'], n=m['id'], page=c['page'], by=c['by'], lic=c['lic'])); C.append(m); print('   picture', q, '->', c['kind'], c['page'])
            if x: x['bg'] = m['id']
            else: op.append(m['id'])
            break
        else: print('   no picture for', q)
    return dict(clips=C, open=op, credits=[[c['n'], c['page'], c['by'], c['lic']] for c in cred])


def plan(t, j, turn, m):
    S, SC, MK = [], [], []; side = [620]; I = j['items']; n = len(I)
    def sec(i): S.append([i, []]); side[0] = 650 - side[0]
    def b(x):
        x = x.strip(); x = x if re.search(r'[,।?!]$', x) else x.rstrip('.') + '।'
        S[-1][1].append(x); return [S[-1][0], len(S[-1][1]) - 1]
    def scene(at, bg, title=None, cards=(), **k):
        s = dict(at=at, bg=bg, x=side[0], titles=[dict(at=at, **title)] if title else [], cards=list(cards), **k); side[0] = 650 - side[0]; SC.append(s); return s
    card = lambda at, h, st=0, size=76: dict(at=at, h=h, st=st, size=size)
    T = lambda a, b='', badge='': dict(a=a, b=b, badge=badge)
    toon = lambda k, art='': dict(k='toon', n=k, art=art)
    C = m.get('clips', []); K = {c['id']: c['kind'] for c in C}; op = m.get('open') or [c['id'] for c in C][:2]; clip = lambda i: dict(k=K[op[i % len(op)]], id=op[i % len(op)]) if op else toon(i)
    v = turn % 3
    sec('hook'); a = b(j['hook'])
    c = b(['यहीं पर, बहुत लोग गलती करते हैं।', 'ज़्यादातर लोगों को, ये पता ही नहीं होता।', 'एयरपोर्ट पर फँसने से, अच्छा है पहले जान लो।'][v]); d = b(f'ये {N[n]} बातें, जाने से पहले जान लो।'); e = b('स्क्रीनशॉट ले लो!' if v != 1 else 'वीडियो सेव कर लो!')
    scene(a, clip(0), T(*(j.get('cover') or [j['screen'], t['hi'] if len(t['hi']) <= 34 else ''])), [card(c, 'ध्यान दो!', 'stamp', 120)], cover=1)
    scene(d, toon(1, 'e:' + EMO[I[0]['key']]), T(f'{n} ज़रूरी बातें'), [card(e, 'Save करो' + f'<div class="grn" style="font-size:.8em">काम आएगा</div>', 1, 84)], open=1)
    for k, x in enumerate(I):
        sec(f'i{k}'); a = b(x['hi'] + ','); d = b(x['say']); MK.append([a, f'{k + 1} / {n}'])
        say = [card(d, '⚠ ध्यान रहे', 'stamp', 84)] if x.get('warn') else []
        scene(a, toon(k + 2, 'e:' + EMO[x['key']]), T(x['screen'], '', f'Tip {k + 1}'), [] if x.get('bg') else say, wipe=int(k == 0))
        if x.get('bg'): scene(d, dict(k=K[x['bg']], id=x['bg']), T(x['screen'], '', f'Tip {k + 1}'), [card(d, x['hi'], 1, 92)] + say)          # the rule is read out over a real picture
    sec('sum'); a = b('तो ये रही, पूरी लिस्ट।'); c = b('अपने दोस्तों को भी भेज देना!')
    scene(a, dict(k='table', n=0, rows=[[f'Tip {k + 1}', x['screen']] for k, x in enumerate(I)]), T('पूरी List'), [], wipe=1)
    sec('end'); a = b('इसकी पूरी चेकलिस्ट, पीडीएफ़ में चाहिए?'); c = b('मुझे फ़ॉलो करो,'); d = b('और कुछ भी कमेंट कर दो,'); e = b('मैं तुमको डीएम कर दूँगा!')
    scene(a, clip(1), T('पूरी Checklist चाहिए?'), [card(c, '1. Follow करो', 1, 104), card(d, '2. कुछ भी Comment करो', 0, 76), card(e, 'PDF आपके DM में!', 'stamp', 92)], open=1)
    split = lambda s: [w for w in re.split(r'(?<=[,।?!])\s+', s) if w.strip()]
    at = {}
    for i, y in S:
        q = 0
        for jj, z in enumerate(y): at[f'{i}.{jj}'] = q; q += len(split(z))
        assert q == len(split(' '.join(y))), i
    return dict(concept='tips', turn=turn, start=0, script=[[i, ' '.join(y)] for i, y in S], scenes=SC, pay=[], at=at, strip=dict(label='Travel Tips', marks=MK))


def caption(t, j):
    return (f'⚠️ {j["screen"]}: {t["hi"]} 👇\n' + '\n'.join(f'{k + 1}. {x["screen"]}' for k, x in enumerate(j['items'])) +
            '\n\nये सारे नियम सरकारी website से लिए गए हैं। नियम बदल सकते हैं, इसलिए जाने से पहले official website पर एक बार check कर लेना।\n🔖 Save कर लो, trip के time बहुत काम आएगा।\n'
            '📩 पूरी Checklist PDF चाहिए? Follow करके कुछ भी Comment कर दो, मैं तुमको DM कर दूँगा!\n\n#TravelTips #IndianTravellers #TravelRules #TravelHacks #RahulBlogs')


COPY = ' (सरकार की CBIC Guide for International Travellers की copy)'          # the government's own guide, kept on a private site


def pdf(t, j, out):
    """One page: every tip with its line, and the official pages it comes from."""
    import pdf as pdfm
    E = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;')
    th = load(HERE + '/themes.json')[0]; W = os.path.dirname(out) + '/tp'; shutil.rmtree(W, ignore_errors=True); os.makedirs(W + '/fonts')
    shutil.copy(HERE + '/assets/fonts/Baloo2-Variable.ttf', W + '/fonts/')
    body = (f'<h2>{E(t["hi"])}</h2><p class="s">{E(t["en"])}</p><ol>' + ''.join(f'<li><b>{E(x["screen"])}</b><br>{E(x["say"])}</li>' for x in j['items']) + '</ol>'
            '<h3 class="m">Official Pages (नियम बदल सकते हैं, जाने से पहले एक बार check कर लेना)</h3><ul class="s">' + ''.join(f'<li>{E(u)}{COPY if "a2ztaxcorp" in u else ""}</li>' for u in j['sources'].values()) + '</ul>')
    x = f'<!doctype html><html lang="hi"><head><meta charset="utf-8"><style>{pdfm.CSS.replace("AA", th["a"]).replace("BB", th["b"])} ol li{{margin:0 0 10px}}</style></head><body><section class="p">{body}<div class="f"><span>Rahul Blogs · @rahulblogsyt</span></div></section></body></html>'
    open(W + '/i.html', 'w', encoding='utf-8').write(x)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel='chrome'); g = br.new_page(); g.goto('file:///' + (W + '/i.html').replace('\\', '/').lstrip('/')); g.evaluate('document.fonts.ready.then(()=>1)')
        g.pdf(path=out, prefer_css_page_size=True, print_background=True); br.close()
    return out
