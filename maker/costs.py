"""Fills maker/costs.json: the daily costs of every place in topics.json, a few seconds apart. Run now and then; figures under 7 days old are skipped."""
import sys
import facts
from net import *
sys.stdout.reconfigure(line_buffering=True)
L = {}
for t in load(HERE + '/topics.json'):
    for x in t.get('stops') or [t]: L.setdefault(x['byt'], t.get('country', 'India') != 'India')
rate = facts.usd(); facts.usd = lambda: rate; ok = 0; bad = []
real = facts.get; facts.get = lambda u, *a, **k: real(u, *a, **dict(k, tries=1))
real_sleep = facts.time.sleep
for s, ab in L.items():
    facts.time.sleep = lambda n: real_sleep(min(n, 2)); v = facts.byt(s, ab); facts.time.sleep = real_sleep
    if v and v['scope'] == 'place': ok += 1
    else: bad.append(s)
    real_sleep(2)
print(ok, 'of', len(L), 'places have figures; none for', bad)
