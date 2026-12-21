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
    if not P: raise RuntimeError('no source page opened')
    return P


ASK = """You write a short Hindi reel for Indian travellers: "{en}" ({hi}). Use only facts that stand in the official pages below, the newest rules when pages differ.
Return JSON {{"items":[{{"key":"one key from KEYS","screen":"the rule on screen, English, max 26 characters (numbers allowed, e.g. 'Rs 25,000 max')","hi":"the tip's headline as spoken, Devanagari, 2 to 6 words",
"say":"one Hindi line, 8 to 20 words, the rule and what to do (numbers as Hindi words, e.g. पच्चीस हज़ार रुपये)","warn":true when breaking it brings a fine, seizure, a refusal or a lost trip,
"quote":"words from one page that state this rule, copied exactly, 6 to 35 words","src":"page letter"}}],
"hook":"one Hindi question of 4 to 10 words that makes a traveller stop scrolling, Devanagari","screen":"reel title, English or Hindi, max 24 characters",
"clips":["2 English search phrases for real stock videos that fit (e.g. 'airport passport check')"]}}
Rules: 4 to 6 items, each a different point, the most useful and surprising first. A number on screen must stand in its quote. Plain tips a traveller can act on, no history of the law.
Hindi lines: Devanagari only, natural spoken Hindi like a friend (तुम form: ले जाओ, देखो), English words people use (पासपोर्ट, कस्टम्स, फ़ॉर्म) in Devanagari letters, NO digits.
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
            if not 3 <= len(n) <= 28: e.append(f'{n}: screen max 26 characters')
            if not series.hindi(x.get('hi', ''), 2, 7) or not series.hindi(x.get('say', ''), 6, 22): e.append(f'{n}: hi 2-6 and say 8-20 Devanagari words, no digits')
        return '; '.join(e[:8])
    return c


def research(t):
    P = pages(t); print('  pages', {k: (x['site'], len(x['text'])) for k, x in P.items()})
    body = '\n\n'.join(f'=== PAGE {k} ({x["site"]}) ===\n{x["text"][:70000]}' for k, x in P.items())
    j = gemini(ASK.format(en=t['en'], hi=t['hi'], keys=' '.join(EMO)) + '\n\nPAGES:\n' + body, check=check(P), temp=.4, models=series.BIG)
    series.review(dict(name=t['en']), P, j['items']); j['items'] = [x for x in j['items'] if not x.get('drop')]
    if len(j['items']) < 3: raise RuntimeError('tips: too few left after the review')
    j['sources'] = {k: x['url'] for k, x in P.items()}; j['date'] = str(datetime.date.today()); j['slug'] = t['slug']
    return j


def clips(j, W):
    """One or two real stock videos for the opening and the end (Pixabay; the tips themselves are drawn scenes)."""
    C, cred = [], []
    for q in (j.get('clips') or [])[:2] + ['airport travel']:
        try: R = media.pix(q, True)
        except Exception: R = []
        for x in R[:3]:
            if any(c['url'] == x['url'] for c in cred): continue
            try: m = media.prepare(x, .5, .5, f'm{len(cred)}', W)
            except Exception as e: print('   media failed', str(e)[:80]); continue
            cred.append(dict(url=x['url'], n=m['id'], page=x['page'], by=x['by'], lic=x['lic'])); C.append(m); break
        if len(C) >= 2: break
    return dict(clips=C, credits=[[c['n'], c['page'], c['by'], c['lic']] for c in cred])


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
    C = m.get('clips', []); clip = lambda i: dict(k=C[i % len(C)]['kind'], id=C[i % len(C)]['id']) if C else toon(i)
    v = turn % 3
    sec('hook'); a = b(j['hook'])
    c = b(['ये गलती, बहुत लोग करते हैं।', 'ज़्यादातर लोगों को, ये पता ही नहीं।', 'ये नियम, जान लो पहले।'][v]); d = b(f'{N[n]} बातें, सरकारी नियम से।'); e = b('स्क्रीनशॉट ले लो!' if v != 1 else 'वीडियो सेव कर लो!')
    scene(a, clip(0), T(j['screen'], t['hi'] if len(t['hi']) <= 34 else ''), [card(c, 'ध्यान दो!', 'stamp', 120)], cover=1)
    scene(d, toon(1, 'e:' + EMO[I[0]['key']]), T(f'{n} ज़रूरी बातें'), [card(e, 'Save करो' + f'<div class="grn" style="font-size:.8em">काम आएगा</div>', 1, 84)], open=1)
    for k, x in enumerate(I):
        sec(f'i{k}'); a = b(x['hi'] + ','); d = b(x['say']); MK.append([a, f'{k + 1} / {n}'])
        scene(a, toon(k + 2, 'e:' + EMO[x['key']]), T(x['screen'], '', f'Tip {k + 1}'), [card(d, '⚠ ध्यान रहे', 'stamp', 84)] if x.get('warn') else [], wipe=int(k == 0))
    sec('sum'); a = b('पूरी लिस्ट, एक बार में।'); c = b('दोस्तों को भी भेजो!')
    scene(a, dict(k='table', n=0, rows=[[f'Tip {k + 1}', x['screen']] for k, x in enumerate(I)]), T('पूरी List'), [], wipe=1)
    sec('end'); a = b('पूरी चेकलिस्ट, पीडीएफ़ में चाहिए?'); c = b('मुझे फ़ॉलो करो,'); d = b('और कुछ भी कमेंट कर दो,'); e = b('मैं तुमको डीएम कर दूँगा!')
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
            '\n\nनियम सरकारी पन्नों से लिए हैं, जाने से पहले एक बार official site पर ज़रूर देख लेना।\n🔖 Save कर लो, trip के time काम आएगा।\n'
            '📩 पूरी Checklist PDF चाहिए? Follow करके कुछ भी Comment कर दो, मैं तुमको DM कर दूँगा!\n\n#TravelTips #IndianTravellers #TravelRules #TravelHacks #RahulBlogs')


def pdf(t, j, out):
    """One page: every tip with its line, and the official pages it comes from."""
    import pdf as pdfm
    E = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;')
    th = load(HERE + '/themes.json')[0]; W = os.path.dirname(out) + '/tp'; shutil.rmtree(W, ignore_errors=True); os.makedirs(W + '/fonts')
    shutil.copy(HERE + '/assets/fonts/Baloo2-Variable.ttf', W + '/fonts/')
    body = (f'<h2>{E(t["hi"])}</h2><p class="s">{E(t["en"])}</p><ol>' + ''.join(f'<li><b>{E(x["screen"])}</b><br>{E(x["say"])}</li>' for x in j['items']) + '</ol>'
            '<h3 class="m">Official पन्ने (नियम बदल सकते हैं, जाने से पहले देख लेना)</h3><ul class="s">' + ''.join(f'<li>{E(u)}</li>' for u in j['sources'].values()) + '</ul>')
    x = f'<!doctype html><html lang="hi"><head><meta charset="utf-8"><style>{pdfm.CSS.replace("AA", th["a"]).replace("BB", th["b"])} ol li{{margin:0 0 10px}}</style></head><body><section class="p">{body}<div class="f"><span>Rahul Blogs · @rahulblogsyt</span></div></section></body></html>'
    open(W + '/i.html', 'w', encoding='utf-8').write(x)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel='chrome'); g = br.new_page(); g.goto('file:///' + (W + '/i.html').replace('\\', '/').lstrip('/')); g.evaluate('document.fonts.ready.then(()=>1)')
        g.pdf(path=out, prefer_css_page_size=True, print_background=True); br.close()
    return out
