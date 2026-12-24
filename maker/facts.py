"""Collects one place's facts. Prices are read by code straight from the price pages (never by the AI) and compared between sites.
The AI only picks sights, food and tips out of the pages, and every pick must carry a quote that really stands in the page."""
import datetime, re, statistics as st, urllib.parse
from net import *
from hindi import MEN
from coords import AIR, KM
from rail import rail

CITY = {'DEL': ('Delhi', 'दिल्ली', 77.10, 28.56), 'BLR': ('Bengaluru', 'बेंगलुरु', 77.70, 13.20), 'BOM': ('Mumbai', 'मुंबई', 72.87, 19.09), 'HYD': ('Hyderabad', 'हैदराबाद', 78.43, 17.24),
        'MAA': ('Chennai', 'चेन्नई', 80.17, 12.99), 'CCU': ('Kolkata', 'कोलकाता', 88.45, 22.65), 'AMD': ('Ahmedabad', 'अहमदाबाद', 72.63, 23.07), 'PNQ': ('Pune', 'पुणे', 73.92, 18.58), 'COK': ('Kochi', 'कोच्चि', 76.40, 10.15)}
num = lambda s: int(s.replace(',', ''))
r500 = lambda v, up=False: int(-(-v // 500) * 500 if up else v // 500 * 500)


def flights(iata, mom=None):
    """Cheapest and typical return fare from each big city, from Kayak; the Momondo page of the same route must roughly agree."""
    R = []
    for c in CITY:
        if c == iata: continue
        x = text(get(f'https://www.kayak.co.in/flight-routes/x-{c}/y-{iata}', tries=2))
        m = re.search(r'Cheapest return flight ₹ ?([\d,]+) Typical prices: ₹ ?([\d,]+) ?- ?₹ ?([\d,]+)', x)
        if not m: continue
        low, a, b = map(num, m.groups())
        if not (1500 < low < 150000 and a <= b): continue
        R.append(dict(code=c, city=CITY[c][0], hi=CITY[c][1], low=low, lo=min(low, a), top=max(low, b)))
    R.sort(key=lambda r: (r['low'] + r['lo']) / 2)
    ok = []
    for i, r in enumerate(R):                                    # second source for the cities that will be named, and for Delhi and Bengaluru (every trip starts there)
        if i > 2 and r['code'] not in ('DEL', 'BLR'): continue
        y = text(get(f'https://www.momondo.in/flights/{r["city"].lower().replace("bengaluru", "bangalore")}/{mom or MOM.get(iata, "x")}', tries=1)) if mom or iata in MOM else ''
        z = sorted(num(q) for q in re.findall(r'₹ ?([\d,]{5,7})', y)); z = [q for q in z if q > 1500]
        r['second'] = 'momondo' if any(r['lo'] * .75 <= q <= r['top'] * 1.25 for q in z) else ''
        ok.append(r)
    return R


MOM = {'COK': 'kochi', 'KUU': 'kullu', 'GOI': 'goa', 'JAI': 'jaipur', 'SXR': 'srinagar', 'IXB': 'bagdogra', 'UDR': 'udaipur', 'DED': 'dehra-dun', 'CJB': 'coimbatore', 'VNS': 'varanasi', 'GAU': 'guwahati', 'IXL': 'leh',
       'IXE': 'mangalore', 'IXC': 'chandigarh', 'JSA': 'jaisalmer', 'CCJ': 'kozhikode', 'IXM': 'madurai', 'ATQ': 'amritsar', 'MAA': 'chennai', 'PNQ': 'pune', 'BBI': 'bhubaneshwar', 'DHM': 'dharamsala', 'JDH': 'jodhpur',
       'TRV': 'thiruvananthapuram', 'HJR': 'khajuraho', 'BHO': 'bhopal', 'IXU': 'aurangabad', 'PGH': 'pantnagar', 'HBX': 'hubli', 'VTZ': 'visakhapatnam', 'HYD': 'hyderabad', 'MYQ': 'mysore', 'AGR': 'agra'}


def usd():
    """Rupees for one US dollar today (two free rate pages must agree)."""
    a = json.loads(get('https://open.er-api.com/v6/latest/USD', BOT, tries=2) or '{}').get('rates', {}).get('INR')
    b = json.loads(get('https://api.frankfurter.dev/v1/latest?from=USD&to=INR', BOT, tries=2) or '{}').get('rates', {}).get('INR')
    if not a or not b or abs(a - b) / a > .03: raise RuntimeError(f'dollar rate not confirmed: {a} {b}')
    return (a + b) / 2


def byt(slug, abroad=False):
    """Traveller averages per person per day: room share, local transport, food, tickets (budget and mid-range). Abroad: the dollar figures in rupees."""
    for s, w in ((slug, 'place'),) + ((('india', 'India average'),) if not abroad else ()):
        x = text(get('https://www.budgetyourtrip.com/' + s, tries=2) or next((h for h in (time.sleep(8 * i) or get('https://www.budgetyourtrip.com/' + s, tries=1) for i in range(1, 5)) if h), None))
        if not abroad and not re.search(r'\(₨|₨', x): continue
        o = {}; k_ = usd() if abroad else 1
        for k, n in (('room', 'Accommodation'), ('local', 'Local Transportation'), ('food', 'Food'), ('fun', 'Entertainment')):
            if abroad:
                m = re.search(n + r' \d? ?(?:For 1 person in double occupancy )?\$ ([\d.,]+) \( [^\d()]{0,8}[\d.,]+ \) \$ ([\d.,]+) \(', x)
                if m: o[k] = [int(float(m[1].replace(',', '')) * k_), int(float(m[2].replace(',', '')) * k_)]
            else:
                m = re.search(n + r' \d? ?(?:For 1 person in double occupancy )?\$ [\d.,]+ \( ₨ ([\d,]+) \) \$ [\d.,]+ \( ₨ ([\d,]+) \)', x)
                if m: o[k] = [num(m[1]), num(m[2])]
        if len(o) == 4: return dict(o, scope=w, url='https://www.budgetyourtrip.com/' + s)
    return None


def hotels(slug):
    x = text(get('https://www.momondo.in/hotels/' + slug, tries=2)); i = x.find('cheap hotels in'); j = x.find('Get the best value', i)
    p = [num(q) for q in re.findall(r'₹ ?([\d,]+) View Deal', x[i:j] if i > 0 and j > i else '')]
    q = [num(z) for z in re.findall(r'₹ ?([\d,]{3,7})', x)]; q = sorted(z for z in q if 300 < z < 40000)
    return dict(cheap=int(st.median(p)) if p else None, quart=int(q[len(q) // 4]) if len(q) > 12 else None, url='https://www.momondo.in/hotels/' + slug)


def pages(t):
    """Text of every page about the place. Letter = source."""
    P = {}; sl = t['slug']; ab = t.get('country', 'India') != 'India'
    w = lambda site, title: 'https://en.' + site + '.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', prop='extracts', explaintext=1, format='json', redirects=1, titles=title))
    for k, u, h in (('A', 'https://www.trawell.in/' + t['trawell'], BROWSER), ('B', f"https://www.trawell.in/{t['trawell']}/places-to-visit-things-to-do", BROWSER),
                    ('C', f'https://www.holidify.com/places/{sl}/sightseeing-and-things-to-do.html', BROWSER), ('D', w('wikivoyage', t['voy']), BOT), ('E', w('wikipedia', t['voy']), BOT),
                    ('F', f'https://www.thrillophilia.com/places-to-visit-in-{sl}', BROWSER), ('G', f'https://www.holidify.com/places/{sl}/', BROWSER)):
        if ab and k in 'AB': continue                                # trawell.in has Indian places only
        x = get(u, h, tries=3)
        if not x: continue
        if h is BOT:
            try: x = ' '.join(v.get('extract', '') for v in json.loads(x)['query']['pages'].values())
            except Exception: continue
            x = re.sub(r'\s+', ' ', x)
        else: x = text(x)
        if len(x) > 3000: P[k] = dict(url=u if h is BROWSER else f"https://en.wiki{'voyage' if k == 'D' else 'pedia'}.org/wiki/{t['voy'].replace(' ', '_')}", text=x[:60000])
    if ab:                                                         # what Indian citizens need to get in
        x = get(w('wikipedia', 'Visa policy of ' + t['visa']), BOT, tries=3)
        try: x = re.sub(r'\s+', ' ', ' '.join(v.get('extract', '') for v in json.loads(x)['query']['pages'].values()))
        except Exception: x = ''
        if len(x) > 2000: P['V'] = dict(url='https://en.wikipedia.org/wiki/Visa_policy_of_' + t['visa'].replace(' ', '_'), text=x[:40000])
    return P


SITE = {'A': 'trawell', 'B': 'trawell', 'C': 'holidify', 'G': 'holidify', 'D': 'wikivoyage', 'E': 'wikipedia', 'F': 'thrillophilia', 'V': 'wikipedia visa'}
norm = lambda s: re.sub(r'[^a-z0-9₹]+', ' ', s.lower()).strip()


def months(P):
    """Best months, read from the fixed "Best Time to Visit" line."""
    m = re.search(r'Best Time to Visit [\w ]+: ([A-Z][^:]{4,70}?) (?:Peak|[A-Z]\w+ Weather|COVID)', P.get('A', {}).get('text', '')); good = set()
    if not m: m = re.search(r'Best Time: ((?:[A-Z][a-z]+ to [A-Z][a-z]+,? ?){1,3})', P.get('G', {}).get('text', ''))    # holidify (places abroad)
    if m:
        for a, b in re.findall(r'(\w+) to (\w+)', m[1]):
            if a in MEN and b in MEN:
                i = MEN.index(a)
                while True:
                    good.add(i)
                    if i == MEN.index(b): break
                    i = (i + 1) % 12
    return sorted(good)


ASK = """You research a budget travel guide for Indian travellers about {name}, {country}: {days} days, {nights} nights. Below are web pages, each with a letter. Use ONLY facts that stand in them.
Return JSON:
{{"days":[{{"spots":[{{"en":"name exactly as in the pages","hi":"the name in Devanagari as an Indian says it","screen":"short name in English for the screen, max 20 characters","line":"one lively spoken Hindi line in Devanagari, 5 to 11 words, saying what one sees or does there","quote":"the words in the pages that support the line, copied exactly, 4 to 20 words","src":"letter","fee":{{"inr":75,"quote":"copied exactly, with the amount, for an Indian adult","src":"letter"}},"fee2":{{"inr":80,"quote":"the same ticket in a page of ANOTHER website","src":"letter"}},"free":{{"quote":"words that say entry is free","src":"letter"}},"closed":{{"day":"Monday","quote":"...","src":"letter"}},"media":["2 or 3 short English search phrases that find a photo of exactly this spot"]}}]}}],
"foods":[{{"en":"dish","hi":"Devanagari","screen":"max 18 characters","quote":"...","src":"letter","media":["search phrase"]}}],
"tips":[{{"say":"one useful spoken Hindi warning or tip, 8 to 16 words, Devanagari","title":"2 or 3 words for the screen, max 16 characters","sub":"max 24 characters","quote":"...","src":"letter"}}],
"rain":{{"months":["July"],"quote":"...","src":"letter"}},
"clips":["4 short English search phrases for beautiful video of {name} and its landscape, best first"],
"caption":"one line in Hindi (Devanagari, English words in Latin letters) that makes people read on, no prices, max 110 characters",
"words":["5 to 10 lower-case words people may type for this place, English and Devanagari"]}}
Rules:
- exactly {days} days. Day 1 is the arrival day: 1 easy spot close to town. Last day: 1 spot, then home. The other days: 2 spots each, close to each other, never 2 times the same spot. Choose the most famous sights that at least 2 different websites describe.
- fee, fee2, free, closed: null when the pages do not say it. Never guess. fee2 must come from a different website than fee.
- 2 foods that the pages link with {name} or its state. 2 tips about behaviour, safety, closures or clothes that really matter there; every tip makes ONE claim only, and its own quote must say exactly that (no second claim added).{visa} rain: months of heavy rain or snow trouble, or null.
- Hindi in Devanagari only: natural, like a friend talking (तुम form: देखो, जाओ), commas where one breathes. English words people use (ट्रेक, बोटिंग, व्यू पॉइंट) in Devanagari letters. NO digits, NO prices, NO number words, NO superlatives that the pages do not support. The lines must not repeat the spot's name.
- "screen", "title", "sub": Latin letters for English words and names, Devanagari for Hindi words. No digits.

PAGES:
{pages}"""
DIG = re.compile(r'[0-9०-९]'); LAT = re.compile(r'[A-Za-z]'); DEV = re.compile(r'[\u0900-\u097f]')


def quoted(P, q):
    """The quote really stands in that page (spacing and punctuation may differ)."""
    return bool(q and q.get('quote') and q.get('src') in P and len(norm(q['quote'])) > 8 and norm(q['quote']) in P[q['src']]['n'])


def amount(f): return isinstance(f.get('inr'), (int, float)) and 5 <= f['inr'] <= 5000 and re.search(r'(?<![\d,])' + str(int(f['inr'])) + r'(?![\d])', f['quote'].replace(',', ''))


def research(t, P):
    for p in P.values(): p['n'] = norm(p['text'])
    days = t['nights'] + 1

    def check(j):
        e = []
        if len(j.get('days', [])) != days: return f'need exactly {days} days'
        seen = set()
        for i, d in enumerate(j['days'], 1):
            if not 1 <= len(d.get('spots', [])) <= 2: e.append(f'day {i}: 1 or 2 spots')
            for s in d.get('spots', []):
                n = s.get('en', ''); key = [w for w in norm(n).split() if len(w) > 3] or norm(n).split()
                if norm(n) in seen: e.append(f'{n}: twice')
                seen.add(norm(n))
                if len({SITE[k] for k, p in P.items() if key and all(w in p['n'] for w in key)}) < 2: e.append(f'{n}: not described by 2 websites, choose another')
                if not quoted(P, s): e.append(f'{n}: its quote is not in page {s.get("src")}, copy it exactly')
                for k in ('hi', 'line'):
                    if DIG.search(s.get(k, '')) or LAT.search(s.get(k, '')) or not DEV.search(s.get(k, '')): e.append(f'{n}: "{k}" must be Devanagari without digits or Latin letters')
                if len(s.get('hi', '').split()) > 5 or re.search(r'[,।!]|(^| )(देखो|जाओ|चलो|घूमो|है|हैं)( |$)', s.get('hi', '')): e.append(f'{n}: "hi" is only the name of the place, max 5 words, no sentence')
                if s.get('hi') and s['hi'] in s.get('line', ''): e.append(f'{n}: line must not repeat the name')
                if not 3 <= len(s.get('line', '').split()) <= 14: e.append(f'{n}: line length')
                if not 2 <= len(s.get('screen', '')) <= 22: e.append(f'{n}: screen name max 22 characters')
        if len(j.get('tips', [])) < 2: e.append('2 tips')
        for q in j.get('tips', [])[:2]:
            if not quoted(P, q): e.append('tip quote not in the page: ' + str(q.get('quote'))[:60])
            if DIG.search(q.get('say', '') + q.get('title', '') + q.get('sub', '')) or LAT.search(q.get('say', '')): e.append('tip: say must be Devanagari, no digits')
            if len(q.get('title', '')) > 18 or len(q.get('sub', '')) > 28: e.append('tip: title max 16, sub max 24 characters')
        if not j.get('foods'): e.append('foods missing')
        for f in j.get('foods', [])[:2]:
            if not quoted(P, f): e.append(f'food quote of {f.get("en")} is not in the page')
            if LAT.search(f.get('hi', '')) or not f.get('hi'): e.append('food hi must be Devanagari')
        return '; '.join(e[:8])

    body = '\n\n'.join(f'=== PAGE {k} ({SITE[k]}) ===\n{p["text"][:45000]}' for k, p in P.items())
    vis = ' No tip about visa or passport (that line is written by us).' if t.get('country', 'India') != 'India' else ''
    j = gemini(ASK.format(name=t['name'], country=t.get('country', 'India'), visa=vis, days=days, nights=t['nights'], pages=body), check=check, temp=.5)
    for d in j['days']:
        for s in d['spots']:
            a, b = s.get('fee'), s.get('fee2'); s['price'] = None; s['ticket'] = 'ask'
            a = a if a and quoted(P, a) and amount(a) else None; b = b if b and quoted(P, b) and amount(b) else None
            if a and b and SITE[a['src']] != SITE[b['src']] and .6 <= a['inr'] / b['inr'] <= 1.67: s['price'] = int(max(a['inr'], b['inr'])); s['ticket'] = 'two sources'   # the higher one: an old page shows the old, lower price
            elif quoted(P, s.get('free')) and re.search(r'free|no entry|entry fee:? (none|nil)', s['free']['quote'], re.I): s['ticket'] = 'ask' if a or b else 'free'
            elif a or b: s['ticket'] = 'one source'; s['single'] = int((a or b)['inr'])
            if not quoted(P, s.get('closed')) or (s.get('closed') or {}).get('day', '') not in s['closed']['quote']: s['closed'] = None
    r = j.get('rain'); j['rain'] = [MEN.index(m) for m in r['months'] if m in MEN] if r and quoted(P, r) else []
    return j


REVIEW = """Check these Hindi lines of a travel guide about {name} against the pages. For each number say if a page supports it and if the Hindi is natural spoken Hindi (तुम form, correct grammar and spelling).
Return JSON {{"lines":[{{"i":0,"ok":true,"why":"","better":"a corrected line in Devanagari, same length, only when ok is false"}}]}} with every number once. ok is false only for a real mistake: a claim no page supports, a wrong place, wrong grammar or spelling, an insult, or something unsafe. Also false: 'the biggest' when the page says 'one of the biggest', and a wrong object (glass floor is not a glass roof).
LINES:
{lines}

PAGES:
{pages}"""


def review(t, P, j):
    """A second, separate AI call reads every spoken line against the pages; a line that still fails is replaced or left out."""
    L = [s for d in j['days'] for s in d['spots']] + j['tips'][:2]; key = lambda o: 'line' if 'line' in o else 'say'
    body = '\n\n'.join(f'=== PAGE {k} ===\n{p["text"][:30000]}' for k, p in P.items())
    for round_ in range(2):
        a = gemini(REVIEW.format(name=t['name'], lines='\n'.join(f'{i}. {o.get("en", "tip")}: {o[key(o)]}' for i, o in enumerate(L)), pages=body), temp=.2,
                   check=lambda x: '' if {q.get('i') for q in x.get('lines', [])} >= set(range(len(L))) else 'every line number once')
        bad = [q for q in a['lines'] if not q.get('ok') and q['i'] < len(L)]
        for q in bad:
            b = q.get('better') or ''; print('   review:', q['i'], q.get('why', '')[:120])
            if b and not DIG.search(b) and not LAT.search(b) and len(b.split()) <= 18: L[q['i']][key(L[q['i']])] = b
            else: L[q['i']]['drop'] = True
        if not bad: break
    else:
        for q in bad: L[q['i']]['drop'] = True                     # still doubtful after two rounds: leave the line out
    for o in L:
        if o.get('drop'): o[key(o)] = ''
    j['tips'] = [x for x in j['tips'][:2] if x['say']]
    return j


def collect(t):
    today = datetime.date.today(); F = dict(topic=t, date=str(today), month=today.strftime('%B %Y'))
    ab = t.get('country', 'India') != 'India'; AIR.setdefault(t['iata'], tuple(t['air'])) if ab else None
    fl = flights(t['iata'], t.get('mom')); print('  flights', [(r['city'], r['low'], r['lo'], r['top'], r.get('second')) for r in fl[:5]])
    top = fl[:2]
    if len(fl) < 3 or not all(r.get('second') for r in top): raise RuntimeError('flight prices could not be confirmed by two pages')
    b, h = byt(t['byt'], ab), hotels(t['momondo']); print('  costs', b, h)
    if not b: raise RuntimeError('no daily cost page')
    # abroad the mid-range figures are far above a budget trip (Dubai: 3x), so only the budget column counts there
    rooms = [v for v in (b['room'][0] * 2, None if ab else b['room'][1] * 2, h['cheap'] and int(h['cheap'] * 1.3), h['quart']) if v]
    if not (h['cheap'] or h['quart']): raise RuntimeError('no second hotel price source')
    room = int(round(st.mean(rooms) / 100) * 100); lo, hi = r500(min(r['lo'] for r in top)), r500(max(r['top'] for r in top), True)
    if hi > lo * 2: hi = r500(lo * 2)
    home = next((r for r in fl if r['code'] in ('DEL', 'BLR') and r.get('second')), None)
    if not home: raise RuntimeError('flight price from Delhi or Bengaluru not confirmed')
    mix = lambda k, step: int(round((b[k][0] * (1 if ab else .6) + b[k][1] * (0 if ab else .4)) / step) * step)
    F['money'] = dict(flight=[lo, hi], flight_used=r500((home['lo'] + min(home['top'], home['lo'] * 2)) / 2, True), home=home['city'], home_hi=home['hi'], cities=[r['hi'] for r in top], cities_en=[r['city'] for r in top], table=[[r['city'], r['lo'], r['top']] for r in fl],
                      room=max(600, room), food=max(300, mix('food', 50)), local=max(100, mix('local', 50)), src=dict(daily=b['url'], scope=b['scope'], hotel=h['url']))
    P = pages(t); print('  pages', {k: len(p['text']) for k, p in P.items()})
    if len({SITE[k] for k in P}) < 3: raise RuntimeError('fewer than 3 websites opened')
    a = P.get('A', {}).get('text', ''); m = re.search(r'Nearest Airport: (.{5,70}?)\((\d+) Kms', a); F["air_km"] = KM.get(t["slug"]) or (int(m[2]) if m else None) or (t.get('air_km') if ab else None)
    m = re.search(r'Nearest Train Station: (.{3,60}?)\((\d+) Kms', a); F['train'] = [re.sub(r' (Railway Station|Station)$', '', m[1].strip()), int(m[2])] if m and int(m[2]) <= 130 else None
    if F['air_km'] is None: raise RuntimeError('distance from the airport not found')
    F['good'] = months(P)
    if not F['good']: raise RuntimeError('best months not found')
    j = review(t, P, research(t, P)); F.update({k: j[k] for k in ('days', 'foods', 'tips', 'rain', 'clips', 'caption', 'words')})
    if t.get('entry'): F['tips'] = [dict(t['entry'], visa=1)] + F['tips'][:2]          # entry rules abroad: checked by hand against official pages, never written by the AI
    F['rain'] = [m for m in F['rain'] if m not in F['good']]
    x = get('https://en.wikipedia.org/w/api.php?action=query&prop=coordinates&redirects=1&format=json&titles=' + urllib.parse.quote(t['voy']), BOT)
    try: c = next(iter(json.loads(x)['query']['pages'].values()))['coordinates'][0]; F['at'] = [c['lon'], c['lat']]
    except Exception: F['at'] = list(AIR[t['iata']])
    if abs(F['at'][0] - AIR[t['iata']][0]) + abs(F['at'][1] - AIR[t['iata']][1]) > 5: F['at'] = list(AIR[t['iata']])
    F['sources'] = {k: p['url'] for k, p in P.items()}
    # money: one person, room shared by two; inside India the way there is counted by train (sleeper), flight is the second choice
    F['rail'] = None if ab else rail(t['slug']); print('  train', F['rail'] and (F['rail']['station'], [(r['city'], r['sl'], r['ac'], r['fast']) for r in F['rail']['table']]))
    n, M = t['nights'], F['money']; fees = [s.get('price') or s.get('single') or 0 for d in F['days'] for s in d['spots']]
    road = F['rail']['road'] if F['rail'] else F['air_km']; M['way'] = 0 if road <= 15 else int(round(road * 2 * 2.5 / 50) * 50)       # station or airport and back by bus / shared taxi, Rs 2.5 a km
    M['stay_sum'] = int(round(M['room'] * n / 2 / 50) * 50); M['food_sum'] = int(round(M['food'] * (n + 1) / 100) * 100)
    M['move_sum'] = int(round((M['local'] * (n + 1) + M['way']) / 100) * 100); M['tickets'] = int(-(-max(sum(fees), (b['fun'][0] + b['fun'][1]) / 2 * (n + 1) if ab else b['fun'][0]) // 100) * 100)     # abroad: tickets every day (Dubai showed Rs 600 in all)
    M['go'] = 'Train' if F['rail'] else 'Flight'; M['go_sum'] = 2 * F['rail']['base']['sl'] if F['rail'] else M['flight_used']; M['land'] = M['stay_sum'] + M['food_sum'] + M['move_sum'] + M['tickets']
    more = r500(M['go_sum'] + M['land'], True) - M['go_sum'] - M['land']; M['move_sum'] += more; M['land'] += more; M['total'] = M['round'] = M['go_sum'] + M['land']          # the rows add up to a round total
    M['by_air'] = M['land'] + M['flight_used']
    return F


if __name__ == '__main__':
    import sys
    t = next(x for x in load(HERE + '/topics.json') if x['slug'] == sys.argv[1]); f = collect(t); save(f'{HERE}/work/{t["slug"]}/facts.json', f); print(json.dumps({k: f[k] for k in f if k != 'topic'}, ensure_ascii=False, indent=1)[:9000])
