"""Entry rule for Indian passports, read fresh from two independent lists (a daily updated passport index and Wikipedia's table). Both must say the same, else None: a wrong visa rule is worse than no reel."""
import datetime, sys
from net import *
BOT = {'User-Agent': 'travel-guide-maker/1.0'}
CSV = 'https://raw.githubusercontent.com/imorte/passport-index-data/main/passport-index-tidy.csv'
WIKI = 'https://en.wikipedia.org/w/api.php?action=parse&page=Visa_requirements_for_Indian_citizens&prop=wikitext&format=json&redirects=1'
_C = {}


def lists():
    if not _C:
        x = get(CSV, BOT, tries=3) or ''; _C['a'] = {l.split(',')[1]: l.split(',')[2].strip().lower() for l in x.splitlines() if l.startswith('India,') and l.count(',') == 2}
        try: _C['b'] = json.loads(get(WIKI, BOT, tries=3))['parse']['wikitext']['*']
        except Exception: _C['b'] = ''
    return _C['a'], _C['b']


def rule(country):
    """dict(kind, days) or None. kind: free, arrival, eta, before (e-visa or sticker visa, both are taken before the flight)"""
    A, B = lists(); a = A.get(country); m = re.search(r'\{\{flag(?:icon|country)?\|' + re.escape(country) + r'\}\}', B)
    if not a or not m: return None
    row = re.split(r'\n\|-|\|- *\|', re.sub(r'<ref.*?</ref>|<ref[^>]*/>', '', B[m.end():m.end() + 2500], flags=re.S))[0]; s = re.search(r'\{\{\w+\|([^}]*)\}\}', row)
    if not s: return None
    k1 = 'free' if a.isdigit() or a == 'visa free' else dict([('visa on arrival', 'arrival'), ('eta', 'eta'), ('e-visa', 'before'), ('visa required', 'before')]).get(a)
    w = s[1].lower(); k2 = 'free' if 'not required' in w or 'freedom' in w else 'eta' if 'travel auth' in w else 'arrival' if 'arrival' in w and 'evisa' not in w.replace('-', '') else 'before' if 'evisa' in w.replace('-', '').replace(' ', '') or 'required' in w else None
    if not k1 or k1 != k2: return None
    for d, mo, y in re.findall(r"(\d{1,2}) ([A-Z][a-z]{2})[a-z]* (20\d\d)", row):          # "visa required from 1 Jan 2027": a rule about to change is not used
        try:
            if datetime.datetime.strptime(f'{d} {mo} {y}', '%d %b %Y').date() >= datetime.date.today(): return None
        except ValueError: pass
    n = [int(a)] if a.isdigit() else []; n += [int(q) for q in re.findall(r'(\d+) days', row.split('|', 3)[-1])[:1]]
    return dict(kind=k1, days=min(n) if len(n) == 2 else None)


def entry(country):
    r = rule(country)
    if not r: return None
    from hindi import say
    p = dict(doc='और पासपोर्ट, कम से कम छह महीने वैलिड रखो।', doc_screen='Passport 6 महीने valid', src=CSV + ' + Wikipedia, Visa requirements for Indian citizens', checked=str(datetime.date.today()))
    if r['kind'] == 'free': return dict(p, say='इंडियन पासपोर्ट पर घूमने के लिए, वीज़ा नहीं चाहिए।' + (f' {say(r["days"])} दिन तक रुक सकते हो।' if r['days'] else ''), title='Visa नहीं चाहिए', sub=f'{r["days"]} दिन तक' if r['days'] else 'घूमने के लिए')
    if r['kind'] == 'arrival': return dict(p, say='इंडियन पासपोर्ट पर, वीज़ा वहाँ पहुँचकर मिल जाता है।', title='On Arrival मिलता है', sub='Airport पर')
    if r['kind'] == 'eta': return dict(p, say='इंडियन पासपोर्ट पर, जाने से पहले ऑनलाइन मंज़ूरी लेना ज़रूरी है।', title='पहले Online मंज़ूरी', sub='जाने से पहले')
    return dict(p, say='इंडियन पासपोर्ट पर, वीज़ा पहले से लेना ज़रूरी है। ट्रिप से एक दो महीने पहले अप्लाई कर दो।', title='पहले से Visa लो', sub='1-2 महीने पहले')


def still(t):
    """False when the rule written in the list is no longer what the two lists say today (checked before every reel about a place abroad)."""
    if t.get('country', 'India') == 'India' or not t.get('entry'): return True
    r = rule(t['country']); x = t['entry']['title']; k = 'free' if 'नहीं' in x else 'arrival' if 'arriv' in x.lower() else 'before' if 'पहले' in x else None
    return not r or not k or r['kind'] == k or {r['kind'], k} == {'eta', 'before'}


if __name__ == '__main__':
    for t in load(HERE + '/topics.json'):
        if t.get('country', 'India') != 'India': print(t['slug'], rule(t['country']), (t.get('entry') or {}).get('title'), 'OK' if still(t) else 'CHANGED')
    for c in sys.argv[1:]: print(c, lists()[0].get(c), rule(c), (entry(c) or {}).get('say'))
