"""Series reels: after the main guide of a place come 2-3 short reels of the same place, in the same look (Rahul's rule 2026-12-20):
  choose = which part / which kind of trip to pick, pack = what to take and what not, apps = apps that help there.
Facts come only from web pages (Wikivoyage, the UK government's travel advice, the place pages of the main guide); every item carries
a quote that code finds in its page, and a second AI call reads every spoken line against the pages. Prices are never used here."""
import datetime, os, re, urllib.parse
from net import *
from hindi import N
import facts

KINDS = ['choose', 'pack', 'apps']
TITLE = dict(choose='कहाँ जाएँ', pack='Packing', apps='Apps')
EMO = dict(jeans='1f456', tshirt='1f455', shirt='1f455', shorts='1fa73', dress='1f457', swimsuit='1fa71', flipflops='1fa74', sandals='1fa74', shoes='1f45e', sneakers='1f45f',
           boots='1f97e', jacket='1f9e5', coat='1f9e5', scarf='1f9e3', gloves='1f9e4', socks='1f9e6', cap='1f9e2', hat='1f452', sunglasses='1f576', sunscreen='1f9f4', lotion='1f9f4',
           umbrella='2602', raincoat='1f302', medicine='1f48a', repellent='1f99f', powerbank='1f50b', adapter='1f50c', phone='1f4f1', camera='1f4f7', cash='1f4b5', card='1f4b3',
           passport='1f6c2', idcard='1faaa', vape='1f6ad', cigarette='1f6ac', alcohol='1f37e', backpack='1f392', suitcase='1f9f3', torch='1f526', handbag='1f45c', snacks='1f36a',
           jewellery='1f48d', laptop='1f4bb', water='1f4a7', bottle='1f6b0', soap='1f9fa', thermal='1fa72', tissue='1f9fb', goggles='1f97d', bucket='1f9fa',
           taxi='1f695', hotel='1f3e8', ticket='1f39f', train='1f686', bus='1f68c', chat='1f4ac', translate='1f310', map='1f5fa', food='1f35c', money='1f4b1', scooter='1f6f5',
           boat='26f4', plane='2708', sim='1f4f6', compass='1f9ed', beach='1f3d6', city='1f3d9', sea='1f30a', park='1f3de', temple='1f6d5', castle='1f3ef', yoga='1f9d8')
BIG = [m for m in MODELS if 'lite' not in m]               # the small models wrote weak lines and loose quotes (2026-12-21)
ABROAD = load(HERE + '/abroad.json', [])
STATE_VOY = {'himachal': 'Himachal Pradesh', 'kashmir': 'Jammu and Kashmir', 'west bengal': 'West Bengal', 'uttarakhand': 'Uttarakhand', 'sikkim': 'Sikkim', 'tamil nadu nilgiri': 'Tamil Nadu',
             'tamil nadu': 'Tamil Nadu', 'uttar pradesh': 'Uttar Pradesh', 'meghalaya': 'Meghalaya', 'ladakh': 'Ladakh', 'karnataka': 'Karnataka', 'kerala': 'Kerala', 'punjab': 'Punjab',
             'pondicherry': 'Puducherry', 'maharashtra': 'Maharashtra', 'ajanta ellora': 'Maharashtra', 'odisha': 'Odisha', 'odisha konark': 'Odisha', 'madhya pradesh': 'Madhya Pradesh',
             'arunachal': 'Arunachal Pradesh', 'araku andhra': 'Andhra Pradesh', 'telangana': 'Telangana', 'rajasthan': 'Rajasthan', 'goa': 'Goa'}
KEEP = re.compile(r'(?i)^(understand|climate|regions|cities|other destinations|get around|by ride|ride|taxi|by taxi|by bus|by train|by boat|connect|mobile|internet|respect|dress|clothing|stay safe|stay healthy|'
                  r'laws|electricity|buy|money|eat|drink|sleep|see|do|safety|local laws|entry requirements|health|weather|natural disasters|smoking|e-cigarette|.*law.*|.*dress.*|.*apps?.*)')


def place(slug):
    """A country of the hand-made guides, or one of the Indian places of the maker."""
    a = next((x for x in ABROAD if x['slug'] == slug), None)
    if a: return dict(a, abroad=True)
    t = next((x for x in load(HERE + '/topics.json') if x['slug'] == slug), None)
    if not t: raise RuntimeError('unknown place ' + slug)
    return dict(t, abroad=False, country='India', state=STATE_VOY.get(t['region'], ''))


def voy(title, site='wikivoyage'):
    """Wikivoyage/Wikipedia page as text, cut to the sections a traveller needs (the whole India page is too long)."""
    x = get('https://en.' + site + '.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', prop='extracts', explaintext=1, format='json', redirects=1, titles=title)), BOT)
    try: s = ' '.join(v.get('extract', '') for v in json.loads(x)['query']['pages'].values())
    except Exception: return ''
    if len(s) < 60000: return re.sub(r'\s+', ' ', s)
    out, keep = [], True
    for part in re.split(r'\n(={2,4} [^=\n]+ ={2,4})\n', s):
        m = re.match(r'={2,4} ([^=]+) ={2,4}$', part)
        if m: keep = bool(KEEP.match(m[1].strip())); out.append(part) if keep else None
        elif keep: out.append(part)
    return re.sub(r'\s+', ' ', ' '.join(out))[:70000]


def fcdo(slug):
    x = get('https://www.gov.uk/api/content/foreign-travel-advice/' + slug, BOT)
    try: return text(' '.join(p.get('title', '') + ': ' + p.get('body', '') for p in json.loads(x)['details'].get('parts', [])))
    except Exception: return ''


def pages(p, kind):
    """Letter -> {url, text, site}. Two different websites at least, else the reel is not made."""
    P = {}
    def add(k, site, url, t):
        if len(t) > 2500: P[k] = dict(url=url, site=site, text=t[:70000], n=facts.norm(t[:70000]))
    if p['abroad']:
        for i, v in enumerate(p['voy']): add('VW'[i], 'wikivoyage', 'https://en.wikivoyage.org/wiki/' + v.replace(' ', '_'), voy(v))
        add('U', 'gov.uk', 'https://www.gov.uk/foreign-travel-advice/' + p['fcdo'], fcdo(p['fcdo']))
        add('P', 'wikipedia', 'https://en.wikipedia.org/wiki/' + p['voy'][0].replace(' ', '_'), voy(p['voy'][0], 'wikipedia')[:40000])
    else:
        add('V', 'wikivoyage', 'https://en.wikivoyage.org/wiki/' + p['voy'].replace(' ', '_'), voy(p['voy']))
        if p['state']: add('S', 'wikivoyage', 'https://en.wikivoyage.org/wiki/' + p['state'].replace(' ', '_'), voy(p['state']))
        if kind != 'choose': add('I', 'wikivoyage', 'https://en.wikivoyage.org/wiki/India', voy('India'))
        if kind != 'apps':
            for k, x in facts.pages(p).items():
                if k in 'ABCFG': add(k, facts.SITE[k], x['url'], x['text'])
    if len({x['site'] for x in P.values()}) < 2: raise RuntimeError(f'{kind}: fewer than 2 websites opened')
    return P


NEED = dict(umbrella='rain|monsoon|wet|shower|storm', raincoat='rain|monsoon|wet|shower|storm', sunscreen='sun|uv|burn', lotion='sun|skin|dry', repellent='mosquito|insect|dengue|malaria|repellent',
            adapter='plug|socket|outlet|adapter|volt', vape='vape|e-cig|vapor|vapour', cigarette='smok|cigar|tobacco', alcohol='alcohol|drink|liquor|beer', jacket='cold|warm|hot|tropical|humid|winter|jacket|chill|temperat',
            coat='cold|warm|hot|winter|coat', thermal='cold|winter|snow|freez|altitude', gloves='cold|winter|snow|freez', scarf='cold|winter|cover|wind', shorts='shorts|dress|cover|knee|cloth|modest|hot|humid',
            jeans='hot|humid|tropical|jeans|cloth|dress|cool', tshirt='hot|humid|cloth|dress|cotton|shirt', shirt='hot|humid|cloth|dress|cotton|shirt|cover', dress='dress|cloth|cover|modest|skirt', swimsuit='beach|swim|sea|snorkel',
            flipflops='shoe|footwear|feet|sandal|barefoot|remove|beach', sandals='shoe|footwear|feet|sandal|remove|beach', shoes='shoe|walk|footwear|trek|hik', sneakers='shoe|walk|trek|hik', boots='shoe|walk|trek|hik|snow|boot',
            cash='cash|money|atm|card|currency', card='card|atm|cash|pay', medicine='medic|pharma|drug|health|doctor|prescription', passport='passport|visa|id|document', idcard='id|identity|aadhaar|document|passport',
            water='water|drink|hydrat|bottle', bottle='water|drink|bottle', hat='sun|hot|heat|hat|cap', cap='sun|hot|heat|cap|hat', sunglasses='sun|glare|bright|uv', jewellery='jewel|gold|valuable|theft|thief')
DEV, LAT, DIG = re.compile(r'[\u0900-\u097f]'), re.compile(r'[A-Za-z]'), re.compile(r'[0-9०-९]')
quoted = lambda P, q: bool(q and q.get('quote') and q.get('src') in P and len(facts.norm(q['quote'])) > 8 and facts.norm(q['quote']) in P[q['src']]['n'])
hindi = lambda s, lo=3, hi=18: bool(s) and bool(DEV.search(s)) and not LAT.search(s) and not DIG.search(s) and lo <= len(s.split()) <= hi
COMMON = """Hindi lines: Devanagari only, natural spoken Hindi like a friend (तुम form: ले जाओ, देखो), commas where one breathes, English words people use (पावर बैंक, ऐप, टैक्सी) in Devanagari letters.
NO digits, NO prices, NO number words, no claims the pages do not support. "screen" fields: Latin letters for English words and names, max the given length, no digits."""
ASK = dict(
 pack="""You write a packing reel for Indian travellers going to {name}{where}. Use only facts that stand in the pages below (weather, dress rules at temples, laws, plugs, mosquitoes, what is cheap there...).
Return JSON {{"items":[{{"key":"one key from KEYS","screen":"thing in English, max 16 characters","hi":"just the name of the thing as an Indian says it, Devanagari, 1 to 3 words (वेप, सनस्क्रीन, जींस)","verdict":"pack" or "skip","say":"why, one Hindi line, 6 to 14 words","why":"the same reason for the screen, max 26 characters, Hindi in Devanagari or simple English","quote":"words from a page that support the reason, copied exactly, 5 to 25 words","src":"letter"}}],
"surprise":index of the item that will surprise Indian viewers most (a law, a fine, a rule)}}
Rules: 8 to 10 items, at least 3 "skip" and at least 4 "pack". Every item needs its own quote that itself names the thing or the exact reason (rain for an umbrella, a law for a vape, a dress rule for shorts); at most 2 items may have "quote":null, and only for plain common sense that says nothing about {name}. Items must fit {name} (its weather, rules and laws), not a generic list. Never two items with the same key.
KEYS: {keys}
"skip" only when the thing is illegal, banned or useless for the WHOLE trip. A thing that is only wrong in one place (shorts in a temple) is never "skip": give what to take for that place instead (full clothes, pack).
""" + COMMON,
 apps="""You write a reel "apps to install before going to {name}" for Indian travellers{where}. Use only apps that the pages below name.
Return JSON {{"items":[{{"key":"one key from KEYS","use":"what it is for, English, max 14 characters","use_hi":"the same in Devanagari, 1 to 3 words","names":["app names exactly as written in the page"],"names_hi":"the names as spoken, Devanagari","say":"one Hindi line, 7 to 15 words, why it helps there","quote":"words from a page that name the app(s) and what they do, copied exactly, 5 to 30 words","src":"letter"}}]}}
Rules: 4 to 7 items, each a different use (taxi, hotel, trains, buses, chat, translate, maps, food, tickets...). Only real phone apps or booking apps, never a government office, website-only service or weather office. "use_hi" is the plain everyday Hindi word (टैक्सी, ट्रेन टिकट, होटल, चैट, खाना). Every app name must stand in its quote; the quote max 30 words. Prefer the apps that the pages call main or most popular. No app twice.
KEYS: {keys}
""" + COMMON,
 choose="""You write a reel "where to go in {name}: {how}" for Indian travellers. Use only facts in the pages below.
Return JSON {{"a":OPTION,"b":OPTION,"clips":["4 English search phrases for beautiful videos of {name}"]}} where OPTION = {{"screen":"{what}, English, max 22 characters","hi":"the same as spoken, Devanagari","for_screen":"who it suits, max 24 characters, English or Hindi","for_hi":"who it suits, a Hindi phrase of 4 to 10 words that fits after 'अगर तुम्हें' and before 'पसंद है'","key":"one key from KEYS","points":[{{"en":"name of a real sight or activity exactly as in the pages","screen":"max 20 characters","say":"one Hindi line, 6 to 12 words, what one sees or does","quote":"copied exactly from a page, 5 to 25 words","src":"letter","media":["2 English search phrases for a photo of exactly this"]}}]}}
Rules: 3 points per option, all different, each with its own quote. The two options must really differ (other places or another kind of trip), so the viewer can choose. {extra}
KEYS: {keys}
""" + COMMON)


def check(kind, P):
    def c(j):
        e = []
        if kind == 'choose':
            for o in ('a', 'b'):
                x = j.get(o) or {}; pts = x.get('points') or []
                if len(pts) != 3: e.append(f'{o}: exactly 3 points')
                if not hindi(x.get('hi', ''), 1, 6) or not hindi(x.get('for_hi', ''), 3, 12): e.append(f'{o}: hi and for_hi must be Devanagari without digits')
                if not 2 <= len(x.get('screen', '')) <= 24 or len(x.get('for_screen', '')) > 26 or DIG.search(x.get('screen', '')): e.append(f'{o}: screen max 22, for_screen max 24 characters, no digits')
                if x.get('key') not in EMO: e.append(f'{o}: key must be one of KEYS')
                for q in pts:
                    if not quoted(P, q): e.append(f'{o}: quote of {q.get("en")} is not in page {q.get("src")}, copy it exactly')
                    if not hindi(q.get('say', ''), 4, 14): e.append(f'{o}: say of {q.get("en")} must be Devanagari, 4-14 words')
                    if not 2 <= len(q.get('screen', '')) <= 22: e.append(f'{o}: point screen max 20')
            if facts.norm(str((j.get('a') or {}).get('screen'))) == facts.norm(str((j.get('b') or {}).get('screen'))): e.append('a and b must differ')
            return '; '.join(e[:8])
        I = j.get('items') or []
        lo, hi = (8, 10) if kind == 'pack' else (4, 7)
        if not lo <= len(I) <= hi: return f'{lo} to {hi} items'
        if len({x.get('key') for x in I}) < len(I): e.append('no key twice')
        if kind == 'pack':
            v = [x.get('verdict') for x in I]
            if v.count('skip') < 3 or v.count('pack') < 4: e.append('at least 3 skip and 4 pack')
            if sum(1 for x in I if not x.get('quote')) > 2: e.append('at most 2 items without a quote')
        for x in I:
            n = x.get('screen') or x.get('use') or '?'
            if x.get('key') not in EMO: e.append(f'{n}: key must be one of KEYS')
            if (x.get('quote') or kind == 'apps') and not quoted(P, x): e.append(f'{n}: its quote is not in page {x.get("src")}, copy it exactly')
            elif x.get('quote') and kind == 'pack' and not re.search(NEED.get(x.get('key'), re.escape(str(x.get('screen', '')).split()[0].lower()[:5]) if x.get('screen') else 'x^'), x['quote'].lower()): e.append(f'{n}: the quote does not talk about this thing or its reason, find a quote that does')
            if x.get('quote') and len(x['quote'].split()) > 40: e.append(f'{n}: quote max 30 words')
            if not hindi(x.get('say', ''), 4, 17): e.append(f'{n}: say must be Devanagari, no digits, 6-15 words')
            if kind == 'pack':
                if x.get('verdict') not in ('pack', 'skip'): e.append(f'{n}: verdict pack or skip')
                if not hindi(x.get('hi', ''), 1, 4) or not 2 <= len(x.get('screen', '')) <= 17 or not 2 <= len(x.get('why', '')) <= 28 or DIG.search(x.get('why', '')): e.append(f'{n}: hi 1-3 Devanagari words, screen max 16, why max 26, no digits')
            else:
                ns = x.get('names') or []
                if not ns or any(a.lower() not in (x.get('quote') or '').lower() for a in ns): e.append(f'{n}: every app name must stand in the quote')
                if not hindi(x.get('names_hi', ''), 1, 8) or not hindi(x.get('use_hi', ''), 1, 4) or len(x.get('use', '')) > 15: e.append(f'{n}: names_hi and use_hi Devanagari, use max 14')
        return '; '.join(e[:8])
    return c


REVIEW = """Check these Hindi lines of a travel reel about {name} against the pages. For each number say if a page supports it, if it is safe and correct advice, and if the Hindi is natural spoken Hindi (तुम form, correct grammar).
Return JSON {{"lines":[{{"i":0,"ok":true,"why":"","better":"a corrected line in Devanagari, same length, only when ok is false"}}]}} with every number once. ok is false for a real mistake: the line or its quote does not support the advice, wrong or unsafe advice, bad Hindi.
LINES:
{lines}

PAGES:
{pages}"""


def review(p, P, L):
    """L = list of dicts with a 'say' line. A line that is still wrong after two rounds is dropped (its item is removed)."""
    body = '\n\n'.join(f'=== PAGE {k} ({x["site"]}) ===\n{x["text"][:40000]}' for k, x in P.items())
    for r in range(2):
        a = gemini(REVIEW.format(name=p['name'], lines='\n'.join(f'{i}. {o.get("screen") or o.get("use") or o.get("en")}: {o["say"]}   [quote given: {o.get("quote") or "none"}]' for i, o in enumerate(L)), pages=body), temp=.2,
                   check=lambda x: '' if {q.get('i') for q in x.get('lines', [])} >= set(range(len(L))) else 'every line number once')
        bad = [q for q in a['lines'] if not q.get('ok') and q['i'] < len(L)]
        for q in bad:
            b = q.get('better') or ''; print('   review:', q['i'], q.get('why', '')[:120])
            if hindi(b, 4, 17): L[q['i']]['say'] = b
            else: L[q['i']]['drop'] = True
        if not bad: return
    for q in bad: L[q['i']]['drop'] = True


def research(p, kind):
    P = pages(p, kind); print('  pages', {k: (x['site'], len(x['text'])) for k, x in P.items()})
    where = f' ({p["country"]})' if not p['abroad'] else ''
    if kind == 'choose':
        how = 'which part to pick' if p['abroad'] else 'which kind of trip to pick'
        what = 'a region or pair of cities, e.g. "Bangkok + Pattaya"' if p['abroad'] else 'a kind of trip, e.g. "Nature + Views" or "Adventure"'
        extra = ('Options are the two most popular holiday bases that Indian tourists compare (a city pair like "Bangkok + Pattaya" against a beach/island pair), and the points are sights or activities inside that base, not far away cities.' if p['abroad'] else
                 f'Both options are trips in and around {p["name"]} itself: group its real sights by taste (nature and views / adventure / temples and history / food and markets ...).')
        prompt = ASK['choose'].format(name=p['name'], how=how, what=what, extra=extra, keys=' '.join(EMO))
    else: prompt = ASK[kind].format(name=p['name'], where=where, keys=' '.join(EMO))
    body = '\n\n'.join(f'=== PAGE {k} ({x["site"]}) ===\n{x["text"][:60000]}' for k, x in P.items())
    j = gemini(prompt + '\n\nPAGES:\n' + body, check=check(kind, P), temp=.5, models=BIG)
    if kind == 'choose':
        L = j['a']['points'] + j['b']['points']; review(p, P, L)
        for o in 'ab': j[o]['points'] = [q for q in j[o]['points'] if not q.get('drop')]
        if min(len(j['a']['points']), len(j['b']['points'])) < 2: raise RuntimeError('choose: too few points left after the review')
    else:
        review(p, P, j['items']); j['items'] = [x for x in j['items'] if not x.get('drop')]
        if kind == 'pack' and (sum(x['verdict'] == 'skip' for x in j['items']) < 2 or len(j['items']) < 6): raise RuntimeError('pack: too few items left after the review')
        if kind == 'apps' and len(j['items']) < 3: raise RuntimeError('apps: too few items left after the review')
    j['sources'] = {k: x['url'] for k, x in P.items()}; j['kind'] = kind; j['date'] = str(datetime.date.today())
    return j


# ------------------------------------------------------------------ script + scenes (same scene format as plan.py)
def plan(p, kind, j, turn, media):
    hi, en = p['hi'], p['name']; S, SC, MK = [], [], []
    side = [620]

    def sec(i): S.append([i, []]); side[0] = 650 - side[0]
    def b(x):
        x = x.strip(); x = x if re.search(r'[,।?!]$', x) else x.rstrip('.') + '।'          # every beat ends where the voice pauses
        S[-1][1].append(x); return [S[-1][0], len(S[-1][1]) - 1]
    def scene(at, bg, title=None, cards=(), **k):
        s = dict(at=at, bg=bg, x=side[0], titles=[dict(at=at, **title)] if title else [], cards=list(cards), **k); side[0] = 650 - side[0]; SC.append(s); return s
    def card(at, h, st=0, size=76): return dict(at=at, h=h, st=st, size=size)
    T = lambda a, b='', badge='': dict(a=a, b=b, badge=badge)
    toon = lambda n, art='': dict(k='toon', n=n, art=art)
    clips = media.get('clips', []); clip = lambda i: dict(k=clips[i % len(clips)]['kind'], id=clips[i % len(clips)]['id']) if clips else toon(i)
    grn = lambda x, s=1: f'<div class="grn" style="font-size:{s}em">{x}</div>'
    v = turn % 3; lab = f'{en} {TITLE[kind]}' if kind != 'choose' else f'{en}: कहाँ जाएँ?'

    if kind == 'pack':
        I = j['items']; n = len(I); s0 = I[j.get('surprise', 0) if 0 <= j.get('surprise', 0) < n else 0]
        sec('hook')
        if v == 0: a = b(f'{hi} जाने से पहले, बैग पैक कर रहे हो?'); c = b('रुको!'); d = b('ये गलती मत करना।'); e = b(f'{N[n]} चीज़ें, ले जाओ या छोड़ दो, चलो देखते हैं।')
        elif v == 1: a = b(f'{hi} का बैग, ऐसे पैक करो।'); c = b('आधी चीज़ें तो, लोग फ़ालतू ले जाते हैं!'); d = b('और एक गलती, भारी पड़ सकती है।'); e = b(f'{N[n]} चीज़ें, एक एक करके देखो।')
        else: a = b(f'{hi} जा रहे हो?'); c = b(f'तो {s0["hi"]}, ध्यान से!'); d = b('और भी कुछ चीज़ें हैं, जो बैग में नहीं होनी चाहिए।'); e = b(f'{N[n]} चीज़ें, चलो जल्दी से देखते हैं।')
        scene(a, clip(0), T(f'{en} Packing', 'क्या ले जाएँ, क्या नहीं'), [card(c, 'रुको!' if v == 0 else 'ध्यान रहे!', 'stamp', 130)], cover=1)
        scene(d, toon(1, 'e:1f9f3'), T('Pack या Skip?'), [card(e, f'{n} चीज़ें' + grn('हाँ या ना'), 1, 84)], open=1)
        for k, x in enumerate(I):
            sec(f'i{k}'); a = b(f'{x["hi"]}?'); c = b('ले जाओ!' if x['verdict'] == 'pack' else 'मत ले जाओ!'); d = b(x['say']); MK.append([a, f'{k + 1} / {n}'])
            ok = x['verdict'] == 'pack'
            scene(a, toon(k + 2, 'e:' + EMO[x['key']]), T(x['screen']), [card(c, '✓ ले जाओ' if ok else '✗ मत ले जाओ', 'stamp', 88), card(d, x['why'], 1, 64)], wipe=int(k == 0), verdict='pack' if ok else 'skip')
        sec('sum'); a = b('तो ये रही पूरी लिस्ट।'); c = b('स्क्रीनशॉट ले लो!')
        scene(a, dict(k='two', n=0, heads=['✓ ले जाओ', '✗ मत ले जाओ'], cols=[[x['screen'] for x in I if x['verdict'] == 'pack'], [x['screen'] for x in I if x['verdict'] == 'skip']]), T('पूरी List'), [], wipe=1)
    elif kind == 'apps':
        I = j['items']; n = len(I)
        sec('hook')
        if v == 0: a = b(f'{hi} जाने से पहले, फ़ोन में ये {N[n]} ऐप डाल लो।'); c = b('वहाँ बहुत काम आएँगे।'); d = b('टाइम भी बचेगा, और पैसे भी!')
        elif v == 1: a = b(f'{hi} में, ये ऐप नहीं हैं, तो परेशान हो जाओगे।'); c = b(f'{N[n]} ऐप,'); d = b('जो वहाँ हर कोई इस्तेमाल करता है।')
        else: a = b(f'{hi} ट्रिप का सबसे बड़ा जुगाड़?'); c = b('सही ऐप!'); d = b(f'ये {N[n]} ऐप, फ़ोन में पहले से रखो।')
        scene(a, clip(0), T(f'{en} जाने से पहले', f'ये {n} Apps डाल लो'), [card(c, 'काम की Apps', 'stamp', 110)], cover=1)
        for k, x in enumerate(I):
            sec(f'i{k}'); a = b(f'{x["use_hi"]} के लिए,'); c = b(f'{x["names_hi"]}।'); d = b(x['say']); MK.append([a, f'{k + 1} / {n}'])
            scene(a, toon(k + 1, 'p:' + EMO[x['key']] + ':' + ' + '.join(x['names'][:2])), T(x['use']), [], wipe=int(k == 0))
        sec('sum'); a = b('पूरी लिस्ट, ये रही।'); c = b('स्क्रीनशॉट ले लो!')
        scene(a, dict(k='table', n=0, rows=[[x['use'], ' / '.join(x['names'][:2])] for x in I]), T('सारी Apps'), [], wipe=1)
    else:
        A, B = j['a'], j['b']
        sec('hook'); a = b(f'{hi} जा रहे हो, पर कहाँ?' if p['abroad'] else f'{hi} में, क्या करें?'); c = b(f'{A["hi"]}, या {B["hi"]}?'); d = b('बहुत लोग, यहीं उलझ जाते हैं।'); e = b('चलो, आज ये फ़ैसला आसान करते हैं।')
        scene(a, clip(0), T(f'{en}: कहाँ जाएँ?' if p['abroad'] else f'{en}: क्या करें?'), [card(c, A['screen'] + '<div style="font-size:.7em">या</div>' + B['screen'], 1, 70)], cover=1)
        for o, O in (('a', A), ('b', B)):
            sec(o); a = b(f'अगर तुम्हें {O["for_hi"]} पसंद है,'); c = b(f'तो {O["hi"]}, तुम्हारे लिए है।'); MK.append([a, 'Option 1' if o == 'a' else 'Option 2'])
            scene(a, toon(2 if o == 'a' else 4, 'e:' + EMO[O['key']]), T(O['screen'], O['for_screen'], 'Option 1' if o == 'a' else 'Option 2'), [], wipe=1)
            for q in O['points']:
                d = b(q['say']); m = q.get('pic'); scene(d, dict(k=m['kind'], id=m['id']) if m else dict(k='photo', id=clips[len(SC) % len(clips)]['id'] + '_s', art='pin') if clips else toon(len(SC), 'pin'), T(q['screen'], O['screen']), [])
        sec('sum'); a = b('तो फ़ैसला तुम्हारा।'); c = b('टाइम है, तो दोनों करो!')
        scene(a, dict(k='two', n=3, heads=[A['screen'], B['screen']], cols=[[A['for_screen']] + [q['screen'] for q in A['points']], [B['for_screen']] + [q['screen'] for q in B['points']]]), T('तुम कौन से हो?'), [], wipe=1)
    sec('end'); x = [('जिसके साथ जाना है!', 'जिसके साथ जाना है'), ('जो हर बार प्लान कैंसिल करता है!', 'जो प्लान Cancel करता है'), ('जिसे घूमना सबसे ज़्यादा पसंद है!', 'जिसे घूमना पसंद है')][v]
    a = b('वीडियो सेव कर लो,'); c = b(f'और उसको भेजो, {x[0]}'); scene(a, clip(1), T('Video Save कर लो'), [card(c, 'उसको भेजो' + f'<div>{x[1]}</div>', 0, 64)], wipe=1, open=1)
    a = b(f'{hi} की पूरी आइटिनरेरी चाहिए?'); c = b('मुझे फ़ॉलो करो,'); d = b('और कुछ भी कमेंट कर दो,'); e = b('मैं तुमको डीएम कर दूँगा!')
    scene(a, toon(1), T('पूरी Itinerary चाहिए?'), [card(c, '1. Follow करो', 1, 104), card(d, '2. कुछ भी Comment करो', 0, 76), card(e, 'PDF आपके DM में!', 'stamp', 92)], open=1)
    split = lambda t: [w for w in re.split(r'(?<=[,।?!])\s+', t) if w.strip()]
    at = {}
    for i, y in S:
        k = 0
        for jj, z in enumerate(y): at[f'{i}.{jj}'] = k; k += len(split(z))
        assert k == len(split(' '.join(y))), i
    return dict(concept=kind, turn=turn, start=0, script=[[i, ' '.join(y)] for i, y in S], scenes=SC, pay=[], at=at, strip=dict(label=lab, marks=MK))


def caption(p, kind, j):
    tag = re.sub(r'[^A-Za-z]', '', p['name'])
    head = dict(pack=f'🧳 {p["name"]} जा रहे हो? Bag में क्या रखें, क्या नहीं: पूरी list 👇', apps=f'📱 {p["name"]} जाने से पहले phone में ये apps डाल लो 👇',
                choose=f'🤔 {p["name"]}: {j["a"]["screen"]} या {j["b"]["screen"]}? अपने हिसाब से चुनो 👇' if kind == 'choose' else '')[kind]
    body = dict(pack=lambda: '✅ ' + ', '.join(x['screen'] for x in j['items'] if x['verdict'] == 'pack') + '\n❌ ' + ', '.join(x['screen'] for x in j['items'] if x['verdict'] == 'skip'),
                apps=lambda: '\n'.join(f'• {x["use"]}: {", ".join(x["names"])}' for x in j['items']),
                choose=lambda: f'• {j["a"]["screen"]}: {j["a"]["for_screen"]}\n• {j["b"]["screen"]}: {j["b"]["for_screen"]}')[kind]()
    tags = [tag, tag + 'Trip', dict(pack='PackingTips', apps='TravelApps', choose='TravelTips')[kind], 'TravelGuide', 'RahulBlogs']
    return f'{head}\n{body}\n\n🔖 Save कर लो, trip के time काम आएगा।\n📩 पूरी Itinerary PDF चाहिए? Follow करके कुछ भी Comment कर दो, मैं तुमको DM कर दूँगा!\n\n' + ' '.join('#' + x for x in tags)


# ------------------------------------------------------------------ PDF pages for the place's itinerary
def pdf_pages(p, D):
    """Extra pages (packing list, apps, which part) in the look of the itinerary; D = {kind: research} of the reels made so far."""
    E = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;'); P = []
    if 'pack' in D:
        I = D['pack']['items']; li = lambda ok: ''.join(f'<li><b>{E(x["screen"])}</b>: {E(x["say"])}</li>' for x in I if (x['verdict'] == 'pack') == ok)
        P.append(f'<h2>Packing list: {E(p["name"])}</h2><div class="box y"><h3>✓ ले जाओ</h3><ul>{li(True)}</ul></div><div class="box r m"><h3>✗ मत ले जाओ</h3><ul>{li(False)}</ul></div>'
                 '<p class="s">ये list Wikivoyage और UK सरकार की travel advice जैसी websites से बनी है। जाने से पहले नियम एक बार ज़रूर देख लेना।</p>')
    if 'apps' in D or 'choose' in D:
        h = ''
        if 'apps' in D: h += '<h2>काम की Apps</h2><table><tr><th>किसलिए</th><th>App</th></tr>' + ''.join(f'<tr><td>{E(x["use"])}<div class="s">{E(x["say"])}</div></td><td>{E(" / ".join(x["names"]))}</td></tr>' for x in D['apps']['items']) + '</table>'
        if 'choose' in D:
            c = D['choose']; h += '<h2 class="m">कहाँ जाएँ?</h2><div class="grid">' + ''.join(f'<div class="box"><h3>{E(o["screen"])}</h3><b>{E(o["for_screen"])}</b><ul>' + ''.join(f'<li><b>{E(q["screen"])}</b>: {E(q["say"])}</li>' for q in o['points']) + '</ul></div>' for o in (c['a'], c['b'])) + '</div>'
        P.append(h)
    return P
