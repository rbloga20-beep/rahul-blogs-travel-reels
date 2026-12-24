"""Trend agent (Rahul 2026-12-24): finds out where Indians travel and want to travel NOW, and puts the places of the maker in that order.
Free sources, all about India: 1. what people in India type into Google (autocomplete, gl=in), 2. Indian travel news of the last weeks (Google News, India edition).
Only when those say nothing about a place, news about the trending destinations of the whole world count (much less). Result: maker/trend.json."""
import concurrent.futures as cf, datetime, difflib, sys, xml.etree.ElementTree as ET
from net import *
from coords import AIR
from facts import norm
FILE, NEW = HERE + '/trend.json', HERE + '/trend_topics.json'
MON = 'january february march april may june july august september october november december'.split()
# other words people use for a place of the list
ALSO = {'uae': ['dubai', 'abu dhabi'], 'dubai': ['uae'], 'japan': ['tokyo', 'kyoto', 'osaka'], 'nepal': ['kathmandu', 'pokhara'], 'philippines': ['manila', 'cebu', 'boracay'], 'maldives': ['male'], 'krabi': ['phi phi'], 'hanoi': ['ha long'], 'srinagar': ['kashmir', 'gulmarg', 'pahalgam'],
        'leh': ['ladakh', 'leh ladakh'], 'gangtok': ['sikkim'], 'shillong': ['meghalaya', 'cherrapunji'], 'pondicherry': ['puducherry'], 'alleppey': ['alappuzha'], 'varanasi': ['banaras', 'kashi'], 'puri': ['jagannath'], 'coorg': ['kodagu', 'madikeri'], 'ajmer-pushkar': ['pushkar', 'ajmer'],
        'visakhapatnam': ['vizag', 'araku'], 'aurangabad': ['ajanta', 'ellora'], 'munnar': [], 'dharamshala': ['mcleodganj', 'dharamsala'], 'agra': ['taj mahal'], 'chikmagalur': ['chikkamagaluru'], 'tawang': ['arunachal'], 'manali': []}
WHOLE = {'krabi': 'thailand', 'pattaya': 'thailand', 'hanoi': 'vietnam', 'munnar': 'kerala', 'alleppey': 'kerala', 'manali': 'himachal', 'shimla': 'himachal'}          # the country or state counts too, for less


def ask(q):
    try: return json.loads(get('https://suggestqueries.google.com/complete/search?client=firefox&hl=en&gl=in&q=' + urllib.parse.quote(q), tries=2, timeout=15) or '[0,[]]')[1]
    except Exception: return []


def news(q):
    try: R = ET.fromstring(get('https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q=' + urllib.parse.quote(q), tries=2, timeout=20)).findall('.//item')
    except Exception: return []
    return [(x.findtext('title') or '')[:160] for x in R[:30]]


def seeds():
    a, b = MON[datetime.date.today().month - 1], MON[datetime.date.today().month % 12]
    out = ['trip packages from india to ', 'international trip from india to ', 'visa for indians ', 'honeymoon packages from india to ', 'budget international trip from india to ', 'flight tickets from delhi to international ', 'trip cost from india to ', 'is visa required for indians for ', f'{b} trip from india to ', 'solo trip from india to ', 'family trip from india to ', 'how to plan trip from india to ']
    ind = ['tour package from bangalore to ', 'tour package from delhi to ', 'trip from bangalore to ', 'trip from delhi to ', 'train to ', 'places to visit in ', 'best time to visit ', 'hotels in ', 'trip to ', 'road trip from delhi to ', 'road trip from bangalore to ', f'places to visit in {b} ', f'is it good to visit in {a} ', '3 days trip to ', 'budget trip to ', 'homestay in ', 'snowfall in ', 'itinerary for ']
    return [(q, 'out') for q in out] + [(q, 'in') for q in ind]


def hit(names, line): return any(re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', line) for n in names)


def study(T):
    """{slug: score}, the evidence of each, and places people ask for that the list does not have."""
    Q = seeds(); N = ['most searched travel destinations Indians', 'Indian travellers top destinations when:45d', 'Indians travel trend destination when:30d', 'most booked destinations India holidays when:45d', 'domestic tourism tourists rush when:15d', 'Indian tourists arrivals record when:45d', 'visa free Indians travel when:30d', 'MakeMyTrip Skyscanner Booking.com India trends destination when:90d']
    W = ['world top trending tourist destinations when:60d', 'most visited cities world tourists when:90d']
    with cf.ThreadPoolExecutor(5) as ex: A = list(ex.map(lambda q: ask(q[0]), Q)); B = list(ex.map(news, N + W))
    H, G = list(dict.fromkeys(sum(B[:len(N)], []))), list(dict.fromkeys(sum(B[len(N):], [])))
    print(f'  trend: {sum(map(len, A))} searches of people in India, {len(H)} Indian headlines, {len(G)} world headlines')
    sc, why = {}, {}
    for t in T:
        s = t['slug']; own = [norm(x) for x in dict.fromkeys([t['name'], *ALSO.get(s, [])])]; whole = [WHOLE[s]] if s in WHOLE else []; a = b = c = 0; E = []
        for (q, _), L in zip(Q, A):
            for i, x in enumerate(L):
                k = 1 if hit(own, norm(x)) else .4 if whole and hit(whole, norm(x)) else 0
                if k: a += k * (10 - i) / 10; E.append(x); break
        for x in H: k = 1 if hit(own, norm(x)) else .4 if whole and hit(whole, norm(x)) else 0; b += k; E += [x] if k == 1 else []
        for x in G: c += hit(own, norm(x))
        sc[s] = round(3 * a + 2 * min(b, 10) + (.5 if a + b else 1) * min(c, 4), 2); why[s] = E[:4]
    return sc, why, A, H, G


ASK = """These are searches that people in India typed into Google and headlines of Indian news about travel.
List the tourist DESTINATIONS (a town, hill station, island, beach or region where one spends 2 to 6 days, or a country) that Indians want to visit and that are NOT in this list: {have}.
Leave out places that are only mentioned negatively (an accident, a ban, a disaster), big business cities without sights, and whole Indian states.
Return JSON {{"places":[{{"name":"English name","india":true,"lines":[numbers of the lines that name it],"hi":"the name in Devanagari","nights":3,"iata":"nearest airport with flights from Delhi or Bengaluru","air_hi":"that airport's city in Devanagari","station":"Indian Railways code of the nearest main station with direct trains from Delhi or Bengaluru, or null","station_en":"its name","station_hi":"its name in Devanagari","road":km by road from the station to the place,"state":"state in English, lower case","voy":"title of its English Wikivoyage page"}}]}} - at most 8, the most wanted first; an empty list when there is none. nights: 2 for a town, 3 or 4 for a hill area.
{lines}"""


def fresh(T, A, H):
    """Trending Indian places that the list does not have: added when the code can confirm the page, the airport and the trains. Abroad: only noted, because the entry rule must be checked by hand first."""
    import rail
    L = list(dict.fromkeys(sum(A, []))) + H; have = sorted({t['name'] for t in T} | {n for v in ALSO.values() for n in v} | {'Thailand', 'Vietnam', 'Bali', 'Singapore', 'Sri Lanka'})
    try: j = gemini(ASK.format(have=', '.join(have), lines='\n'.join(f'{i}. {x}' for i, x in enumerate(L))), temp=.2, check=lambda j: '' if isinstance(j.get('places'), list) else 'places')
    except Exception as e: print('  trend: no new places today:', str(e)[:90]); return [], []
    add, far = [], []; known = {norm(x) for x in have}
    for p in j['places'][:8]:
        try:
            n = str(p['name']).strip(); real = [L[i] for i in p.get('lines', []) if isinstance(i, int) and 0 <= i < len(L) and hit([norm(n)], norm(L[i]))]
            if norm(n) in known or not real or not re.fullmatch(r"[A-Za-z' -]{3,24}", n): continue
            if not p.get('india'): far.append(dict(name=n, lines=real[:3])); continue
            if len(add) >= 2 or len(real) < 2 or p['iata'] not in AIR or not re.search(r'[\u0900-\u097f]', p['hi']) or not 2 <= int(p['nights']) <= 5: print('  trend: not added', n, len(real), p.get('iata')); continue
            u = 'https://en.wikivoyage.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', prop='extracts', explaintext=1, format='json', redirects=1, titles=p['voy'])); x = ' '.join(v.get('extract', '') for v in json.loads(get(u, UA_BOT, tries=2) or '{}').get('query', {}).get('pages', {}).values())
            if len(x) < 3000 or norm(n).split()[0] not in norm(x): print('  trend: no good page for', n); continue
            slug = norm(n).replace(' ', '-'); st = norm(p['state']).replace(' ', '-'); tr = None
            if p.get('station'):
                rail.TO[slug] = [p['station'], p['station_en'], p['station_hi'], str(int(p['road']))]; r = rail.rail(slug); tr = '|'.join(rail.TO[slug]) if r else None; rail.TO.pop(slug)
            if not tr: print('  trend: trains not confirmed for', n); continue          # Rahul: inside India the train comes first
            add.append(dict(name=n, hi=p['hi'].strip(), nights=int(p['nights']), iata=p['iata'], air_hi=p['air_hi'], trawell=f'{st}/{slug}', byt=f'india/{slug}', momondo=slug, voy=p['voy'], region=norm(p['state']), slug=slug, rail=tr, found=str(datetime.date.today()), why=real[:3])); print('  trend: NEW place', n, real[:2])
        except Exception as e: print('  trend: skipped', str(p)[:60], type(e).__name__, str(e)[:60])
    return add, far


UA_BOT = {'User-Agent': 'travel-guide-maker/1.0'}


def refresh(T, save_by, days=3):
    """The newest order. Studied again every three days; when nothing can be read, the last one stays (45 days), then the order of the list."""
    old = load(FILE, {}); age = (datetime.date.today() - datetime.date.fromisoformat(old['date'])).days if old.get('date') else 999
    if age < days: return old
    try:
        sc, why, A, H, G = study(T)
        if sum(map(len, A)) < 60 and len(H) < 20: raise RuntimeError('too little to read')
        add, far = fresh(T, A, H); s2, w2, *_ = (dict(), dict()) if not add else ({t['slug']: 12 for t in add}, {t['slug']: t['why'] for t in add})
        new = dict(date=str(datetime.date.today()), score=dict(sorted({**sc, **s2}.items(), key=lambda x: -x[1])), why={k: v for k, v in {**why, **w2}.items() if v}, abroad_wanted=far)
    except Exception as e:
        print('  trend: failed,', str(e)[:120]); return old if age <= 45 else {}

    def change(): N = load(NEW, []); save(NEW, N + [t for t in add if t['slug'] not in {x['slug'] for x in N}]); save(FILE, new)
    save_by(change); return new


if __name__ == '__main__':
    sys.stdout.reconfigure(line_buffering=True); T = [t for t in load(HERE + '/topics.json') if not t.get('hold')] + load(NEW, []); r = refresh(T, lambda c: c(), 0); ab = {t['slug'] for t in T if t.get('country', 'India') != 'India'}
    for n, f in (('ABROAD', lambda s: s in ab), ('INDIA', lambda s: s not in ab)): print(n, [(s, v) for s, v in r.get('score', {}).items() if f(s)][:14])
    print('abroad, not in the list:', r.get('abroad_wanted')); print('new:', [t['name'] for t in load(NEW, [])])
