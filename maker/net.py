"""Small shared helpers: polite page reading, Gemini with several free models, JSON files."""
import base64, html, json, os, re, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
BROWSER = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36', 'Accept-Language': 'en-IN,en'}
BOT = {'User-Agent': 'TravelGuideFactBot/1.0 (educational travel guides)'}


def env(k, d=''):
    if os.environ.get(k): return os.environ[k].strip().lstrip('\ufeff')
    f = os.path.join(ROOT, '.env')
    if os.path.exists(f):
        for l in open(f, encoding='utf-8-sig'):
            if l.startswith(k + '='): return l.split('=', 1)[1].strip().strip('"\'')
    return d


def get(u, h=BROWSER, tries=3, timeout=45, binary=False):
    """Page as text, or None when the site says no. Waits and retries only when the site is busy."""
    for a in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=timeout).read()
            return r if binary else r.decode('utf-8', 'ignore')
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504): return None
            if a + 1 < tries: time.sleep(min(60, int(e.headers.get('retry-after') or 0) or 6 * (a + 1)))          # no waiting after the last try
        except Exception: time.sleep(3 * (a + 1) if a + 1 < tries else 0)
    return None


def text(h):
    h = re.sub(r'(?s)<(script|style|svg|noscript).*?</\1>', ' ', h or ''); return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


MODELS = [m.strip() for m in env('MAKER_MODELS', 'gemini-3.8-flash,gemini-3.7-flash,gemini-3.6-flash,gemini-3.5-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite').split(',')]
SPENT = set()                                                    # models whose free quota is used up in this run


def gemini(prompt, images=(), check=None, temp=0.7, models=None):
    """Asks for one JSON object. A busy model, a full quota or an answer that fails `check` moves on to the next model."""
    errs = []
    parts = [{'text': prompt}] + [{'inlineData': {'mimeType': 'image/jpeg', 'data': base64.b64encode(i).decode()}} for i in images]
    L = [m for m in (models or MODELS) if m in MODELS] or MODELS
    for i, m in enumerate(L * 3):                                # a busy model is left at once and asked again in the next round
        if m in SPENT: continue
        if i and i % len(L) == 0: time.sleep(45)
        extra = ''
        for a in range(3):
            parts[0]['text'] = prompt + extra
            b = {'contents': [{'role': 'user', 'parts': parts}], 'generationConfig': {'responseMimeType': 'application/json', 'temperature': temp}}
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', data=json.dumps(b).encode(),
                    headers={'Content-Type': 'application/json', 'x-goog-api-key': env('GEMINI_API_KEY')}), timeout=200))
                j = json.loads(''.join(p.get('text', '') for p in r['candidates'][0]['content']['parts'] if not p.get('thought')))
                if isinstance(j, list) and len(j) == 1 and isinstance(j[0], dict): j = j[0]
                bad = check(j) if check else None
                broken = re.search(r'(?:^|[\s"(])([\u0900-\u0903\u093a-\u094f\u0962\u0963][\u0900-\u097f]*)', json.dumps(j, ensure_ascii=False))          # a word cannot start with a vowel sign (ुएनो, ्रामेन)
                if not bad and broken and a < 2: bad = f'the Hindi word {broken[1]} is broken: it starts with a vowel sign'
                if not bad: print(f'   gemini {m} ok'); return j
                errs.append(f'{m}: {bad}'); extra = f'\n\nYour last answer was rejected: {bad}. Fix exactly that and answer again.'; print('  ', m, 'rejected:', str(bad)[:260])
            except urllib.error.HTTPError as e:
                errs.append(f'{m} {e.code}')
                if e.code == 429 and 'PerDay' not in (w := e.read().decode('utf-8', 'ignore')) and 'PerMinute' in w: print('  ', m, 'minute limit, waiting'); time.sleep(40); continue      # only the minute is full, not the day
                if e.code == 429 or e.code in (400, 404): SPENT.add(m); break
                time.sleep(5); break
            except (TimeoutError, OSError) as e: errs.append(f'{m} {type(e).__name__}'); break
            except Exception as e: errs.append(f'{m} {type(e).__name__}'); print('  ', m, type(e).__name__, str(e)[:120]); extra = '\n\nYour last answer did not have the asked JSON shape (a field was missing or null). Answer again with every field.'; time.sleep(4)
    raise RuntimeError('Gemini gave no usable answer: ' + ' | '.join(errs)[-900:])


def load(p, d=None):
    try: return json.load(open(p, encoding='utf-8'))
    except FileNotFoundError: return d


def save(p, x):
    os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(x, open(p + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); os.replace(p + '.tmp', p)
