"""The budget inspector (Rahul 2027-01-02). Goa went out with Rs 1,77,500 for 4 days because the cost page itself was wrong ("$946 a day") and nobody asked whether that can be true.
Four locks, no reel passes without all of them:
  1. sane()    a daily figure of an Indian place far from the average of India is not used at all, the average steps in (at the source, facts.byt)
  2. limits()  fixed upper and lower limits for every row, a sum that adds up (no AI)
  3. check()   two independent estimates of what this trip costs a budget traveller (the AI does not see our figures); a row outside them is replaced and everything is added up again
  4. a strict editor reads the finished table like a viewer: would a budget traveller believe it? No = no reel
The poster (scripts/budget.mjs) looks once more on the evening itself and sends only reels that carry this stamp.
usage: python budget.py --stock   checks every waiting guide from its PDF"""
import concurrent.futures as cf, datetime, re, statistics as st, sys
from net import *

num = lambda s: int(s.replace(",", ""))
ROWS = ('room', 'food', 'local', 'tickets')
INDIA = dict(room=[563, 1446], local=[196, 543], food=[560, 1434], fun=[323, 872])          # budgetyourtrip, average of India, 2026-12-28
# room = a simple room for two, one night; food, local = one person, one day; tickets_day = one person; land_day = everything except the way there
HOME = dict(room=(500, 3500), food=(300, 1300), local=(60, 1300), tickets_day=(0, 1000), land_day=(700, 4000), go=(100, 32000), total_day=(900, 7500))
AWAY = dict(room=(500, 12500), food=(350, 6500), local=(80, 3500), tickets_day=(0, 6000), land_day=(1200, 18000), go=(5000, 130000), total_day=(3000, 40000))


def sane(slug, v, avg=None):
    """Every figure of an Indian place must lie between a third and three times the average of India; one that does not is replaced by that average."""
    if not v: return v
    avg, o = avg or INDIA, dict(v)
    for k in ('room', 'local', 'food', 'fun'):
        if not all(.34 <= a / b <= 2.6 for a, b in zip(v[k], avg[k])) or v[k][0] > v[k][1]: print(f'  BUDGET: {slug} {k} {v[k]} cannot be true (India {avg[k]}), the average counts'); o.update({k: list(avg[k]), 'scope': 'India average', 'url': 'https://www.budgetyourtrip.com/india'})
    return o


def table(F):
    """What the viewer sees, out of the facts."""
    t, M = F['topic'], F['money']; D = t['nights'] + 1; legs = M.get('legs', 0) + M.get('way', 0)
    return dict(name=t['name'], country=t.get('country', 'India'), days=D, nights=t['nights'], go=M['go'], home=M['home'], go_sum=M['go_sum'], trips=sum(x.get('inr', 0) for x in t.get('trips', [])), hand=bool(t.get('hand')), room=M['room'], stay_sum=M['stay_sum'], food=M['food'], food_sum=M['food_sum'], local=M['local'], legs=legs,
                move_sum=M['move_sum'], tickets=M['tickets'], total=M['round'], by_air=M.get('flight_used') and M['land'] + M['flight_used'], stops=[x['name'] for x in t.get('stops', [])], sights=[s['en'] for d in F['days'] for s in d['spots']],
                known=bool(t.get('fees')) and all(s.get('note') or s.get('ticket') in ('free', 'checked', 'two sources', 'inside') for d in F['days'] for s in d['spots']))


def limits(B):
    """The rules without any AI. Returns what is wrong."""
    L = HOME if B['country'] == 'India' else AWAY; D = B['days']; e = []; land = B['total'] - B['go_sum']
    def row(n, v, k):
        lo, hi = L[k]
        if not lo <= v <= hi: e.append(f'{n} Rs {v:.0f} is outside {lo}-{hi}')
    row('room a night', B['room'], 'room'); row('food a day', B['food_sum'] / D, 'food'); row('getting around a day', max(0, B['move_sum'] - B.get('legs', 0)) / D, 'local'); row('tickets a day', B['tickets'] / D, 'tickets_day')
    row('a day without the way there', land / D, 'land_day'); row('the way there and back', B['go_sum'], 'go'); row('a day in all', B['total'] / D, 'total_day')
    if B['go_sum'] + B['stay_sum'] + B['food_sum'] + B['move_sum'] + B['tickets'] != B['total']: e.append('the rows do not add up to the total')
    if abs(B['stay_sum'] - B['room'] * B['nights'] / 2) > 60: e.append('hotel sum is not half the room times the nights')
    return e


GUESS = """You know what trips really cost. An Indian budget traveller (not backpacker-extreme, not luxury: simple clean double room shared by two, local eateries, buses, metro, shared autos or taxis) goes to {name}{stops}, {country}, for {days} days and {nights} nights, in {year}.
Sights of the trip: {sights}.
Give honest low and high figures in Indian rupees as experienced Indian travellers report them. Do not exaggerate in either direction.
Return JSON {{"room":[low,high],"food":[low,high],"local":[low,high],"tickets":[low,high]}}
room = one simple double room for one night, whole room; food = one person, one day; local = one person, one day, local transport inside the place and to these sights (no long journeys between cities); tickets = one person, all entry tickets and usual paid activities of these sights together for the whole trip."""


def guess(B):
    """Two separate estimates by different models; the wider band of both counts, but they must not contradict each other wildly."""
    p = GUESS.format(name=B['name'], stops=f' ({", ".join(dict.fromkeys(B["stops"]))})' if B.get('stops') else '', country=B['country'], days=B['days'], nights=B['nights'], year=datetime.date.today().year, sights=', '.join(B.get('sights') or ['the famous ones']))
    num = lambda x: isinstance(x, (int, float)) and x >= 0
    ok = lambda j: '' if all(isinstance(j.get(k), list) and len(j[k]) == 2 and all(map(num, j[k])) and j[k][0] <= j[k][1] for k in ROWS) else 'four pairs of numbers [low, high] in rupees'
    half = MODELS[1::2] + MODELS[::2]; A = [gemini(p, check=ok, temp=.3), gemini(p, check=ok, temp=.3, models=half)]
    if any(max(sum(a[k]) for a in A) > 4 * max(1, min(sum(a[k]) for a in A)) for k in ('room', 'food')): A.append(gemini(p, check=ok, temp=0))
    return {k: [st.median(a[k][0] for a in A), st.median(a[k][1] for a in A)] for k in ROWS}


def far(B, G):
    """Rows that lie outside the estimates (with some room on both sides, because prices move; a little more for the tickets of a hand-written script, each of them was looked up at the seller)."""
    v = dict(room=B['room'], food=B['food_sum'] / B['days'], local=max(0, B['move_sum'] - B.get('legs', 0)) / B['days'], tickets=B['tickets']); o = {}
    for k in ROWS:
        lo, hi = G[k]; slack = 400 if k == 'tickets' else 250 if k == 'local' else 0; less = dict(tickets=100, local=50).get(k, 0)
        if k == 'local' and B.get('dark'): continue
        if k == 'local' and B.get('trips') and lo * .6 - less <= v[k] + B['trips'] / B['days'] <= hi * 1.3 + slack: continue          # the speedboat of the Maldives stands in the same row: with it the row is right
        if k == 'tickets' and B.get('known') and v[k] < lo: continue                      # every ticket of this trip was checked on its own page: free sights may be cheap
        if v[k] < lo * (.42 if k == 'room' else .6) - less or v[k] > hi * (1.5 if k == 'tickets' and B.get('hand') else 1.3) + slack: o[k] = [round(v[k]), lo, hi]          # rooms: our low figure comes from two hotel sites, the estimates lean to better rooms
    return o


JUDGE = """You are the strict money editor of a Hindi travel page for BUDGET travellers from India. Once a reel said 4 days in Goa cost Rs 1,77,500 and followers were lost. That must never happen again.
This is the cost table of the next reel, one person, room shared by two:
{rows}
For each row below give what an Indian who makes exactly this trip on a budget really pays, as a low and a high figure in rupees (your own knowledge, do not simply copy ours).
Return JSON {{"rows":{{"hotel":[low,high],"food":[low,high],"getting around":[low,high],"tickets":[low,high],"total":[low,high]}}}} - hotel = her or his half for all nights; food, getting around (with the long ways named in the row), tickets and total = the whole trip; total includes the way there."""


def judge(B):
    """The editor names real prices, the code decides: a row is wrong when it is twice as high, or not even half as high, as the prices two editors name. The train fare comes from the railway's own table and is not judged."""
    D = B['days']; n = lambda v: f'Rs {v:,.0f}'
    rows = '\n'.join([f'{B["name"]}, {B["country"]}, {D} days, {B["nights"]} nights' + (f', route {" - ".join(B["stops"])}' if B.get('stops') else ''), f'- {B["go"]} from {B["home"]}, there and back (checked, is right): {n(B["go_sum"])}', f'- hotel: {n(B["room"])} a night for the room, half of it for {B["nights"]} nights: {n(B["stay_sum"])}',
                      f'- food: {n(B["food_sum"] / D)} a day, in all {n(B["food_sum"])}', f'- getting around: in all {n(B["move_sum"])}' + (f' (of this {n(B["legs"])} for the long ways between towns or from the station or airport)' if B.get('legs') else ''), f'- entry tickets and activities: {n(B["tickets"])}', f'TOTAL {n(B["total"])}'])
    ours = {'hotel': B['stay_sum'], 'food': B['food_sum'], 'getting around': B['move_sum'], 'tickets': B['tickets'], 'total': B['total']}; isn = lambda x: isinstance(x, (int, float)) and x >= 0
    ok = lambda j: '' if isinstance(j.get('rows'), dict) and all(isinstance(j['rows'].get(k), list) and len(j['rows'][k]) == 2 and all(map(isn, j['rows'][k])) and j['rows'][k][0] <= j['rows'][k][1] for k in ours) else 'rows with five pairs [low, high]'
    def wrong(j):
        o = {}
        for k, v in ours.items():
            if k == 'tickets' and B.get('known') and v < j['rows'][k][0]: continue
            lo, hi = j['rows'][k]; up, dn = (1.6, .5) if k == 'total' else (2, .42); s = 0 if k == 'total' else 500
            if v > hi * up + s or v < lo * dn - s: o[k] = f'{k}: ours {v:.0f}, real {lo:.0f}-{hi:.0f}'
        return o
    a = wrong(gemini(JUDGE.format(rows=rows), check=ok, temp=0))
    if not a: return []
    b = wrong(gemini(JUDGE.format(rows=rows), check=ok, temp=.2, models=MODELS[1::2] + MODELS[::2]))          # a false alarm is seen once, a real fault twice
    return [a[k] for k in a if k in b]


def stamp(B, G): return dict(ok=True, date=str(datetime.date.today()), total=B['total'], days=B['days'], land=B['total'] - B['go_sum'], home=B['country'] == 'India', guess=G)


def check(F, tally):
    """Before a word is written: the sums of this trip must be believable. Repairs a wrong row with a figure inside the estimates; raises when it stays wrong."""
    M = F['money']; B = table(F); G = guess(B); bad = far(B, G); print('  BUDGET', {k: B[k] for k in ('room', 'food', 'local', 'tickets', 'total')}, 'estimates', G, 'outside:', bad or 'nothing')
    if bad:
        lo_hi = lambda k, v: min(max(v, G[k][0]), G[k][1]); mid = lambda k: (G[k][0] * 2 + G[k][1]) / 3; home = B['country'] == 'India'; mix = lambda k: INDIA[k][0] * .6 + INDIA[k][1] * .4
        if 'room' in bad: M['room'] = int(round(lo_hi('room', 1500 if home else mid('room')) / 100) * 100)
        if 'food' in bad: M['food'] = int(round(lo_hi('food', mix('food') if home else mid('food')) / 50) * 50)
        if 'local' in bad: M['local'] = int(round(lo_hi('local', mix('local') if home else mid('local')) / 50) * 50)
        if 'tickets' in bad: M['fun_sum'] = mid('tickets')
        M['repaired'] = bad; tally(F); B = table(F); print('  BUDGET repaired ->', {k: B[k] for k in ('room', 'food', 'local', 'tickets', 'total')}); bad = far(B, G)
    e = limits(B) + [f'{k}: {v[0]} outside {v[1]}-{v[2]}' for k, v in bad.items()]
    e = e or judge(B)
    if e: raise RuntimeError('budget: ' + '; '.join(e)[:360])
    M['stamp'] = stamp(B, G); print('  BUDGET fine: Rs', B['total'], 'for', B['days'], 'days'); return M['stamp']


def again(F):
    """A sight was changed after the check, so the sums ran once more: the new table must pass too."""
    B, G = table(F), F['money']['stamp']['guess']; e = limits(B) + [f'{k}: {v[0]} outside {v[1]}-{v[2]}' for k, v in far(B, G).items()]
    if e: raise RuntimeError('budget: ' + '; '.join(e)[:360])
    F['money']['stamp'] = stamp(B, G)


def texts(F, caption, pdf):
    """The last look at the finished things: caption and PDF must show the total that was checked, and the table of the PDF must keep the limits by itself."""
    B = read_pdf(open(pdf, 'rb').read(), F['topic']['name'], F['topic'].get('country', 'India')); B['legs'] = F['money'].get('legs', 0) + F['money'].get('way', 0); e = limits(B)
    if B['total'] != F['money']['stamp']['total'] or e: raise RuntimeError(f'budget: the PDF says {B["total"]}, checked was {F["money"]["stamp"]["total"]} {e}')
    T = F['money']['stamp']['total']; w = [num(x) for x in re.findall(r'₹ ?([\d,]+)', caption)]
    if T != F['money']['round'] or not w or any(x != T for x in w): raise RuntimeError(f'budget: caption says {w}, checked was {T}')


def read_pdf(b, name, country):
    """The cost table out of a finished itinerary PDF."""
    import pymupdf
    t = re.sub(r'\s*\n\s*', ' / ', '\n'.join(p.get_text() for p in pymupdf.open(stream=b, filetype='pdf'))); i = t.find('खर्चा (', t.find('पूरा budget')); x = t[i:i + 420]; f = lambda p: (lambda m: num(m[1]) if m else None)(re.search(p, x))
    m = re.search(r'(\d+) दिन, (\d+) रात', x); g = re.search(r'/ (\S+) से (train|flight)', x)
    B = dict(name=name, country=country, days=int(m[1]), nights=int(m[2]), go='Train' if g[2] == 'train' else 'Flight', home=g[1], go_sum=f(r'आना-जाना / ₹([\d,]+)'), room=f(r'\(₹([\d,]+) का कमरा'), stay_sum=f(r'का कमरा[^/]*/ ₹([\d,]+)'), food_sum=f(r'खाना, \d+ दिन / ₹([\d,]+)'),
             move_sum=f(r'खाना, \d+ दिन / ₹[\d,]+ / [^₹]*₹([\d,]+)'), tickets=f(r'ticket / ₹([\d,]+)'), total=f(r'कुल / ₹([\d,]+)'), legs=0, stops=[], sights=[])
    if None in B.values(): raise RuntimeError('cost table of the PDF not read: ' + str({k: v for k, v in B.items() if v is None}))
    B['food'] = B['food_sum'] / B['days']; B['local'] = B['move_sum'] / B['days']; return B


def inspect(B, t=None):
    """A finished reel: limits, two estimates, editor. Returns (stamp, faults)."""
    t = t or {}; B['stops'] = [x['name'] for x in t.get('stops', [])]; B['dark'] = bool(t.get('stops')) or B['move_sum'] / B['days'] > 700; B['legs'] = int(max(0, B['move_sum'] - 450 * B['days'])) if B['dark'] else 0          # the long ways are not listed one by one in the PDF, so there the editor judges the whole sum
    e = limits(B)
    if e: return None, e
    B['known'] = bool(t.get('fees')); G = guess(B); bad = far(B, G)
    low = {k for k, v in bad.items() if v[0] < v[1]}
    if bad and low == set(bad): G = guess(B); bad = {k: v for k, v in far(B, G).items() if k in bad or v[0] > v[2]}          # too dear = out at once (strict, Rahul 2027-01-02); too cheap = only when a second pair of estimates says the same
    e = [f'{k}: {v[0]} outside {v[1]}-{v[2]}' for k, v in bad.items()] or judge(B)
    return (None, e) if e else (stamp(B, G), [])


def stock(put, git):
    """Waiting guides without the stamp are read from their PDF; one that is wrong leaves the queue and is made again."""
    S, T = load(ROOT + '/stock.json', []), {t['name']: t for t in load(HERE + '/topics.json') + load(HERE + '/trend_topics.json', [])}; R = {}
    def one(g):
        n = g['guide']['country']; t = T.get(n, {})
        try: R[g['video']] = (n, *inspect(read_pdf(get(g['guide']['file'], tries=3, timeout=120, binary=True), n, t.get('country', 'India')), t))
        except Exception as e: print('  budget of', n, 'not checked:', str(e)[:200]); return
        print('  BUDGET', n, 'fine' if R[g['video']][1] else 'WRONG: ' + '; '.join(R[g['video']][2]), flush=True)
    with cf.ThreadPoolExecutor(3) as ex: list(ex.map(one, [g for g in S if g.get('approved') and not g.get('tried') and not g.get('series') and not g.get('tips') and not (g.get('budget') or {}).get('ok')]))
    if not R: return R

    def change():
        s, x = load(ROOT + '/stock.json', []), load(HERE + '/state.json')
        for g in s:
            if g['video'] not in R or g.get('tried'): continue
            n, ok, e = R[g['video']]
            if ok: g['budget'] = ok
            else: g['approved'] = False; g['why'] = 'budget: ' + '; '.join(e)[:300]; x['used'] = [u for u in x['used'] if u['name'] != n]
        save(ROOT + '/stock.json', s); save(HERE + '/state.json', x)
    put(git, change, f'budget checked: {len(R)} waiting reels'); return R


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--stock' in sys.argv: stock(lambda git, change, msg: change(), False)
