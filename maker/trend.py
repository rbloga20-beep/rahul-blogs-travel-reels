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
ALSO = {'uae': ['dubai', 'abu dhabi'], 'dubai': ['uae'], 'japan': ['tokyo', 'kyoto', 'osaka'], 'nepal': ['kathmandu', 'pokhara'], 'philippines': ['manila', 'cebu', 'boracay'], 'maldives': ['male'], 'krabi': ['phi phi'], 'hanoi': ['ha long'], 'srinagar': ['srinagar', 'gulmarg', 'pahalgam', 'sonamarg'],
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


LAND = """Plan a first trip of one Indian to {c} (country). People in India are asking for it now.
Return JSON {{"name":"{c} as Indians call it, max 14 characters","hi":"the same in Devanagari","cities":[{{"name":"city or island, English","hi":"in Devanagari","nights":3,"voy":"title of its English Wikivoyage page"}}],"iata":"airport of the FIRST city with flights from India","airport":"title of that airport's English Wikipedia article","air_hi":"the first city in Devanagari"}}
2 to 4 cities, the ones Indian first-time visitors really go to, the arrival city first, then the most visited next; each 2 or 3 nights."""
SHORT = {'United Kingdom': 'UK', 'United States': 'USA', 'Czech Republic': 'Czechia'}
MODE = dict(train=('ट्रेन', 'Train', 'train'), bus=('बस', 'Bus', 'bus'), ferry=('फ़ेरी', 'Ferry', 'bus'), flight=('फ़्लाइट', 'Flight', 'plane'))


def way(a, b):
    """Usual way between two cities: mode, hours and the one-way fare in rupees, from Rome2Rio."""
    u = 'https://www.rome2rio.com/s/' + '/'.join(urllib.parse.quote(x.replace(' ', '-')) for x in (a, b)); x = text(get(u, tries=2, timeout=25) or ''); R = []
    for m in re.finditer(r'"> (train|bus|plane|ferry|car ferry)\b([^₹]{0,90}?)(?:(\d+)h)? ?(?:(\d+)m)? ₹([\d,]+)–([\d,]+)', x):
        h = int(m[3] or 0) + int(m[4] or 0) / 60; lo, hi = (int(v.replace(',', '')) for v in m.group(5, 6))
        if .3 <= h <= 14 and 50 <= lo <= hi <= 25000 and hi <= 5 * lo: R.append(dict(mode={'plane': 'flight', 'car ferry': 'ferry'}.get(m[1], m[1]), h=max(1, round(h)), amt=int(round((lo + hi) / 2 / 50) * 50), src=u, t=h))
    land = sorted((q for q in R if q['mode'] != 'flight'), key=lambda q: q['t']); air = [q for q in R if q['mode'] == 'flight']
    return land[0] if land and (land[0]['t'] <= 8 or not air) else air[0] if air else None          # by land up to eight hours, else by air


def wiki(site, title, props='extracts'):
    x = get(f'https://en.{site}.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', prop=props, explaintext=1, format='json', redirects=1, titles=title)), UA_BOT, tries=2)
    return next(iter(json.loads(x or '{}').get('query', {}).get('pages', {}).values()), {})


def hindi_name(title, guess):
    """The Hindi name Wikipedia uses; the AI's only when there is none (it once wrote "Swarg" for Switzerland)."""
    x = get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', prop='langlinks', lllang='hi', redirects=1, format='json', titles=title)), UA_BOT, tries=2)
    n = (next(iter(json.loads(x or '{}').get('query', {}).get('pages', {}).values()), {}).get('langlinks') or [{}])[0].get('*', ''); n = re.sub(r'\s*[(,].*', '', n).strip()
    return n if n and not re.search('[a-zA-Z]', n) else guess


def country(c, lines):
    """A whole new country, ready for the maker, or None. The AI only proposes; the code confirms the visa rule (two lists), the pages, the airport, the flights, the daily costs and the fare between the cities."""
    import facts, math, visa
    from hindi import say
    from media import norm as nm
    e = visa.entry(c); C = load(HERE + '/assets/countries.json', {})
    if not e or c not in C: print('  trend:', c, 'visa rule not confirmed' if not e else 'not on the map'); return None
    j = gemini(LAND.format(c=c), temp=.2, check=lambda j: '' if 2 <= len(j.get('cities') or []) <= 4 and all(isinstance(x.get('nights'), int) and 2 <= x['nights'] <= 4 and re.search(r'[\u0900-\u097f]', x.get('hi') or '') for x in j['cities']) and re.fullmatch('[A-Z]{3}', j.get('iata') or '') and re.search(r'[\u0900-\u097f]', j.get('hi') or '') and len(j['name']) <= 16 else 'cities, nights, iata or Devanagari names')
    cs = nm(c).replace(' ', '-'); air = (wiki('wikipedia', j['airport'], 'coordinates').get('coordinates') or [None])[0]; L = []
    if not air: print('  trend:', c, 'airport not found'); return None
    j.update(name=SHORT.get(c, c), hi=hindi_name(c, j['hi'])); fl = facts.flights(j['iata'], nm(j['cities'][0]['name']).replace(' ', '-'))
    if len(fl) < 3 or not all(q.get('second') for q in fl[:2]): print('  trend:', c, 'flight prices not confirmed by two pages'); return None
    A0 = j['cities'][0]['name']

    def look(x):                                                   # everything the maker will need about this city, or None
        s = nm(x['name']).replace(' ', '-'); tx = re.sub(r'\s+', ' ', wiki('wikivoyage', x['voy']).get('extract', '')); b = facts.byt(f'{cs}/{s}', True) if len(tx) >= 4000 else None; h = facts.hotels(s) if b and b['scope'] == 'place' else {}
        w = way(A0, x['name']) if x['name'] != A0 and (h.get('cheap') or h.get('quart')) else None
        if not (h.get('cheap') or h.get('quart')) or (x['name'] != A0 and not w): print('  trend:', c, x['name'], 'left out: page', len(tx), 'costs', b and b['scope'], 'hotel', h.get('cheap') or h.get('quart'), 'way', w and w['mode']); return None
        return dict(slug=s, name=x['name'], hi=hindi_name(x['voy'], x['hi']), nights=x['nights'], byt=f'{cs}/{s}', momondo=s, voy=x['voy']), w
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex: G = list(ex.map(look, j['cities']))
    if not G[0]: return None                                       # the city of arrival must be there
    L = [g for g in G if g][:2]
    if len(L) < 2: return None                                     # abroad = the whole country, never one city
    st = [L[0][0]]; back = None
    if len(L) == 2:
        w = L[1][1]
        if w:
            m = MODE[w['mode']]; h = w['h']; leg = dict(say=f'{m[0]} से, करीब {say(h)} घंटे' if h > 1 else f'{m[0]} से, करीब एक घंटा', screen=f'{m[1]}, {h} घंटे' if h > 1 else f'{m[1]}, 1 घंटा', art=m[2], amt=w['amt'], cur='INR', src=w['src'])
            st.append(dict(L[1][0], leg=leg)); back = dict(leg, say=f'{m[0]} से {st[0]["hi"]} लौटकर', screen=f'{st[0]["name"]} वापस, {m[1]}')
        else: print('  trend:', c, 'way between the cities not confirmed'); return None          # Rahul: abroad the whole country, not one city
    a = (air['lon'], air['lat']); ct = (wiki('wikipedia', st[0]['voy'], 'coordinates').get('coordinates') or [air])[0]; km = 111.2 * math.hypot((a[0] - ct['lon']) * math.cos(math.radians(a[1])), a[1] - ct['lat']) * 1.25; f = st[0]
    t = dict(name=j['name'] if len(st) == 2 else f['name'], hi=j['hi'] if len(st) == 2 else f['hi'], nights=sum(x['nights'] for x in st), iata=j['iata'], air_hi=j['air_hi'], trawell='', byt=f['byt'], momondo=f['momondo'], mom=f['momondo'], voy=c if len(st) == 2 else f['voy'], region=nm(' '.join([x['name'] for x in st] + [c])), slug=cs if len(st) == 2 else f['slug'],
             country=c, visa=c, air=[round(a[0], 3), round(a[1], 3)], air_km=max(3, round(km)), entry=e, found=str(datetime.date.today()), why=lines[:3])
    if len(st) == 2: t.update(stops=st, back=back)
    print('  trend: NEW country', t['name'], [x['name'] for x in st], e['title']); return t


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
    tried = load(FILE, {}).get('tried', {}); today = datetime.date.today()
    for f in far:                                                  # one new country a time; one that could not be confirmed is asked again after six days
        if tried.get(f['name']) and (today - datetime.date.fromisoformat(tried[f['name']])).days < 6: continue
        tried[f['name']] = str(today)
        try: t = country(NAME.get(f['name'], f['name']), f['lines'])
        except Exception as e: print('  trend:', f['name'], 'failed', type(e).__name__, str(e)[:90]); t = None
        if t and t['slug'] not in {x['slug'] for x in T}: add.append(t); break
    fresh.tried = tried; return add, far


NAME = {'London': 'United Kingdom', 'UK': 'United Kingdom', 'England': 'United Kingdom', 'Paris': 'France', 'Zurich': 'Switzerland', 'Istanbul': 'Turkey', 'Rome': 'Italy', 'Cairo': 'Egypt', 'Seoul': 'South Korea', 'Korea': 'South Korea', 'Almaty': 'Kazakhstan', 'Baku': 'Azerbaijan', 'Tbilisi': 'Georgia', 'Colombo': 'Sri Lanka', 'Amsterdam': 'Netherlands'}


UA_BOT = {'User-Agent': 'travel-guide-maker/1.0'}


def refresh(T, save_by, days=3):
    """The newest order. Studied again every three days; when nothing can be read, the last one stays (45 days), then the order of the list."""
    old = load(FILE, {}); age = (datetime.date.today() - datetime.date.fromisoformat(old['date'])).days if old.get('date') else 999
    if age < days: return old
    try:
        sc, why, A, H, G = study(T)
        if sum(map(len, A)) < 60 and len(H) < 20: raise RuntimeError('too little to read')
        add, far = fresh(T, A, H); s2, w2, *_ = (dict(), dict()) if not add else ({t['slug']: 12 for t in add}, {t['slug']: t['why'] for t in add})
        new = dict(date=str(datetime.date.today()), score=dict(sorted({**sc, **s2}.items(), key=lambda x: -x[1])), why={k: v for k, v in {**why, **w2}.items() if v}, abroad_wanted=far, tried=getattr(fresh, 'tried', old.get('tried', {})))
    except Exception as e:
        print('  trend: failed,', str(e)[:120]); return old if age <= 45 else {}

    def change(): N = load(NEW, []); save(NEW, N + [t for t in add if t['slug'] not in {x['slug'] for x in N}]); save(FILE, new)
    save_by(change); return new


if __name__ == '__main__':
    sys.stdout.reconfigure(line_buffering=True); T = [t for t in load(HERE + '/topics.json') if not t.get('hold')] + load(NEW, []); r = refresh(T, lambda c: c(), 0); ab = {t['slug'] for t in T if t.get('country', 'India') != 'India'}
    for n, f in (('ABROAD', lambda s: s in ab), ('INDIA', lambda s: s not in ab)): print(n, [(s, v) for s, v in r.get('score', {}).items() if f(s)][:14])
    print('abroad, not in the list:', r.get('abroad_wanted')); print('new:', [t['name'] for t in load(NEW, [])])
