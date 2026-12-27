"""Viral research + SEO agent (Rahul 2026-12-27). Reads what is really trending in travel right now and writes
  research/latest.json   places, viral videos, competitors, hashtags, what works, our own numbers, and which source answered
  research/seo.json      YouTube title, description, tags and 3 hashtags for every reel that still has to go out
  research/history.json  the place scores of the last 14 days (to see what is rising)
Every number comes from a source of that hour, nothing is guessed: YouTube Data API (views, Shorts, channels), YouTube search suggestions,
Google Trends' own RSS feed (India and its states), Trends24 (X in India), public Instagram/Facebook/X posts that Google News lists,
our own reels. The AI (small free models only) writes suggestions out of these numbers; each must name its evidence. SEO texts need no AI.
usage: python -X utf8 viral.py [--force] [--check]      --check = print, save nothing"""
import collections, concurrent.futures as cf, datetime, email.utils, math, statistics as stat, sys, unicodedata, xml.etree.ElementTree as ET
from net import *
import trend

OUT = ROOT + '/research'; NOW = datetime.datetime.now(datetime.timezone.utc); IST = datetime.timedelta(minutes=330)
LITE = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite']         # never the big models: their 20 answers a day belong to the reel maker
STATES = ['IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-UP', 'IN-GJ', 'IN-WB', 'IN-TN', 'IN-RJ', 'IN-PB', 'IN-HR', 'IN-MP', 'IN-BR', 'IN-TG', 'IN-KL', 'IN-JK', 'IN-HP', 'IN-UT', 'IN-GA', 'IN-AS']
FAR = {'Thailand': ('थाईलैंड', ['bangkok', 'phuket', 'krabi', 'pattaya']), 'Vietnam': ('वियतनाम', ['hanoi', 'da nang', 'danang', 'ha long']), 'Bali': ('बाली', ['ubud', 'indonesia']), 'Singapore': ('सिंगापुर', []), 'Sri Lanka': ('श्रीलंका', ['srilanka', 'colombo'])}
# more countries that Indian travellers ask about; only counted when the text is about travel
MORE = ['Azerbaijan', 'Kazakhstan', 'Uzbekistan', 'Turkey', 'Switzerland', 'France', 'Italy', 'South Korea', 'Malaysia', 'Mauritius', 'Bhutan', 'Egypt', 'Hungary', 'Kenya', 'Oman', 'Hong Kong', 'Australia', 'New Zealand', 'Cambodia', 'Laos', 'Russia', 'Seychelles', 'Iceland', 'Greece', 'Spain', 'Armenia', 'Qatar', 'Saudi Arabia', 'China', 'Philippines']
TRAVEL = re.compile(r"\b(trips?|travel\w*|tours?|tourists?|tourism|itinerary|vacation|holidays?|visa|backpack\w*|places to visit|hill station|explore|flights?|snowfall|road ?trip|ghum\w*|yatra|destinations?)\b|घूम|यात्रा|ट्रिप|पर्यट|बर्फबारी|वीज़ा|वीजा|सैर|#\w*(travel|trip|tourism|tour)\w*", re.I)
SEARCHWORD = set('weather temperature snow snowfall snowfalls today tomorrow live news now tourism tourist tourists trip travel tour hotel hotels flight flights visa places place to visit in for from the of temple beach festival carnival fort lake hill station road traffic mausam barish christmas new year 2027 2026 2028 india train airport मौसम बर्फबारी'.split())
NOISE = re.compile(r"cricket|\bt20i?\b|\bodi\b|\bipl\b|live match|match today|\bscore\b|football|election|murder|breaking news|trailer|teaser|full song|lyrical|gameplay|gta|army|war\b|missile|foodvlog|makeup|recipe", re.I)          # India against Sri Lanka is not a trip
LABEL = {'Srinagar': 'Kashmir (Srinagar)', 'Leh': 'Ladakh (Leh)', 'Gangtok': 'Sikkim (Gangtok)', 'Shillong': 'Meghalaya (Shillong)'}
SCRAP = {'puri': {'puri'}, 'maldives': {'male'}}                  # short names that are also other words
REGION = 'kerala himachal uttarakhand rajasthan karnataka kashmir sikkim meghalaya assam odisha gujarat maharashtra punjab tamilnadu tamil andhra telangana bengal arunachal nagaland mizoram manipur tripura ladakh goa bihar jharkhand chhattisgarh madhyapradesh uttarpradesh northeast southindia northindia europe asia africa america arab'.split()
SRC = {}                                                         # what each source answered this time


def plain(s): return re.sub(r'\s+', ' ', re.sub(r'[^\w\u0900-\u097f#]+', ' ', unicodedata.normalize('NFKC', str(s or '')).lower())).strip()


def places():
    """{shown name: dict(slug, home, names)}; Dubai and UAE are one place here."""
    P = {}
    for t in load(HERE + '/topics.json', []) + load(HERE + '/trend_topics.json', []):
        if t['slug'] == 'uae' or t['name'] == 'Abu Dhabi': continue
        bad = SCRAP.get(t['slug'], set()); names = [plain(t['name']), *(plain(x) for x in trend.ALSO.get(t['slug'], []))]
        P[t['name']] = dict(slug=t['slug'], home=t.get('country', 'India') == 'India', names=[n for n in dict.fromkeys(names) if n not in bad], hi=t['hi'], region=plain(t.get('region', '')))
    for n, (hi, also) in FAR.items(): P[n] = dict(slug=n.lower().replace(' ', '-'), home=False, names=[n.lower(), *also], hi=hi)
    for n in MORE: P.setdefault(n, dict(slug=n.lower().replace(' ', '-'), home=False, names=[n.lower()], hi=''))
    P['Puri']['names'] = ['jagannath puri', 'puri beach', 'puri odisha', 'puri trip']
    for p in P.values(): p['re'] = re.compile(r'(?<![a-z])#?(?:' + '|'.join(re.escape(x).replace(r'\ ', ' ?') for x in p['names']) + r')(?:trip|travel|tourism|tour|diaries|vlog|india)?(?![a-z])' + (f'|{p["hi"]}' if p['hi'] else ''))
    return P


def about(P, s, most=2):
    x = plain(s); L = [n for n, p in P.items() if p['re'].search(x)]
    if 'incredible india' in x: L = [n for n in L if P[n]['home']]          # "not Japan, this is India"
    return L if len(L) <= most else []                             # a list of ten places says nothing about one of them


# ---- YouTube ----
_T = {}


def yt(path, **q):
    if not _T:
        r = urllib.request.urlopen('https://oauth2.googleapis.com/token', urllib.parse.urlencode(dict(client_id=env('YT_CLIENT_ID'), client_secret=env('YT_CLIENT_SECRET'), refresh_token=env('YT_REFRESH_TOKEN'), grant_type='refresh_token')).encode(), timeout=30); _T['t'] = json.load(r)['access_token']
    x = get(f'https://www.googleapis.com/youtube/v3/{path}?' + urllib.parse.urlencode(q), {'Authorization': 'Bearer ' + _T['t']}, tries=2, timeout=30)
    if x is None: raise RuntimeError(f'youtube {path}: no answer')
    return json.loads(x).get('items', [])


def secs(d): m = re.match(r'P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', d or ''); return sum(int(v or 0) * k for v, k in zip(m.groups(), (86400, 3600, 60, 1)))


def details(ids):
    L = []
    for i in range(0, len(ids), 50): L += yt('videos', part='snippet,statistics,contentDetails', id=','.join(ids[i:i + 50]), maxResults=50)
    return L


def tags_in(s): return list(dict.fromkeys(plain(x).replace(' ', '') for x in re.findall(r'#[\w\u0900-\u097f]+', unicodedata.normalize('NFKC', s or ''))))


def travel(title, text): return not NOISE.search(title) and (bool(TRAVEL.search(title)) or len({x.lower() for x in re.findall(r'\w+', ' '.join(m[0] for m in TRAVEL.finditer(text)))}) >= 2)


def youtube(P, want):
    """Videos of the last 30 days that people in India find for our subject, with their real numbers."""
    m1, m2 = (trend.MON[(datetime.date.today().month - 1 + k) % 12] for k in (0, 1)); since = (NOW - datetime.timedelta(days=30)).strftime('%Y-%m-%dT%H:%M:%SZ')
    Q = [('travel guide hindi', 'short'), ('foreign trip from india budget', 'short'), ('trip cost from india', 'short'), (f'places to visit in {m2} india', 'short'), ('sasti foreign trip ghumne', 'short'), ('budget trip india hindi', 'short'), ('international trip from india hindi', 'any'), (f'india travel {m1} trip', 'any'), ('hidden places india travel', 'short'), ('hill station winter trip india', 'short'), ('visa free countries for indians trip', 'short'), ('train journey tourist places india', 'short')]; wide = len(Q)
    Q += [(f'{n} trip', 'short') for n in want]

    def one(q):
        try: return [x['id']['videoId'] for x in yt('search', part='id', q=q[0], type='video', videoDuration=q[1], order='viewCount', publishedAfter=since, regionCode='IN', relevanceLanguage='hi', maxResults=50)]
        except Exception as e: print('  youtube search failed:', q[0], str(e)[:80]); return []
    yt('channels', part='id', mine='true')                         # signs in once, before the searches run side by side
    with cf.ThreadPoolExecutor(5) as ex: F = list(ex.map(one, Q))
    ids = list(dict.fromkeys(sum(F, []))); general = set(sum(F[:wide], [])); V = []
    for v in details(ids):
        s, n = v['snippet'], v['statistics']; age = max(.5, (NOW - datetime.datetime.fromisoformat(s['publishedAt'].replace('Z', '+00:00'))).total_seconds() / 86400); views = int(n.get('viewCount', 0)); text = ' '.join([s['title'], ' '.join(s.get('tags', [])), s.get('description', '')[:600]])
        pl = about(P, s['title'] + ' ' + ' '.join(tags_in(s['title'] + ' ' + s.get('description', ''))[:8]))
        if s['channelId'] == OWN or not secs(v['contentDetails'].get('duration')) or not travel(s['title'], text) or not re.search(r'[\u0900-\u097f]|\bindia|\bhindi|₹|\brs\b|\binr\b', text + s['channelTitle'], re.I): continue       # travel, and made for people from India
        V.append(dict(id=v['id'], title=s['title'], channel=s['channelTitle'], cid=s['channelId'], at=s['publishedAt'], views=views, likes=int(n.get('likeCount', 0)), comments=int(n.get('commentCount', 0)), day=round(views / age), sec=secs(v['contentDetails'].get('duration')), tags=tags_in(s['title'] + ' ' + s.get('description', '')), kw=s.get('tags', [])[:40], places=pl, wide=v['id'] in general))
    C = {}
    c = list(dict.fromkeys(v['cid'] for v in V))
    for i in range(0, len(c), 50):
        for x in yt('channels', part='statistics,snippet', id=','.join(c[i:i + 50]), maxResults=50): C[x['id']] = dict(name=x['snippet']['title'], subs=int(x['statistics'].get('subscriberCount', 0)), country=x['snippet'].get('country', ''))
    for v in V: v['subs'] = C.get(v['cid'], {}).get('subs', 0)
    SRC['YouTube'] = dict(ok=len(V) >= 20, n=len(V), what=f'{len(Q)} searches, {len(ids)} videos of the last 30 days read, {len(V)} fit our subject')
    return V, C


def rivals(V, C):
    """Channels like ours that do well right now: found by the data (travel for Indians), not by a fixed list. Also returns their newest videos, each compared with the usual views of its own channel."""
    G = collections.defaultdict(list)
    for v in V: G[v['cid']].append(v)
    best = sorted(G, key=lambda c: -sum(math.log10(v['day'] + 1) for v in G[c]) * (1 if len(G[c]) > 1 else .6))[:30]

    def look(c):
        try: L = details([x['contentDetails']['videoId'] for x in yt('playlistItems', part='contentDetails', playlistId='UU' + c[2:], maxResults=50)])
        except Exception: return None
        L = [dict(id=v['id'], title=v['snippet']['title'], views=int(v['statistics'].get('viewCount', 0)), at=v['snippet']['publishedAt'], sec=secs(v['contentDetails'].get('duration')), ok=travel(v['snippet']['title'], ' '.join([v['snippet']['title'], v['snippet'].get('description', '')[:400]]))) for v in L]
        if len(L) < 10 or sum(v['ok'] for v in L) < .6 * len(L): return None          # a channel about something else
        day = lambda x: datetime.datetime.fromisoformat(x.replace('Z', '+00:00')); t = sorted(v['at'] for v in L); span = max(1, (day(t[-1]) - day(t[0])).total_seconds() / 86400); med = stat.median(v['views'] for v in L)
        top = max((v for v in L if NOW - day(v['at']) < datetime.timedelta(days=90)), key=lambda v: v['views'], default=max(L, key=lambda v: v['views']))
        for v in L: v['rel'] = v['views'] / max(1, med); v['cid'] = c
        return dict(name=C[c]['name'], id=c, subs=C[c]['subs'], median=round(med), week=round((len(L) - 1) / span * 7, 1), shorts=round(100 * sum(v['sec'] <= 180 for v in L) / len(L)), n=len(L), best=dict(id=top['id'], title=top['title'], views=top['views'])), [v for v in L if v['sec'] <= 185 and NOW - day(v['at']) > datetime.timedelta(days=2)]
    with cf.ThreadPoolExecutor(6) as ex: R = [r for r in ex.map(look, best) if r]
    return sorted((a for a, _ in R), key=lambda a: -a['median']), [v for _, L in R for v in L]


FEATURE = {'cost': ('title में खर्चा या ₹', lambda v: bool(re.search(r'₹|\brs\b|\bcost|budget|kharch|खर्च|price|\binr\b|lakh|sast[ia]|सस्त', v['title'], re.I))), 'number': ('title में दिन या गिनती', lambda v: bool(re.search(r'\b\d{1,2}\s*(days?|din|दिन|places?|tips|things|nights?|hidden|जगह)', v['title'], re.I))),
           'question': ('title में सवाल', lambda v: '?' in v['title'] or bool(re.search(r'\b(how|kaise|kitna|kitne|kya)\b|कैसे|कितन|क्या', v['title'], re.I))), 'emoji': ('title में emoji', lambda v: any(unicodedata.category(c) == 'So' for c in v['title'])), 'hindi': ('title में देवनागरी', lambda v: bool(re.search(r'[\u0900-\u097f]', v['title']))),
           'short_title': ('60 अक्षर से छोटा title', lambda v: len(re.sub(r'#\S+', '', v['title']).strip()) < 60), 'minute': ('1 मिनट से छोटा video', lambda v: v['sec'] <= 60), 'long': ('2 से 3 मिनट का video', lambda v: 120 <= v['sec'] <= 185), 'guide': ('title में guide या itinerary', lambda v: bool(re.search(r'guide|itinerary|गाइड', v['title'], re.I)))}


def works(S):
    """What the stronger Shorts of these channels have in common. Every video is compared with the usual views of its OWN channel (1 = usual), so big channels and rare subjects do not bend the picture. Shown only with 20 videos on both sides, from five channels."""
    R = []
    for k, (hi, f) in FEATURE.items():
        a, b = [v for v in S if f(v)], [v for v in S if not f(v)]
        if min(len(a), len(b)) >= 20 and min(len({v['cid'] for v in x}) for x in (a, b)) >= 5: x, y = stat.median(v['rel'] for v in a), stat.median(v['rel'] for v in b); R.append(dict(key=k, hi=hi, with_=round(x, 2), without=round(y, 2), n=len(a), m=len(b), times=round(x / max(y, .01), 2)))
    H = collections.defaultdict(list)
    for v in S: H[(datetime.datetime.fromisoformat(v['at'].replace('Z', '+00:00')) + IST).hour // 3 * 3].append(v)
    hours = sorted((dict(hour=f'{h}-{h + 3}', rel=round(stat.median(v['rel'] for v in d), 2), n=len(d)) for h, d in H.items() if len(d) >= 20 and len({v['cid'] for v in d}) >= 5), key=lambda x: -x['rel'])
    return sorted(R, key=lambda r: -abs(math.log(max(r['times'], .01)))), hours


# ---- Google Trends, X, public posts ----
def gtrends(P, old):
    """India's trending searches of today (Google's own feed, whole country and states) that belong to travel; earlier ones stay for three days."""
    ns = '{https://trends.google.com/trending/rss}'; R = {}; read = 0

    def one(g):
        try: return g, ET.fromstring(get('https://trends.google.com/trending/rss?geo=' + g, BOT, tries=2, timeout=20)).findall('.//item')
        except Exception: return g, []
    with cf.ThreadPoolExecutor(5) as ex: A = list(ex.map(one, STATES))
    for g, I in A:
        for i in I:
            read += 1; q = plain(i.findtext('title')); hit = about(P, q); rest = [w for w in P[hit[0]]['re'].sub(' ', q).split() if w not in SEARCHWORD] if hit else []; news = ' '.join(x.text or '' for x in i.iter(ns + 'news_item_title'))
            if hit and rest or not hit and not re.search(r'\b(tourism|tourists?|itinerary|snowfall|visa free|hill station)\b|पर्यट|बर्फबारी', q): continue
            if hit and q in P[hit[0]]['names'] and not TRAVEL.search(news) and not re.search(r'snow|weather|मौसम|बर्फ', news, re.I): continue      # the bare name trends for another reason (an election, a match)
            n = int(re.sub(r'\D', '', i.findtext(ns + 'approx_traffic') or '0') or 0); at = email.utils.parsedate_to_datetime(i.findtext('pubDate')).astimezone(datetime.timezone.utc); o = R.get(q)
            if not o: R[q] = dict(q=q, traffic=n, where=[g], at=at.isoformat(), places=hit)
            else: o['traffic'] = max(o['traffic'], n); o['where'] += [g] if g not in o['where'] else []
    for o in old: 
        if o['q'] not in R and NOW - datetime.datetime.fromisoformat(o['at']) < datetime.timedelta(days=3): R[o['q']] = o
    SRC['Google Trends'] = dict(ok=read >= 50, n=len(R), what=f'{read} trending searches of India and {len(STATES) - 1} states read, {len(R)} about travel (last 3 days)')
    return sorted(R.values(), key=lambda o: -o['traffic'])


def xtrends(P):
    h = get('https://trends24.in/india/', BOT, tries=2, timeout=25) or ''; L = list(dict.fromkeys(html.unescape(x).strip() for x in re.findall(r'<a[^>]*trend-link[^>]*>([^<]+)', h)))
    fit = [x for x in L if (about(P, x) and TRAVEL.search(x)) or re.search(r'travel|tourism|snowfall|incredibleindia|पर्यट|बर्फबारी', x, re.I)]
    SRC['X (Twitter)'] = dict(ok=len(L) >= 20, n=len(L), what=f'{len(L)} trends of the last 24 hours in India read, {len(fit)} about travel')
    return fit


def posts(P):
    """Public posts of the last 7 days that Google News lists. They have no view numbers, so only mentions and hashtags are counted; no text or name is kept."""
    ask = {'Instagram': ['site:instagram.com travel india when:7d', 'site:instagram.com/reel trip itinerary when:7d', 'site:instagram.com #travelreels india when:7d', 'site:instagram.com #incredibleindia when:7d', 'site:instagram.com international trip from india when:7d'],
           'Facebook': ['site:facebook.com travel india trip when:7d', 'site:facebook.com places to visit when:7d', 'site:facebook.com घूमने की जगह when:7d', 'site:facebook.com tour package trip when:7d'], 'X': ['site:x.com travel tourism india when:7d', 'site:x.com tourists snowfall when:7d']}
    J = [(k, q) for k, L in ask.items() for q in L]

    def one(j):
        try: return j[0], [x.findtext('title') or '' for x in ET.fromstring(get('https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q=' + urllib.parse.quote(j[1]), tries=2, timeout=25)).findall('.//item')]
        except Exception: return j[0], []
    with cf.ThreadPoolExecutor(4) as ex: A = list(ex.map(one, J))
    R = {}
    for k in ask:
        L = [t for t in dict.fromkeys(sum((x for kk, x in A if kk == k), [])) if TRAVEL.search(t)]; c, h = collections.Counter(), collections.Counter()
        for t in L: c.update(about(P, t, 3)); h.update(set(tags_in(t)))
        R[k] = dict(n=len(L), places=dict(c.most_common(25)), tags=dict(h.most_common(80)))
        name = 'X (Twitter)' if k == 'X' else k
        if k == 'X' and name in SRC: SRC[name]['what'] += f', {len(L)} public travel posts'
        else: SRC[name] = dict(ok=len(L) >= 15, n=len(L), what=f'{len(L)} public travel posts of the last 7 days (mentions and hashtags, no view numbers)')
    return R


def own():
    """Our own reels: YouTube views, Facebook views, Instagram likes (Instagram gives views only with one more permission)."""
    G = load(ROOT + '/guides.json', []); R = [dict(name=g.get('id') or g['country'], yt=g.get('yt_video_id'), fb=g.get('fb_post_id'), ig=g.get('ig_media_id')) for g in G]
    try:
        S = {v['id']: v['statistics'] for v in details([r['yt'] for r in R if r['yt']])}
        for r in R:
            if r['yt'] in S: r['yt_views'], r['yt_likes'] = int(S[r['yt']].get('viewCount', 0)), int(S[r['yt']].get('likeCount', 0))
    except Exception as e: print('  own youtube numbers:', str(e)[:80])
    try:
        B = 'https://graph.facebook.com/v26.0/'; g = lambda p, t: json.loads(get(B + p, {'Authorization': 'Bearer ' + t}, tries=2, timeout=30) or '{}'); t = g(env('FB_PAGE_ID') + '?fields=access_token', env('META_SYSTEM_TOKEN')).get('access_token')
        if t:
            with cf.ThreadPoolExecutor(5) as ex:
                for r, a, b in ex.map(lambda r: (r, g(f'{r["fb"]}?fields=views', t) if r['fb'] else {}, g(f'{r["ig"]}?fields=like_count,comments_count', t) if r['ig'] else {}), R):
                    if 'views' in a: r['fb_views'] = a['views']
                    if 'like_count' in b: r['ig_likes'], r['ig_comments'] = b['like_count'], b.get('comments_count', 0)
    except Exception as e: print('  own meta numbers:', type(e).__name__)
    return [{k: v for k, v in r.items() if k not in ('fb', 'ig')} for r in R]


# ---- putting it together ----
def rank(P, V, G, S, X):
    """0-100 for each place: YouTube views a day (45), what India searches on Google (25), public posts (15), Google suggestions and news of the trend agent (15)."""
    old = load(HERE + '/trend.json', {}).get('score', {}); y, ch, top = collections.Counter(), collections.defaultdict(set), {}
    for v in V:
        if not v['wide']: continue                                  # videos found by asking for the place itself would favour our own places
        for n in v['places']:
            y[n] += v['day'] / len(v['places']); ch[n].add(v['cid'])
            if n not in top or v['day'] > top[n]['day']: top[n] = v
    g, s = collections.Counter(), collections.Counter()
    for o in G:
        for n in o['places']: g[n] = max(g[n], o['traffic'])
    for k in S.values(): s.update(k['places'])
    part = lambda c, n: math.log10(c[n] + 1) / math.log10(max(c.values(), default=0) + 1) if c.get(n) else 0; tr = max(old.values(), default=0) or 1; R = []
    for n, p in P.items():
        if not (y[n] or g[n] or s[n]): continue
        a = dict(yt=45 * part(y, n) * min(1, .5 + len(ch[n]) / 6), google=25 * min(1, math.log10(g[n] + 1) / 4.3), social=15 * part(s, n), search=15 * old.get(p['slug'], 0) / tr)
        R.append(dict(name=n, label=LABEL.get(n, n), slug=p['slug'], home=p['home'], score=round(sum(a.values()), 1), parts={k: round(v, 1) for k, v in a.items()}, yt_day=round(y[n]), channels=len(ch[n]), google=g[n], posts=s[n], top={k: top[n][k] for k in ('id', 'title', 'channel', 'views', 'day')} if n in top else None))
    return sorted(R, key=lambda r: -r['score'])


BLOCK = re.compile(r'viral|trend|fyp|foryou|explorepage|shorts?$|reels?|subscribe|youtube|instagram|facebook|vlog|video|follow|like|song|status|india$|love|news|cricket|motivation|comedy|funny|music|food|photo|package|agency|deal|offer|bike|rider|couple|girl|hotel', re.I)


def hashtags(P, V, S):
    """Hashtags of the subject with proof: how many different channels and posts use them now, and the views a day of those videos."""
    H = {}
    for v in V:
        for t in v['tags'][:15]: o = H.setdefault(t, dict(ch=set(), day=0, posts=0, side=collections.Counter())); o['ch'].add(v['cid']); o['day'] += v['day']; o['side'].update({P[x]['home'] for x in v['places']})
    for k in S.values():
        for t, n in k['tags'].items(): H.setdefault(t, dict(ch=set(), day=0, posts=0, side=collections.Counter()))['posts'] += n
    R = []
    for t, o in H.items():
        w = t[1:]; n = len(o['ch']) + o['posts']; pl = [x for x, p in P.items() if p['re'].search(re.sub(r'^#', '', t)) or any(w.startswith(m.replace(' ', '')) for m in p['names'])]
        kind = 'place' if len(pl) == 1 else 'travel' if re.search(r'travel|trip|tour|wander|explore|itinerary|backpack|vacation|holiday|visa|roadtrip|घूम|यात्रा', w) else ''
        if n < 3 or not kind or BLOCK.search(w) or len(w) > 26: continue
        R.append(dict(tag=t, kind=kind, place=pl[0] if len(pl) == 1 else '', channels=len(o['ch']), posts=o['posts'], day=o['day'], home=o['side'][True], away=o['side'][False], score=round(math.log10(o['day'] + 1) * 1.0 + 2.2 * math.log2(n), 2)))
    return sorted(R, key=lambda r: -r['score'])


KEYS = set('trip travel tour guide itinerary plan cost budget kharcha price total from to in india delhi bangalore bengaluru hindi for indians indian with and best time places visit tourist cheap cheapest low full complete detail details expenses expense visa flight days day nights night ticket january february march april may june july august september october november december winter summer solo family first ka ki ke mein me kaise jaye jaaye kitna lagega ghumne jagah kab jana chahiye 2026 2027 2028 5 4 6 7 3 2'.split())


def keywords(P, name, days, V):
    """What people really type into YouTube about this place (its own suggestions, India), only words that are true for our reel."""
    p = P.get(name) or dict(names=[plain(name)]); base = p['names'][0]; Q = [f'{base} {w}'.strip() for w in ('trip', 'travel guide', 'tour', 'trip cost', 'itinerary', 'budget trip', 'trip from', 'trip plan', 'ghumne')]; C = collections.Counter()

    def ask(q):
        try: return json.loads(get('https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=en&gl=in&q=' + urllib.parse.quote(q), tries=2, timeout=15) or '[0,[]]')[1]
        except Exception: return []
    with cf.ThreadPoolExecutor(4) as ex: A = list(ex.map(ask, Q))
    year = {str(NOW.year + (NOW.month >= 12))}; nm = set(' '.join(p['names']).split())
    for L in A:
        for i, x in enumerate(L):
            x = plain(x); w = x.split(); num = [a for a in w if a.isdigit()]
            if not any(re.search(r'(?<![a-z])' + re.escape(m) + r'(?![a-z])', x) for m in p['names']) or len(w) < 2 or len(w) > 8 or any(a not in KEYS and a not in nm for a in w) or (re.search(r'\bto india\b', x)): continue
            if any(a not in year and not (a == str(days) and re.search(a + r' days?\b', x)) for a in num) or re.search(r'\bday trip\b|\bnights?\b|\bvisa\b|\bfamily\b|\bsolo\b|\bfirst\b', x) or any(m in w for m in trend.MON): continue       # only what the reel really holds
            C[x] += (10 - min(i, 9)) / 10
    for v in V:                                                     # the same words in strong videos of the place count too
        if name in v['places']:
            for k in {plain(k) for k in v['kw']} & set(C): C[k] += math.log10(v['day'] + 1) / 4
    SRC.setdefault('YouTube search', dict(ok=False, n=0, what='')); s = SRC['YouTube search']; s['n'] += sum(map(len, A)); s['ok'] = s['n'] >= 30; s['what'] = f'{s["n"]} suggestions of YouTube search in India read'
    return [dict(q=k, w=round(v, 2)) for k, v in C.most_common(14)]


def reel(key, cap):
    """place, days and lowest cost as our own caption states them (the only facts the SEO text may use)"""
    a = cap.split('\n')[0]; m = re.search(r'([\w+&. ]+?) का पूरा \d+ दिन का Guide', a); d = re.search(r'(\d+) दिन', cap); c = re.search(r'₹([\d,]+\d) (?:से शुरू|में)', cap) or re.search(r'जेब में ₹([\d,]+\d)', cap)
    return (m[1].strip() if m else key), int(d[1]) if d else 0, c[1] if c else ''


CAPS = {'from': 'From', 'to': 'to', 'in': 'in', 'for': 'for', 'and': 'and', 'ka': 'ka', 'ki': 'ki', 'ke': 'ke', 'mein': 'mein', 'me': 'me'}


def seo(P, g, V, H, cap):
    """Title, description, tags and three hashtags for one reel, written by code out of the caption's facts and the searches found."""
    key = g['guide'].get('id') or g['guide']['country']; country = g['guide']['country']; short = bool(g.get('tips') or g.get('series')); place = 'Dubai' if country == 'UAE' else country.split(' ')[0] if g.get('series') and country.split(' ')[0] in P else country
    p = P.get(place); name, days, cost = reel(key, cap); K = keywords(P, place, days, V) if p else []; nice = lambda q: ' '.join(CAPS.get(w, w.capitalize()) for w in q.split())
    # three hashtags: the strongest one of the place, a second one of the place when enough people use it, and the travel ones used most for this side (home or abroad)
    mine = [h for h in H if h['place'] == place]; side, other = ('home', 'away') if p and p['home'] else ('away', 'home')
    own_land = lambda t: all(x in (p or {}).get('region', '').replace(' ', '') for x in REGION if x in t) and not any(m.replace(' ', '') in t for n, q in P.items() if n != place for m in q['names'] if len(m) > 3)          # #keralatourism only on a reel of Kerala
    fit = sorted((h for h in H if h['kind'] == 'travel' and own_land(h['tag']) and not (re.search('india|bharat', h['tag']) and not (p and p['home'])) and not (re.search('international|foreign|abroad|visa', h['tag']) and p and p['home'])), key=lambda h: -h['score'] * (.4 + (h[side] + 1) / (h[side] + h[other] + 2)) * (.75 if h['tag'] == '#travel' else 1))
    T = [h['tag'] for h in mine[:1]] or (['#' + re.sub(r'\W', '', place).lower()] if p else []); T += [h['tag'] for h in mine[1:2] if h['channels'] + h['posts'] >= 5]; T += [h['tag'] for h in fit if h['tag'] not in T][:3 - len(T)]; proof = {h['tag']: dict(channels=h['channels'], posts=h['posts'], day=h['day']) for h in H if h['tag'] in T}
    r = dict(key=key, place=place, date=str((NOW + IST).date()), hashtags=T[:3], proof=proof, keywords=K[:8])
    if len(T) < 3: return None
    L = [l for l in cap.split('\n') if not l.startswith('#') and not re.search(r'DM|Follow|फ़ॉलो|Comment', l, re.I)]
    tail = [k['q'] for k in K if len(k['q'].split()) >= 3 and re.search('cost|budget|guide|itinerary|plan|from', k['q'])] or [k['q'] for k in K]; more = [q for q in tail[1:8] if cost and re.search('cost|budget', q) and set(q.split()) > set(tail[0].split())]; tail = [next((z for z in tail if set(z.split()) == set(q.split()) and re.search(r'from \w+$', z)), q) for q in more[:1] + tail]          # "vietnam trip cost from india" also answers "vietnam trip from india"
    if short or not days or not p: r['title'] = None                # tips and packing reels keep their own title
    else:
        a = f'{name} जा रहे हो? {days} दिन का पूरा Guide' + (f', खर्चा ₹{cost} से शुरू' if cost else ''); r['title'] = next((f'{a} | {nice(q)}' for q in tail if len(f'{a} | {nice(q)}') <= 95), a if len(a) <= 95 else None)
    know = [nice(k['q']) for k in K[:3]]; body = re.sub(r'\n{3,}', '\n\n', '\n'.join(L)).strip()
    r['description'] = '\n\n'.join(x for x in [body, f'यह video उनके लिए है जो ये ढूँढ रहे हैं: {", ".join(know)}.' if know and not short else '', '{CTA}', ' '.join(r['hashtags'])] if x)
    tags, n = [], 0
    for t in [k['q'] for k in K] + ([f'{place} trip from india'.lower(), f'{place} travel guide hindi'.lower()] if p and not p['home'] else [f'{place} travel guide hindi'.lower()] if p else ['travel tips hindi']) + ['travel guide in hindi']:
        if t not in tags and n + len(t) + 3 <= 420 and len(tags) < 15: tags.append(t); n += len(t) + 3
    r['tags'] = tags; return r


ADVICE = """You advise the Hindi travel channel Rahul Blogs (cartoon + real footage guide reels of 2 to 3 minutes for Indian travellers, on YouTube Shorts, Instagram and Facebook; small channel).
Below are real numbers measured today, one per line, each with an id. Write 5 suggestions to get more clicks (title, cover, first 3 seconds), more reach and more comments.
Rules: each suggestion must follow from lines you name in "ids" (1 to 3 ids). Use no number that is not in those lines. Do not promise results. At least three suggestions must come from v, c, p or o lines (hook, cover, subject, comments), at most one from w lines; do not suggest what our reels already have. Never suggest copying a video, fake claims, buying views, or several reels of the same place in a row.
Fixed by the owner, do not suggest changing: guides at 7:30 PM, titles start with "X जा रहे हो?", the full guide stays in the reel, Follow + Comment gives the PDF.
Say only what was seen ("ऐसे videos को ... मिले"), never that one thing causes the views; when a line says something works worse, say so honestly. Our reels already have: Devanagari + English titles, a price in the title, 2 to 3 minutes, a designed cover with the place, real photos.
Language: natural everyday Hindi in Devanagari as a friend speaks, common English words (title, views, hook, cover) in Latin letters. "do" is one concrete action for the next reel, one or two short sentences; "why" is one short sentence with the number.
Return JSON {"tips":[{"head":"3 to 6 words","do":"...","why":"...","ids":["..."]}]}
"""


WORDS = {'शॉर्ट्स': 'Shorts', 'टाइटल्स': 'titles', 'टाइटल': 'title', 'थंबनेल': 'thumbnail', 'व्यूज़': 'views', 'व्यूज': 'views', 'वीडियोज़': 'videos', 'वीडियोज': 'videos', 'वीडियो': 'video', 'चैनल': 'channel', 'कमेंट्स': 'comments', 'कमेंट': 'comment', 'बजट': 'budget', 'हुक': 'hook', 'कवर': 'cover', 'ट्रेंडिंग': 'trending', 'ट्रेंड': 'trend', 'रील': 'reel', 'गाइड': 'guide'}


def latin(s):
    for a, b in WORDS.items(): s = re.sub(a + r'(?![\u0900-\u097f])', b, s)
    return s


def advice(R):
    F = {}
    for i, w in enumerate(R['works'][:7]): F[f'w{i}'] = f"Shorts with \"{w['hi']}\": they get {w['with_']} times the usual views of their channel ({w['n']} videos); Shorts without it: {w['without']} times ({w['m']} videos)"
    for i, p in enumerate(R['places'][:8]): F[f'p{i}'] = f"{p['name']}: trend score {p['score']}, {p['yt_day']} YouTube views a day from {p['channels']} channels, Google trending searches {p['google']}, {p['posts']} public posts" + (', our reel is ready and waiting' if p['name'] in R['waiting'] else ', our reel is already posted (do not suggest another one)' if p['name'] in {o['name'] for o in R['own']} else ', we have no reel of it')
    for i, v in enumerate(R['videos'][:10]): F[f'v{i}'] = f"viral: \"{v['title'][:110]}\" {v['views']} views, {v['day']} a day, channel has {v['subs']} subscribers, {v['sec']} seconds"
    for i, c in enumerate(R['rivals'][:6]): F[f'c{i}'] = f"channel {c['name']}: {c['subs']} subscribers, median {c['median']} views, {c['week']} videos a week, {c['shorts']}% up to 3 minutes, best: \"{c['best']['title'][:90]}\" {c['best']['views']} views"
    for i, o in enumerate([o for o in R['own'] if o.get('yt_views') is not None or o.get('fb_views') is not None][-8:]): F[f'o{i}'] = f"our reel {o['name']}: YouTube {o.get('yt_views', 'not there')} views, Facebook {o.get('fb_views', '?')} views, Instagram {o.get('ig_likes', '?')} likes"

    def bad(j):
        L = j.get('tips')
        if not isinstance(L, list) or not 3 <= len(L) <= 6: return 'tips: 5 wanted'
        if sum(any(i[0] == 'w' for i in t.get('ids') or ['w']) for t in L) > 1: return 'more than one tip uses w lines; use v, c, p and o lines'
        for t in L:
            if not all(isinstance(t.get(k), str) and t[k].strip() for k in ('head', 'do', 'why')) or not t.get('ids') or any(i not in F for i in t['ids']): return 'every tip needs head, do, why and existing ids'
            if not re.search(r'[\u0900-\u097f]', t['do']) or not re.search(r'[\u0900-\u097f]', t['why']): return 'do and why must be Hindi in Devanagari'
            have = set(re.findall(r'\d+', re.sub(r'(?<=\d),(?=\d)', '', ' '.join(F[i] for i in t['ids'])))); used = [x for x in re.findall(r'\d+', re.sub(r'(?<=\d),(?=\d)', '', t['do'] + ' ' + t['why'])) if int(x) > 10 and x not in have]
            if used: return f'the number {used[0]} is not in the lines {t["ids"]}'
    try: j = gemini(ADVICE + '\n'.join(f'{k}: {v}' for k, v in F.items()), temp=.4, check=bad, models=[m for m in LITE if m in MODELS])
    except Exception as e: print('  suggestions: none this time,', str(e)[:120]); return None
    return [dict(head=latin(t['head']), do=latin(t['do']), why=latin(t['why']), proof=[F[i] for i in t['ids']]) for t in j['tips']]


def boost(sc, days=3):
    """For the reel maker: the trend agent's scores plus up to 30 points of what is trending this week. Old or missing research changes nothing."""
    R = load(OUT + '/latest.json', {})
    if not R.get('at') or NOW - datetime.datetime.fromisoformat(R['at']) > datetime.timedelta(days=days): return sc
    new = {p['slug']: round(.3 * p['score'], 2) for p in R.get('places', [])}; new.update({'uae': new['dubai']} if 'dubai' in new else {})
    return {s: round(sc.get(s, 0) + new.get(s, 0), 2) for s in {*sc, *new}}


OWN = 'UCGvzSG4Sej15xUbbmEQCxtw'


def main():
    old = load(OUT + '/latest.json', {}); check = '--check' in sys.argv
    if old.get('at') and '--force' not in sys.argv and not check and NOW - datetime.datetime.fromisoformat(old['at']) < datetime.timedelta(hours=5): print('research is still fresh'); return
    P = places(); stock = load(ROOT + '/stock.json', []); G = load(ROOT + '/guides.json', []); k = lambda g: g.get('id') or g['country']; done = {k(g) for g in G if g.get('yt_video_id')}
    late = [g for g in stock if g.get('approved') and g.get('tried') and k(g['guide']) not in done]; wait = [g for g in stock if g.get('approved') and not g.get('tried')]; todo = late + wait
    # YouTube is asked about the places themselves: those whose SEO is oldest first, six a run
    S0 = load(OUT + '/seo.json', {}); nm = lambda g: 'Dubai' if g['guide']['country'] == 'UAE' else g['guide']['country']; want = list(dict.fromkeys(nm(g) for g in sorted(todo, key=lambda g: S0.get(k(g['guide']), {}).get('date', '')) if nm(g) in P))[:6]
    with cf.ThreadPoolExecutor(5) as ex:
        a = ex.submit(youtube, P, want); b = ex.submit(gtrends, P, old.get('google', [])); x = ex.submit(xtrends, P)

        def safe(f, d, name):
            try: return f.result()
            except Exception as e: print('  FAILED', name, type(e).__name__, str(e)[:120]); SRC[name] = dict(ok=False, n=0, what='gave no answer this time'); return d
        V, C = safe(a, ([], {}), 'YouTube'); T = safe(b, old.get('google', []), 'Google Trends'); X = safe(x, [], 'X (Twitter)')
    S = posts(P); H = hashtags(P, V, S)
    if len(V) < 20: print('too few YouTube videos read: the last research stays'); sys.exit(1)
    keep = ('id', 'title', 'channel', 'subs', 'views', 'likes', 'comments', 'day', 'sec', 'at', 'places'); A, S1 = rivals(V, C); W, hours = works(S1); seen = collections.Counter(); top = []
    for v in sorted(V, key=lambda v: -v['day']):
        seen[v['cid']] += 1
        if seen[v['cid']] <= 2: top.append({q: v[q] for q in keep})
    R = dict(at=NOW.isoformat(timespec='seconds'), places=rank(P, V, T, S, X)[:30], videos=top[:15], small=[v for v in top if v['subs'] and v['views'] >= 5 * v['subs'] and v['views'] >= 10000][:8], rivals=A[:10], sample=[len(A), len(S1)], works=W, hours=hours[:4], hashtags=H[:30], google=T[:25], x=X,
             social={a: dict(n=b['n'], places=dict(list(b['places'].items())[:8])) for a, b in S.items()}, own=own(), waiting=[k(g['guide']) for g in wait])
    N = {}
    for g in todo:
        f = f'{ROOT}/guides/{k(g["guide"]).lower()}.txt'
        try: r = seo(P, g, V, H, open(f, encoding='utf-8').read().replace('\r', '').strip())
        except Exception as e: print('  seo', k(g['guide']), type(e).__name__, str(e)[:100]); r = None
        r = r or S0.get(k(g['guide']))
        if r: N[r['key']] = r
    R['late'] = [k(g['guide']) for g in late]; R['tips'] = advice(R) or old.get('tips') or []; R['sources'] = SRC
    D = load(OUT + '/history.json', {}); day = str((NOW + IST).date()); D[day] = {p['name']: p['score'] for p in R['places']}; D = {d: D[d] for d in sorted(D)[-14:]}; prev = [d for d in D if d < day]
    for p in R['places']: p['was'] = D[prev[-1]].get(p['name'], 0) if prev else None
    for n, s in SRC.items(): print(f'  {"ok " if s["ok"] else "NO "} {n}: {s["what"]}')
    print('  places:', [(p['name'], p['score']) for p in R['places'][:12]]); print('  hashtags:', [(h['tag'], h['channels'], h['posts']) for h in H[:14]]); print('  seo for', list(N))
    if check: save(HERE + '/work/research/latest.json', R); save(HERE + '/work/research/seo.json', N); return
    save(OUT + '/latest.json', R); save(OUT + '/seo.json', N); save(OUT + '/history.json', D)


if __name__ == '__main__':
    sys.stdout.reconfigure(line_buffering=True); main()
