"""Collects one place's facts. Prices are read by code straight from the price pages (never by the AI) and compared between sites.
The AI only picks sights, food and tips out of the pages, and every pick must carry a quote that really stands in the page."""
import copy, datetime, re, statistics as st, urllib.parse
import budget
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
    """The daily figures, never believed blindly: the page of Goa said $946 a day (2027-01-01), so a figure far from the average of India is not used (budget.py)."""
    v = byt_any(slug, abroad); return v if abroad else budget.sane(slug, v)


def byt_any(slug, abroad=False):
    """byt_live, or (the site often gives no answer) the last figures it gave, at most 45 days old. maker/costs.json is filled by costs.py."""
    C = load(HERE + '/costs.json', {})
    if not abroad and slug in C.get('_none', {}) and slug not in C: slug = 'india'          # that place has no cost page: no waiting for it
    c = C.get(slug); old = (datetime.date.today() - datetime.date.fromisoformat(c['date'])).days if c else 999
    if old <= 7: return c['v']
    try: v = byt_live(slug, abroad)
    except Exception as e: print('  cost page:', str(e)[:80]); v = None
    if v: C[slug if v['scope'] == 'place' else 'india'] = dict(date=str(datetime.date.today()), v=v); save(HERE + '/costs.json', C)
    if v and (v['scope'] == 'place' or slug == 'india'): return v
    if old <= 45: print('  cost page gave no answer, figures of', c['date']); return c['v']
    a = C.get('india')                                             # the site was silent for a whole night (Srinagar, Leh, Shimla, Ooty lost, 2026-12-25): the stored average of India steps in
    if not v and not abroad and a and (datetime.date.today() - datetime.date.fromisoformat(a['date'])).days <= 45: print('  cost page gave no answer, India average of', a['date']); return a['v']
    return v


def byt_read(s, x, abroad=False, w=None):
    """The four daily figures out of the text of one cost page, or None."""
    w = w or ('India average' if s == 'india' else 'place')
    if not abroad and not re.search(r'₨', x): return None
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


def byt_live(slug, abroad=False):
    """Traveller averages per person per day: room share, local transport, food, tickets (budget and mid-range). Abroad: the dollar figures in rupees."""
    for s, w in ((slug, 'place'),) + ((('india', 'India average'),) if not abroad and slug != 'india' else ()):
        x = text(get('https://www.budgetyourtrip.com/' + s, tries=2) or next((h for h in (time.sleep(8 * i) or get('https://www.budgetyourtrip.com/' + s, tries=1) for i in range(1, 5)) if h), None))
        v = byt_read(s, x, abroad, w)
        if v: return v
    return None


def hotels(slug, own=None):
    x = text(get('https://www.momondo.in/hotels/' + slug, tries=2) or ''); i = x.find('cheap hotels in'); j = x.find('Get the best value', i)
    p = [num(q) for q in re.findall(r'₹ ?([\d,]+) View Deal', x[i:j] if i > 0 and j > i else '')]
    q = [num(z) for z in re.findall(r'₹ ?([\d,]{3,7})', x)]; q = sorted(z for z in q if 300 < z < 40000)
    r = dict(cheap=int(st.median(p)) if p else None, quart=int(q[len(q) // 4]) if len(q) > 12 else None, url='https://www.momondo.in/hotels/' + slug)
    if own and not r['cheap'] and not r['quart']:                  # momondo has no page for the place (Udupi): the hotel list of holidify is the second source, its cheaper quarter counts
        u = f'https://www.holidify.com/places/{own}/hotels-where-to-stay.html'; y = text(get(u, BROWSER, tries=2) or ''); q = sorted(z for z in (num(z) for z in re.findall(r'₹ ?([\d,]+) onwards', y)) if 300 < z < 40000)
        if len(q) >= 8: r.update(quart=int(q[len(q) // 4]), url=u)
    return r


def pages(t):
    """Text of every page about the place. Letter = source."""
    P = {}; sl = t['slug']; ab = t.get('country', 'India') != 'India'
    w = lambda site, title: 'https://en.' + site + '.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', prop='extracts', explaintext=1, format='json', redirects=1, titles=title))
    for k, u, h in (('A', 'https://www.trawell.in/' + t['trawell'], BROWSER), ('B', f"https://www.trawell.in/{t['trawell']}/places-to-visit-things-to-do", BROWSER),
                    ('C', f'https://www.holidify.com/places/{sl}/sightseeing-and-things-to-do.html', BROWSER), ('D', w('wikivoyage', t['voy']), BOT), ('E', w('wikipedia', t['voy']), BOT),
                    ('F', f'https://www.thrillophilia.com/places-to-visit-in-{t.get("thrill", sl)}', BROWSER), ('G', f'https://www.holidify.com/places/{sl}/', BROWSER)):
        if (ab or not t['trawell']) and k in 'AB': continue                                # trawell.in has Indian places only
        x = get(u, h, tries=3)
        if not x: continue
        if h is BOT:
            try: x = ' '.join(v.get('extract', '') for v in json.loads(x)['query']['pages'].values())
            except Exception: continue
            x = re.sub(r'\s+', ' ', x)
        else: x = text(x)
        if k == 'F' and norm(x).count(norm(t.get('thrill', sl))) < 5: continue          # a page about anything else, sent for an unknown place
        if len(x) > 3000: P[k] = dict(url=u if h is BROWSER else f"https://en.wiki{'voyage' if k == 'D' else 'pedia'}.org/wiki/{t['voy'].replace(' ', '_')}", text=x[:60000])
    if ab:                                                         # what Indian citizens need to get in
        x = get(w('wikipedia', 'Visa policy of ' + t['visa']), BOT, tries=3)
        try: x = re.sub(r'\s+', ' ', ' '.join(v.get('extract', '') for v in json.loads(x)['query']['pages'].values()))
        except Exception: x = ''
        if len(x) > 2000: P['V'] = dict(url='https://en.wikipedia.org/wiki/Visa_policy_of_' + t['visa'].replace(' ', '_'), text=x[:40000])
    return P


class Sites(dict):
    def __missing__(self, k): return self[k[0]]                      # country trips: C0, D0 ... are the pages of the first city, C1 ... of the second


SITE = Sites({'A': 'trawell', 'B': 'trawell', 'C': 'holidify', 'G': 'holidify', 'D': 'wikivoyage', 'E': 'wikipedia', 'F': 'thrillophilia', 'V': 'wikipedia visa'})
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
{{"days":[{{"spots":[{{"en":"name exactly as in the pages","hi":"only the name in Devanagari, like बुर्ज खलीफा, never a sentence","screen":"short name in English for the screen, max 20 characters, with the word that says what it is (Sheikh Zayed Mosque, not Sheikh Zayed)","line":"one lively spoken Hindi line in Devanagari, 5 to 11 words, saying what one sees or does there","quote":"the words in the pages that support the line, copied exactly, 4 to 20 words","src":"letter","fee":{{"inr":75,"quote":"copied exactly, with the amount, for an Indian adult","src":"letter"}},"fee2":{{"inr":80,"quote":"the same ticket in a page of ANOTHER website","src":"letter"}},"free":{{"quote":"words that say entry is free","src":"letter"}},"closed":{{"day":"Monday","quote":"...","src":"letter"}},"media":["2 or 3 short English search phrases that find a photo of exactly this spot"]}}]}}],
"spare":[{{"day":2,"en":"...","hi":"...","screen":"...","line":"...","quote":"...","src":"letter","fee":null,"fee2":null,"free":null,"closed":null,"media":["..."]}}],
"foods":[{{"en":"dish","hi":"Devanagari","screen":"max 18 characters","quote":"...","src":"letter","media":["search phrase"]}}],
"tips":[{{"say":"one useful spoken Hindi warning or tip, 8 to 16 words, Devanagari","title":"2 or 3 words for the screen, max 16 characters","sub":"max 24 characters","quote":"...","src":"letter"}}],
"rain":{{"months":["July"],"quote":"...","src":"letter"}},
"clips":["4 short English search phrases for beautiful video of {name} and its landscape, best first"],
"caption":"one line in Hindi (Devanagari, English words in Latin letters) that makes people read on, no prices, max 110 characters",
"words":["5 to 10 lower-case words people may type for this place, English and Devanagari"]}}
Rules:
- exactly {days} days. {route} Never 2 times the same spot. Choose the most famous sights that at least 2 different websites describe.
- fee, fee2, free, closed: null when the pages do not say it. Never guess. fee2 must come from a different website than fee.
- spare: {spare} more famous, easily photographed sights that are not in days, same rules and fields as a spot; "day" = a day whose city it belongs to.
- 2 foods that the pages link with {name} or its state. 2 tips about behaviour, safety, closures or clothes that really matter there; every tip makes ONE claim only, and its own quote must say exactly that (no second claim added).{visa} rain: months of heavy rain (never snow), or null.
- Hindi in Devanagari only: natural, like a friend talking (तुम form: देखो, जाओ), commas where one breathes. English words people use (ट्रेक, बोटिंग, व्यू पॉइंट) in Devanagari letters. NO digits, NO prices, NO number words, NO superlatives that the pages do not support. The lines must not repeat the spot's name.
- "screen", "title", "sub": Latin letters for English words and names, Devanagari for Hindi words. No digits.

PAGES:
{pages}"""
DIG = re.compile(r'[0-9०-९]'); LAT = re.compile(r'[A-Za-z]'); DEV = re.compile(r'[\u0900-\u097f]')


def quoted(P, q):
    """The quote really stands in that page (spacing and punctuation may differ)."""
    return bool(q and q.get('quote') and q.get('src') in P and len(norm(q['quote'])) > 8 and norm(q['quote']) in P[q['src']]['n'])


def amount(f): return isinstance(f.get('inr'), (int, float)) and 5 <= f['inr'] <= 5000 and re.search(r'(?<![\d,])' + str(int(f['inr'])) + r'(?![\d])', f['quote'].replace(',', ''))


def cut(t, k, p, n):
    """What the AI gets to read of a page. A country trip has many pages: shorter pieces, and Wikivoyage from its sights on."""
    if not t.get('stops') or k == 'V': return p['text'][:n]
    i = p['text'].find('== See ==') if k[0] == 'D' else 0
    return p['text'][max(i, 0):][:22000]


FAMOUS = """Below are web pages about {city}, {country}. List the {n} things {city} is really famous for among tourists: the sights and the experiences people travel there for (a famous tower, temple, beach, viewpoint, desert safari, boat ride, toy train...).
Most important first: number 1 is what every visitor would be shocked to miss. When the one signature sight of the whole country or region is a usual day trip from {city} and the pages name it (Mount Fuji from Tokyo, the Taj Mahal from Delhi), it belongs in the list, near the top. Judge by how prominently the pages present it and by what is commonly known.
A sight of another famous city that has its own trips is not listed (the Taj Mahal belongs to Agra and Delhi, never to Jaipur).
Never list: hotels, shops, restaurants, ordinary malls or parks, offices, minor museums, festivals of one week, things that can be seen only in some years (a flower that blooms once in twelve years) or are closed now, things far outside a day trip, or anything only to fill the list. A shorter list is better than a weak one.
Return JSON {{"famous":[{{"en":"short usual English name exactly as in the pages, 1 to 4 words, no brackets","why":"max 8 words"}}]}}

PAGES:
{pages}"""


def famous(t, P):
    """Rahul 2026-12-24: never miss what a place is famous for, and never fill in with nonsense. Per city: what must be shown, and the only list spots may come from.
    The AI ranks, the code counts the websites that name it (at least two)."""
    R = {}; stops = t.get('stops'); U = list(dict.fromkeys(x['slug'] for x in stops)) if stops else [None]
    for c, sl in enumerate(U):
        x = next(q for q in stops if q['slug'] == sl) if stops else t; own = [k for k in P if k != 'V' and (not stops or k[1:] == str(c))]
        spots = sum(m for i, m, _ in route(t) if stops[i]['slug'] == sl) if stops else 2 * t['nights']
        ok = lambda e: [w for w in norm(e).split() if len(w) > 3] or norm(e).split()
        sites = lambda e: len({SITE[k] for k in own if ok(e) and all(w in P[k]['n'] for w in ok(e))}); near = lambda e: any(all(w in norm(cut(t, k, P[k], 45000)) for w in ok(e)) for k in own)
        a = gemini(FAMOUS.format(city=x['name'], country=t.get('country', 'India'), n=max(8, spots + 5), pages='\n\n'.join(f'=== {SITE[k]} ===\n{P[k]["text"][:30000]}' for k in own)), temp=.2, check=lambda j: '' if len([f for f in j.get('famous', []) if f.get('en') and sites(f['en']) >= 2]) >= min(6, spots + 1) else 'too few of them are named on two websites: use the usual names exactly as in the pages')
        L = []
        for e in x.get('must', []) + [f['en'].strip() for f in a['famous'] if f.get('en')]:
            if sites(e) >= 2 and near(e) and not shut(t, e) and e not in L and (e in x.get('must', []) or not any(set(ok(e)) <= set(ok(o)) or set(ok(o)) <= set(ok(e)) for o in L)): L.append(e)          # 'Aru Valley' fell out as a double of 'Betaab Valley'
        top = [e for e in L if sites(e) >= 3 or e in x.get('must', [])]; must = top[:max(len(x.get('must', [])), 1, round(spots * .6))]
        R[sl] = (x['name'], must, L); print(f'  famous in {x["name"]}:', [(e, sites(e)) for e in L], '| must:', must)
    t['famous'] = {str(k): v for k, v in R.items()}


def shut(t, s):
    """Places closed to visitors now, or open only a few weeks (topics.json "avoid"): never shown, never named."""
    return next((a for a in t.get('avoid', []) if a.lower() in str(s).lower()), None)


def musts(t):
    """What nobody may miss: [(slug of the city, city, names that must be there, all famous names)]"""
    return [(None if k == 'None' else k, *v) for k, v in (t.get('famous') or {}).items()]


def route(t):
    """Country trips: which day is in which city. [(stop number, spots, leg)]"""
    R = []
    for i, s in enumerate(t['stops']): R += [[i, 1 if j == 0 else 2, s.get('leg') if j == 0 else None] for j in range(s['nights'])]
    R.append([len(t['stops']) - 1, 1, None]); return R


def research(t, P):
    for p in P.values(): p['n'] = norm(p['text'])
    days = t['nights'] + 1; RT = route(t) if t.get('stops') else None; U = t.get('stops') and [s['slug'] for s in t['stops']]
    own = lambda i: {k for k in P if k[1:] == str(U.index(U[RT[i - 1][0]]))} if RT else set(P)          # the pages of that day's city

    def find(q, L):
        """The AI often copies the words right but names the wrong page: the code looks up where they really stand."""
        if q and q.get('quote') and len(norm(q['quote'])) > 8 and not (q.get('src') in L and quoted(P, q)): q['src'] = next((k for k in L if norm(q['quote']) in P[k]['n']), q.get('src'))

    def wrong(i, s, seen):
        e = []; L = sorted(own(i)); [find(q, L) for q in (s, s.get('fee'), s.get('free'), s.get('closed')) if isinstance(q, dict)]
        n = s.get('en', ''); key = [w for w in norm(n).split() if len(w) > 3] or norm(n).split()
        if any(shut(t, s.get(k)) for k in ('en', 'hi', 'line')): e.append(f'{n}: closed to visitors now, choose another and do not name it')
        if norm(n) in seen: e.append(f'{n}: twice')
        seen.add(norm(n))
        if len({SITE[k] for k, p in P.items() if k in own(i) and key and all(w in p['n'] for w in key)}) < 2: e.append(f'{n}: not described by 2 websites, choose another')
        if not quoted(P, s) or s['src'] not in own(i): e.append(f'{n}: its quote is not in page {s.get("src")} (day {i} may use pages {sorted(own(i))}), copy it exactly')
        for k in ('hi', 'line'):
            if DIG.search(s.get(k, '')) or LAT.search(s.get(k, '')) or not DEV.search(s.get(k, '')): e.append(f'{n}: "{k}" must be Devanagari without digits or Latin letters')
        if len(s.get('hi', '').split()) > 5 or re.search(r'[,।!]|(^| )(देखो|जाओ|चलो|घूमो|है|हैं)( |$)', s.get('hi', '')): e.append(f'{n}: "hi" is only the name of the place, max 5 words, no sentence')
        if s.get('hi') and s.get('line', '').startswith(s['hi']):       # 'डल झील में शिकारा की सवारी करो' -> 'शिकारा की सवारी करो': cut here, a whole answer was thrown away for it
            r = re.sub(r'^\s*(?:(?:में|पर|की|का|के|से|को|तक|जाकर|पास|किनारे|अंदर|ऊपर)\s+)*[,।]?\s*', '', s['line'][len(s['hi']):])
            if len(r.split()) >= 4: s['line'] = r
        if s.get('hi') and s['hi'] in s.get('line', ''): e.append(f'{n}: line must not repeat the name')
        if not 3 <= len(s.get('line', '').split()) <= 14: e.append(f'{n}: line length')
        if not 2 <= len(s.get('screen', '')) <= 22: e.append(f'{n}: screen name max 22 characters')
        return e

    def check(j):
        e = []
        if len(j.get('days', [])) != days: return f'need exactly {days} days'
        seen = set()
        for i, d in enumerate(j['days'], 1):
            if not 1 <= len(d.get('spots', [])) <= 2 or RT and len(d['spots']) != RT[i - 1][1]: e.append(f'day {i}: {RT[i - 1][1] if RT else "1 or 2"} spots')
            for s in d.get('spots', []): e += wrong(i, s, seen)
        for sl, name, must, L in musts(t):
            got = [s.get('en', '') for q, d in enumerate(j['days'], 1) for s in d.get('spots', []) if sl is None or t['stops'][RT[q - 1][0]]['slug'] == sl]; has = lambda m, g: all(w in norm(g).split() for w in norm(m).split())
            e += [f'"{m}" is missing ({name}): people go there for it, it must be one of the spots, "en" = "{m}"' for m in must if not any(has(m, g) for g in got)]
            e += [f'{g}: not in the list of famous places of {name}, take one from the list' for g in got if not any(has(m, g) for m in L)]
        if len(j.get('tips', [])) < 2: e.append('2 tips')
        for q in j.get('tips', []) + j.get('foods', []): find(q, sorted(P))
        for q in j.get('tips', [])[:2]:
            if any(shut(t, q.get(k)) for k in ('say', 'title', 'sub')): e.append('tip: leave out the closed place')
            if not quoted(P, q): e.append('tip quote not in the page: ' + str(q.get('quote'))[:60])
            if DIG.search(q.get('say', '') + q.get('title', '') + q.get('sub', '')) or LAT.search(q.get('say', '')): e.append('tip: say must be Devanagari, no digits')
            if len(q.get('title', '')) > 18 or len(q.get('sub', '')) > 28: e.append('tip: title max 16, sub max 24 characters')
        if len(DEV.findall(str(j.get('caption')))) < 12: j['caption'] = 'कब जाएँ, कैसे पहुँचें, कहाँ घूमें और कितना खर्च आएगा, सब एक ही वीडियो में।'          # came in Latin letters
        if not j.get('foods'): e.append('foods missing')
        for f in j.get('foods', [])[:2]:
            if t.get('country', 'India') == 'India' and re.search(r'pasta|pizza|burger|sandwich|noodle|pancake|falafel|hummus|continental|israeli|italian|cuisine|^food', f.get('en', ''), re.I): e.append(f'food {f["en"]} is not Indian: take a local dish')          # Hampi's cafes: pasta
            if not quoted(P, f): e.append(f'food quote of {f.get("en")} is not in the page')
            if LAT.search(f.get('hi', '')) or not f.get('hi'): e.append('food hi must be Devanagari')
        return '; '.join(e[:8])

    body = '\n\n'.join(f'=== PAGE {k} ({SITE[k]}) ===\n{cut(t, k, p, 45000)}' for k, p in P.items())
    vis = ' No tip about visa or passport (that line is written by us).' if t.get('country', 'India') != 'India' else ''
    rt = 'Day 1 is the arrival day: 1 easy spot close to town. Last day: 1 spot, then home. The other days: 2 spots each, close to each other.'
    if RT: rt = 'The trip goes through several cities, the plan is fixed: ' + ' '.join(f'Day {i}: {t["stops"][x[0]]["name"]}, exactly {x[1]} spot{"s" if x[1] > 1 else ""}, only from pages {", ".join(sorted(own(i)))}.' for i, x in enumerate(RT, 1)) + ' Two spots of one day are close to each other. Spots stand inside that city or a short ride away.'
    for _, c, m, L in musts(t): rt += f' {c}: every spot (and every spare) comes from this list of its famous places, "en" exactly as written here: {", ".join(L)}. These must be in the days: {", ".join(m)}.'
    j = gemini(ASK.format(route=rt, spare=2 * len(set(U)) if RT else 2, name=t['name'], country=t.get('country', 'India'), visa=vis, days=days, nights=t['nights'], pages=body), check=check, temp=.5)
    seen = {norm(s['en']) for d in j['days'] for s in d['spots']}
    for d in j['days']: d['extra'] = []
    for s in j.get('spare') or []:                                 # sights in reserve: they step in for a sight without a real picture
        i = s.get('day')
        if isinstance(i, int) and 1 <= i <= days and not wrong(i, s, seen): j['days'][i - 1]['extra'].append(s)
    print('  spare', [s['en'] for d in j['days'] for s in d['extra']])
    for d in j['days']:
        for s in d['spots'] + d['extra']:
            a, b = s.get('fee'), s.get('fee2'); s['price'] = None; s['ticket'] = 'ask'
            a = a if a and quoted(P, a) and amount(a) else None; b = b if b and quoted(P, b) and amount(b) else None
            if t.get('country', 'India') == 'India':                   # Hampi 2026-12-28: Rs 600 was the ticket for foreigners, Indians pay Rs 40
                a, b = (None if q and re.search('foreign', q['quote'], re.I) and not re.search('indian', q['quote'], re.I) else q for q in (a, b))
                a, b = (None if q and q['inr'] > 300 and not (a and b) else q for q in (a, b))          # one page alone and that high: nothing is said
            if a and b and SITE[a['src']] != SITE[b['src']] and .6 <= a['inr'] / b['inr'] <= 1.67: s['price'] = int(max(a['inr'], b['inr'])); s['ticket'] = 'two sources'   # the higher one: an old page shows the old, lower price
            elif quoted(P, s.get('free')) and re.search(r'free|no entry|entry fee:? (none|nil)', s['free']['quote'], re.I): s['ticket'] = 'ask' if a or b else 'free'
            elif (a or b) and '-->' in (a or b)['quote']: pass                     # a sale list (75 --> 10): often a child's or an extra ticket
            elif a or b: s['ticket'] = 'one source'; s['single'] = int((a or b)['inr'])
            if not quoted(P, s.get('closed')) or (s.get('closed') or {}).get('day', '') not in s['closed']['quote']: s['closed'] = None
    r = j.get('rain'); j['rain'] = [MEN.index(m) for m in r['months'] if m in MEN] if r and quoted(P, r) and re.search(r'rain|monsoon|shower|downpour', r['quote'], re.I) and not re.search('snow', r['quote'], re.I) else []          # snow months are not 'बारिश' (Kashmir said Dec-Feb, 2026-12-28)
    for q, k in [(s, 'line') for d in j['days'] for s in d['spots'] + d['extra']] + [(x, 'say') for x in j.get('tips', [])]: q[k] = (q.get(k) or '').strip().rstrip(',').strip()
    return j


REVIEW = """Check these Hindi lines of a travel guide about {name} against the pages. For each number say if a page supports it and if the Hindi is natural spoken Hindi (तुम form, correct grammar and spelling).
Return JSON {{"lines":[{{"i":0,"ok":true,"why":"","better":"a corrected line in Devanagari, same length, only when ok is false"}}]}} with every number once. ok is false only for a real mistake: a claim no page supports, a wrong place, wrong grammar or spelling, an insult, or something unsafe. Also false: 'the biggest' when the page says 'one of the biggest', and a wrong object (glass floor is not a glass roof).
LINES:
{lines}

PAGES:
{pages}"""


def review(t, P, j):
    """A second, separate AI call reads every spoken line against the pages; a line that still fails is replaced or left out."""
    L = [s for d in j['days'] for s in d['spots'] + d['extra']] + j['tips'][:2]; key = lambda o: 'line' if 'line' in o else 'say'
    body = '\n\n'.join(f'=== PAGE {k} ===\n{cut(t, k, p, 30000)}' for k, p in P.items())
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


def checked(t, F):
    """Ticket prices checked by hand on official or seller pages (topics.json "fees", in the money of "fee_cur") go before what the AI read; 0 = no trustworthy price, nothing is said."""
    for d in F['days']:                                            # names of sights the AI wrote wrongly in Hindi (topics.json "hi_names"): Kaup came as 'कॉपी बीच'
        for s in d['spots'] + d.get('extra', []): s['hi'] = next((v for q, v in t.get('hi_names', {}).items() if q.lower() in s['en'].lower()), s['hi'])
    if not t.get('fees'): return
    Q = json.loads(get('https://open.er-api.com/v6/latest/INR', BOT, tries=3) or '{}').get('rates', {}); k = 1 / Q[t['fee_cur']]
    for x in F['topic'].get('trips', []): x['inr'] = int(round(x['amt'] * k / 50) * 50)          # the bus of a day trip (Tokyo - Mount Fuji and back)
    for d in F['days']:
        for s in d['spots'] + d.get('extra', []):
            v = next((v for q, v in t['fees'].items() if all(w in norm(s['en']).split() for w in norm(q).split())), None)
            if v is None: continue
            s.pop('single', None)
            if v == 'in': s['price'] = None; s['ticket'] = 'inside'; continue          # stands inside a sight that is already paid for (Stone Chariot in the Vittala Temple)
            s['price'] = (int(v) if t['fee_cur'] == 'INR' else int(round(v * k / 50) * 50)) or None; s['ticket'] = 'checked' if v else 'ask'


def tally(F):
    """All sums of one person's trip from the daily figures, the fares and the tickets of the chosen sights. Runs again when a sight changes."""
    t = F['topic']; n, M = t['nights'], F['money']; fees = [s.get('price') or s.get('single') or 0 for d in F['days'] for s in d['spots']]
    road = F['rail']['road'] if F['rail'] else F['air_km']; M['way'] = 2 * t['last']['inr'] if F['rail'] and t.get('last') else 0 if road <= 15 else int(round(road * 2 * 2.5 / 50) * 50)       # station or airport and back by bus / shared taxi, Rs 2.5 a km
    M['stay_sum'] = int(round(M['room'] * n / 2 / 50) * 50); M['food_sum'] = int(round(M['food'] * (n + 1) / 100) * 100)
    legs = sum(x.get('inr', 0) for x in t.get('trips', [])) + sum(d['leg']['inr'] for d in F['days'] if d.get('leg')) + ((F.get('back') or {}).get('inr') or 0); M['legs'] = legs; M['move_sum'] = int(round((M['local'] * (n + 1) + M['way'] + legs) / 100) * 100); M['tickets'] = int(-(-(sum(fees) if t.get('fees') and all(s['ticket'] in ('free', 'checked', 'two sources', 'inside') for d in F['days'] for s in d['spots']) else max(sum(fees), M['fun_sum'])) // 100) * 100)     # abroad: tickets every day (Dubai showed Rs 600 in all)
    M['go'] = 'Train' if F['rail'] else 'Flight'; M['go_sum'] = 2 * F['rail']['base']['sl'] if F['rail'] else M['flight_used']; M['land'] = M['stay_sum'] + M['food_sum'] + M['move_sum'] + M['tickets']
    more = r500(M['go_sum'] + M['land'], True) - M['go_sum'] - M['land']; M['move_sum'] += more; M['land'] += more; M['total'] = M['round'] = M['go_sum'] + M['land']          # the rows add up to a round total
    M['by_air'] = M['land'] + M['flight_used']


def fares(fl, top):
    """The flight part of the sums: range of the two cheapest cities, the fare from Delhi or Bengaluru that is counted."""
    lo, hi = r500(min(r['lo'] for r in top)), r500(max(r['top'] for r in top), True); hi = min(hi, r500(lo * 2)); home = next((r for r in fl if r['code'] in ('DEL', 'BLR') and r.get('second')), None)
    if not home: raise RuntimeError('flight price from Delhi or Bengaluru not confirmed')
    return dict(flight=[lo, hi], flight_used=r500((home['lo'] + min(home['top'], home['lo'] * 2)) / 2, True), home=home['city'], home_hi=home['hi'], cities=[r['hi'] for r in top], cities_en=[r['city'] for r in top], table=[[r['city'], r['lo'], r['top']] for r in fl])


def hand(t):
    """A script written by hand with prices looked up one by one: scripts/<slug>.json (Rahul 2027-01-02). It counts until its date "until"; without one, or after that day, the maker writes everything itself as before."""
    H = load(f'{HERE}/scripts/{t["slug"]}.json', None)
    return H if H and str(datetime.date.today()) <= H['until'] else None


def written(t, H, F, b_url):
    """The facts of a guide out of its hand-written script. Prices stand there in the money of the country and are changed into rupees at today's rate; the fares are live as always."""
    Q = json.loads(get('https://open.er-api.com/v6/latest/INR', BOT, tries=3) or '{}').get('rates', {}); inr_ = lambda v, c=None: int(round(v / Q[c or H['cur']] / 50) * 50) or 50
    t['hand'] = H['written']; t['fees'] = {s['en']: s['fee'] for d in H['days'] for s in d if s['fee'] is not None}; t['fee_cur'] = H['cur']
    t.update({k: H[k] for k in ('by_hi', 'move_hi', 'move_en', 'photos') if k in H}); t['trips'] = [dict(x, inr=inr_(x['amt'])) for x in H.get('trips', [])]; F['days'] = []
    for d in H['days']:
        L = []
        for s in d:
            s = {k: v for k, v in s.items() if k != 'must'} | dict(price=None, closed=s.get('closed')); v = s.pop('fee')
            s['ticket'] = 'ask' if v is None else 'inside' if v == 'in' else 'free' if v == 0 else 'checked'
            if s['ticket'] == 'checked': s['price'] = inr_(v)
            L.append(s)
        F['days'].append(dict(spots=L, extra=[]))
    if len(F['days']) != t['nights'] + 1: raise RuntimeError(f'script: {len(F["days"])} days for {t["nights"]} nights')
    if t.get('stops'):
        for d, (i, _, leg) in zip(F['days'], route(t)):
            x = t['stops'][i]; d['city'], d['city_hi'] = x['name'], x['hi']
            if leg: d['leg'] = dict(leg, inr=inr_(leg['amt'], leg['cur']), start=t['stops'][i - 1]['name'])
        F['back'] = dict(t['back'], inr=inr_(t['back']['amt'], t['back']['cur'])) if t.get('back') else None
    t['famous'] = {'None': (t['name'], [s['en'] for d in H['days'] for s in d if s.get('must')], [s['en'] for d in H['days'] for s in d])}
    F.update({k: H[k] for k in ('foods', 'good', 'rain', 'clips', 'caption', 'words')}); F['tips'] = ([dict(t['entry'], visa=1)] if t.get('entry') else []) + H['tips']
    F.update(air_km=t['air_km'], train=None, rail=None, at=list(AIR[t['iata']]), sources={f'H{i}': u for i, u in enumerate(H['src'])})
    F['money'].update(H['money'], src=dict(daily=H['src'][0], scope='written by hand ' + H['written'], hotel=b_url), fun_sum=0); tally(F); budget.check(F, tally)
    if F['money'].get('repaired'): print('  the inspector changed a figure of the hand-written script:', F['money']['repaired'])
    return F


def collect(t):
    today = datetime.date.today(); F = dict(topic=t, date=str(today), month=today.strftime('%B %Y'))
    ab = t.get('country', 'India') != 'India'; AIR.setdefault(t['iata'], tuple(t['air'])) if ab else None
    only = bool(t.get('train_only')) and not ab                   # Rahul 2026-12-28: Hampi, Mysore, Udupi are told by train, no flight anywhere
    F['rail'] = rail(t['slug']) if only else None
    if only and not F['rail']: raise RuntimeError('no train found')
    fl = [] if only else flights(t['iata'], t.get('mom')); print('  flights', [(r['city'], r['low'], r['lo'], r['top'], r.get('second')) for r in fl[:5]])
    top = fl[:2]
    if not only and (len(fl) < 3 or not all(r.get('second') for r in top)): raise RuntimeError('flight prices could not be confirmed by two pages')
    H = hand(t) if ab else None
    if H:
        print('  script written by hand,', H['written']); T = copy.deepcopy(t)
        try: return written(T, H, dict(F, topic=T, money=fares(fl, top)), H['src'][-1])
        except Exception as e: print('  the hand-written script does not pass, the maker writes its own:', str(e)[:200])
    def cost(x):
        b, h = byt(x['byt'], ab), hotels(x['momondo'], x['slug']); print('  costs', x.get('name'), b, h)
        if not b: raise RuntimeError('no daily cost page')
        # abroad the mid-range figures are far above a budget trip (Dubai: 3x), so only the budget column counts there
        rooms = [v for v in (b['room'][0] * 2, None if ab else b['room'][1] * 2, h['cheap'] and int(h['cheap'] * 1.3), h['quart']) if v]
        if not (h['cheap'] or h['quart']): raise RuntimeError('no second hotel price source')
        return b, h, st.mean(rooms)
    if t.get('stops'):                                             # a whole country: every city counts by its nights
        rate = usd(); C = {}; Q = json.loads(get('https://open.er-api.com/v6/latest/USD', BOT, tries=3) or '{}').get('rates', {}); fare = lambda g: int(round(g['amt'] / Q[g['cur']] * rate / 50) * 50)       # a bus or train ticket in the local money -> rupees
        for x in t['stops']:
            if x['slug'] not in C: C[x['slug']] = cost(x)
        avg = lambda f: sum(f(C[x['slug']]) * x['nights'] for x in t['stops']) / t['nights']
        b = {k: [avg(lambda c: c[0][k][q]) for q in (0, 1)] for k in ('room', 'local', 'food', 'fun')}; b.update(scope='place', url=C[t['stops'][0]['slug']][0]['url']); h = C[t['stops'][0]['slug']][1]; room_ = avg(lambda c: c[2])
        assert sum(x['nights'] for x in t['stops']) == t['nights'], 'nights of the stops'
    else: b, h, room_ = cost(t)
    room = int(round(room_ / 100) * 100); lo, hi = (0, 0) if only else (r500(min(r['lo'] for r in top)), r500(max(r['top'] for r in top), True))
    if hi > lo * 2: hi = r500(lo * 2)
    home = next((r for r in fl if r['code'] in ('DEL', 'BLR') and r.get('second')), None)
    if not home and not only: raise RuntimeError('flight price from Delhi or Bengaluru not confirmed')
    mix = lambda k, step: int(round((b[k][0] * (1 if ab else .6) + b[k][1] * (0 if ab else .4)) / step) * step)
    B = F['rail']['base'] if only else home
    F['money'] = dict(flight=None if only else [lo, hi], flight_used=0 if only else r500((home['lo'] + min(home['top'], home['lo'] * 2)) / 2, True), home=B['city'], home_hi=B['hi'], cities=[r['hi'] for r in top], cities_en=[r['city'] for r in top], table=[[r['city'], r['lo'], r['top']] for r in fl],
                      room=max(600, room), food=max(300, mix('food', 50)), local=max(100, mix('local', 50)), src=dict(daily=b['url'], scope=b['scope'], hotel=h['url']))
    if t.get('stops'):
        P = {}; U = list(dict.fromkeys(x['slug'] for x in t['stops'])); one = {x['slug']: x for x in t['stops']}
        for i, sl in enumerate(U):
            q = pages(dict(one[sl], trawell=one[sl].get('trawell', ''), country=t.get('country', 'India'), visa=t.get('visa'))); q.pop('V', None) if i else None
            if len({SITE[k] for k in q if k != 'V'}) < 3: raise RuntimeError(f'fewer than 3 websites opened for {sl}')
            P.update({k if k == 'V' else f'{k}{i}': p for k, p in q.items()})
    else: P = pages(t)
    print('  pages', {k: len(p['text']) for k, p in P.items()})
    if len({SITE[k] for k in P}) < 3: raise RuntimeError('fewer than 3 websites opened')
    a = (P.get('A') or P.get('A0') or {}).get('text', ''); m = re.search(r'Nearest Airport: (.{5,70}?)\((\d+) Kms', a); F["air_km"] = KM.get(t["slug"]) or (int(m[2]) if m else None) or (t.get('air_km') if ab else None)
    m = re.search(r'Nearest Train Station: (.{3,60}?)\((\d+) Kms', a); F['train'] = [re.sub(r' (Railway Station|Station)$', '', m[1].strip()), int(m[2])] if m and int(m[2]) <= 130 else None
    if F['air_km'] is None and not only: raise RuntimeError('distance from the airport not found')
    if t.get('stops'):
        G = [g for g in (months({k[0]: P[k] for k in (f'A{i}', f'G{i}') if k in P}) for i in range(len(U))) if g]; both = sorted(set.intersection(*map(set, G))) if G else []; F['good'] = both if len(both) > 1 else G[0] if G else []
    else: F['good'] = months(P)
    if not F['good']: raise RuntimeError('best months not found')
    for p in P.values(): p['n'] = norm(p['text'])
    famous(t, P); j = review(t, P, research(t, P)); F.update({k: j[k] for k in ('days', 'foods', 'tips', 'rain', 'clips', 'caption', 'words')})
    if t.get('stops'):                                             # city of every day, and how one gets from one city to the next
        for d, (i, _, leg) in zip(F['days'], route(t)):
            x = t['stops'][i]; d['city'], d['city_hi'] = x['name'], x['hi']
            if leg: d['leg'] = dict(leg, inr=fare(leg), start=t['stops'][i - 1]['name'])
        F['back'] = dict(t['back'], inr=fare(t['back'])) if t.get('back') else None
    if t.get('entry'): F['tips'] = [dict(t['entry'], visa=1)] + F['tips'][:2]          # entry rules abroad: checked by hand against official pages, never written by the AI
    if t.get('tips'): F['tips'] = t['tips'] + F['tips'][:1]         # facts checked by hand go first (a closed valley, the months of snow)
    F['rain'] = [m for m in F['rain'] if m not in F['good']]
    x = get('https://en.wikipedia.org/w/api.php?action=query&prop=coordinates&redirects=1&format=json&titles=' + urllib.parse.quote(t['voy']), BOT)
    try:
        if t.get('stops'): raise ValueError                        # a country: the pin stands on the first city
        c = next(iter(json.loads(x)['query']['pages'].values()))['coordinates'][0]; F['at'] = [c['lon'], c['lat']]
    except Exception: F['at'] = list(AIR[t['iata']])
    if abs(F['at'][0] - AIR[t['iata']][0]) + abs(F['at'][1] - AIR[t['iata']][1]) > 5: F['at'] = list(AIR[t['iata']])
    F['sources'] = {k: p['url'] for k, p in P.items()}
    # money: one person, room shared by two; inside India the way there is counted by train (sleeper), flight is the second choice
    F['rail'] = F['rail'] if only else None if ab else rail(t['slug']); print('  train', F['rail'] and (F['rail']['station'], [(r['city'], r['sl'], r['ac'], r['fast']) for r in F['rail']['table']]))
    F['money']['fun_sum'] = (b['fun'][0] + b['fun'][1]) / 2 * (t['nights'] + 1) if ab else b['fun'][0]; checked(t, F); tally(F); budget.check(F, tally)
    return F


if __name__ == '__main__':
    import sys
    t = next(x for x in load(HERE + '/topics.json') if x['slug'] == sys.argv[1]); f = collect(t); save(f'{HERE}/work/{t["slug"]}/facts.json', f); print(json.dumps({k: f[k] for k in f if k != 'topic'}, ensure_ascii=False, indent=1)[:9000])
