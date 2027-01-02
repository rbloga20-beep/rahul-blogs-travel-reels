"""Facts -> spoken script + list of scenes. Every price and every number word comes from here (from code), not from the AI.
Four different concepts and eight looks take turns, so two guides in a row never look or start alike; all of them open with how cheap the trip is."""
import re
from hindi import *

METRO = 'United Arab Emirates,Japan,Thailand,Singapore,Malaysia,Philippines,South Korea,Turkey,Azerbaijan,Uzbekistan,Kazakhstan,Georgia,Hong Kong,China,Egypt,France,Italy,Spain,Greece,Hungary,Russia,Qatar,Saudi Arabia,Australia'.split(',')          # 'Metro' was said for Nepal (2026-12-25)
CONCEPTS = ['bill', 'quiz', 'wallet', 'days']
DAYHI = dict(Monday='सोमवार', Tuesday='मंगलवार', Wednesday='बुधवार', Thursday='गुरुवार', Friday='शुक्रवार', Saturday='शनिवार', Sunday='रविवार')
split = lambda x: [w for w in re.split(r'(?<=[,।?!])\s+', x) if w.strip()]
grn, red = (lambda x, s=1: f'<div class="grn" style="font-size:{s}em">{x}</div>'), (lambda x, s=1: f'<div class="red" style="font-size:{s}em">{x}</div>')


def runs(m):
    """[0,1,2,9,10,11] -> [(9,2)]"""
    m = sorted(m); R = []
    for x in m:
        if R and R[-1][1] == x - 1: R[-1][1] = x
        else: R.append([x, x])
    if len(R) > 1 and R[0][0] == 0 and R[-1][1] == 11: R[0][0] = R.pop()[0]
    return R


def concept(turn):
    """Rahul 2026-12-24: the reels built like the Thailand one (map opening, 'जा रहे हो? रुको!', the whole guide) got 376 and 510 likes, the ones
    that open with a price 2 to 20. So four reels of five are 'guide'; every fifth takes one of the older concepts in turn."""
    return CONCEPTS[turn // 5 % 4] if turn % 5 == 3 else 'guide'


def make(F, turn, media):
    t, M = F['topic'], F['money']; n, D, hi, en = t['nights'], t['nights'] + 1, t['hi'], t['name']; con = concept(turn)
    S, SC, PAY = [], [], []
    side = [620]

    def sec(i): S.append([i, []]); side[0] = 650 - side[0]
    def b(x):
        x = x.strip(); x = x if re.search(r'[,।?!]$', x) else x.rstrip('.') + '।'          # a beat must end where the voice pauses (an AI line without a full stop broke Dubai)
        S[-1][1].append(x); return [S[-1][0], len(S[-1][1]) - 1]
    def scene(at, bg, title=None, cards=(), **k):
        s = dict(at=at, bg=bg, x=side[0], titles=[dict(at=at, **title)] if title else [], cards=list(cards), **k); side[0] = 650 - side[0]; SC.append(s); return s
    def card(at, h, st=0, size=76): return dict(at=at, h=h, st=st, size=size)
    toon = lambda n, art='': dict(k='toon', n=n, art=art)
    T = lambda a, b='', badge='': dict(a=a, b=b, badge=badge)
    pay = lambda at, v: PAY.append([at, v])
    R, W = M['round'], (M['round'] // 5000 + 1) * 5000
    if W - R < 1000: W += 5000
    clips = [c for c in media.get('clips', [])]; clip = lambda i: dict(k=clips[i % len(clips)]['kind'], id=clips[i % len(clips)]['id']) if clips else toon(i)
    q = [0]; sf = [0]
    def blur(art):
        if not clips: return toon(sf[0], art)
        # Rahul 2026-12-21: never a blurred photo behind a pin; a sight without its own picture gets a sharp scene of the place, a video when there is one
        # a scenery photo under a sight's name was judged 'wrong place' by the frame check (Srinagar 2026-12-21): a drawn scene of our own instead
        sf[0] += 1; return toon(sf[0], art)
    def badge():
        q[0] += 1; return f'सवाल {q[0]}' if con == 'quiz' else ''

    L = F.get('rail'); GO = 'ट्रेन' if L else 'फ़्लाइट'
    # ---- opening: always the low price
    sec('hook')
    if con == 'guide':
        visa = any(x.get('visa') for x in F['tips']); p0 = ('वीज़ा', 'Visa') if visa else (GO, M['go'])
        a = b(f'{t.get("title_hi", hi)} जा रहे हो?'); c = b('रुको!'); d = b('पहले ये पूरा प्लान देख लो।'); e = b(f'{p0[0]} से लेकर पूरे खर्चे तक, सब बताता हूँ।')
        s = scene(a, dict(k='go'), T(t.get('title', en), 'जा रहे हो?'), [card(c, 'रुको!', 'stamp', 130), card(d, f'{p0[1]} से Budget तक' + red('पूरा Plan', 1.3), 0, 58)], cover=1); s['cards'][0]['end'] = d; s['x'] = -10; side[0] = 620
    elif con == 'wallet':
        a = b(f'जेब में {say(W)}।'); c = b(f'पूरा {hi} घूमेंगे,'); d = b('और पैसे बचेंगे भी!'); e = b(f'{N[D]} दिन, {N[n]} रातें।'); f = b('चलो, हर खर्चा जेब से काटते हैं।')
        scene(a, clip(0), T(inr(W), f'में पूरा {en}'), [card(d, 'पैसे बचेंगे भी!', 'stamp', 110)], cover=1)
        scene(e, clip(1), T(f'{D} दिन, {n} रातें'), [card(f, 'हर खर्चा' + red('जेब से कटेगा'), 1, 84)], open=1)
    elif con == 'bill':
        a = b(f'{say(R)} रुपये में,'); c = b(f'पूरा {hi}?'); d = b('हाँ!'); e = b(f'{N[D]} दिन, {N[n]} रातें।'); f = b('चलो, एक एक खर्चा जोड़कर दिखाता हूँ।')
        scene(a, clip(0), T(inr(R), f'में पूरा {en}?'), [card(d, 'हाँ!', 'stamp', 170)], cover=1)
        scene(e, clip(1), T(f'{D} दिन, {n} रातें'), [card(f, 'एक-एक खर्चा' + grn('जोड़कर देखो'), 1, 84)], open=1)
    elif con == 'quiz':
        a = b(f'{hi} महँगा है?'); c = b('ग़लत!'); d = b(f'{say(R)} रुपये से शुरू,'); e = b(f'{N[D]} दिन, {N[n]} रातें।'); f = b(f'{GO}, होटल, खाना, सब मिलाकर।'); g = b('कैसे? चलो, एक एक सवाल का जवाब देता हूँ।')
        scene(a, clip(0), T(f'{en} महँगा है?', f'सिर्फ़ {inr(R)} से शुरू'), [card(c, 'ग़लत!', 'stamp', 170)], cover=1)
        scene(e, clip(1), T(f'{D} दिन, {n} रातें'), [card(f, f'{M["go"]} + Hotel + खाना' + grn('सब मिलाकर'), 1, 72)], open=1)
    else:
        a = b(f'{N[D]} दिन का {hi} ट्रिप,'); c = b(f'सिर्फ़ {say(R)} रुपये में!'); d = b(f'{GO}, होटल, खाना, सब इसी में।'); e = b('यक़ीन नहीं?'); f = b('चलो, पूरा हिसाब दिखाता हूँ।')
        scene(a, clip(0), T(f'{D} दिन का {en}', f'सिर्फ़ {inr(R)}'), [card(d, f'{M["go"]} + Hotel + खाना', 1, 72)], cover=1)
        scene(e, clip(1), T('यक़ीन नहीं?'), [card(f, 'ये रहा' + grn('पूरा हिसाब'), 1, 92)], open=1)

    def train():
        sec('flight'); r, z = L['base'], L['far']; st = L['station_hi']; c2 = None
        a = b(dict(guide='अब पहुँचना।', quiz='पहुँचें कैसे?', wallet='सबसे पहले, पहुँचना।', bill='पहला खर्चा, पहुँचना।', days='पहले पहुँचना।')[con]); c = b('सबसे सस्ती है, ट्रेन!')
        d = b(f'{r["hi"]} से {st}, स्लीपर करीब {say(r["sl"])} रुपये।'); cs = [card(d, f'{r["city"]} से' + grn(inr(r['sl']), 1.5), 0, 66)]
        if z: e = b(f'और {z["hi"]} से, करीब {say(z["sl"])}।'); cs.append(card(e, f'{z["city"]} से' + grn(inr(z['sl']), 1.5), 0, 66))
        g = b(f'आना जाना, {r["hi"]} से, {say(M["go_sum"])}।'); pay(g, M['go_sum']); b('एसी का किराया, पी डी एफ में मिलेगा।')
        s = scene(a, toon(2, 'train'), T('कैसे पहुँचें?', '', badge()), cs, wipe=1); s['titles'].append(dict(at=c, a='Train सबसे सस्ती', b=f'{L["station"]} तक, Sleeper', badge=''))
        if t.get('last'):                                            # a second train from the station on (Jammu - Srinagar)
            x = t['last']; a = b(f'{st} से, {x["say"]}।'); d = b(f'किराया, करीब {say(x["inr"])} रुपये।')
            scene(a, toon(1, 'train'), T(f'{L["station"]} से {x["to"]}', x['screen']), [card(d, 'एक तरफ़' + grn(inr(x['inr']), 1.5), 1, 66)])
        elif L['road'] > 15:
            a = b(f'{st} उतरकर,'); c = b(f'{hi} करीब {say(L["road"])} किलोमीटर है।'); d = b('बस या शेयर टैक्सी ले लो।')
            scene(a, toon(1, 'bus'), T(f'Station से {en}', f'करीब {L["road"]} km'), [card(d, 'Bus या Taxi', 1)])
        if not M['flight']: return                                 # told by train only
        lo, hh = M['flight']; (c1, c2), (e1, e2) = M['cities'], M['cities_en']
        a = b('जल्दी पहुँचना है, तो फ़्लाइट।'); c = b('दिल्ली या बेंगलुरु से ले सकते हो।'); d = b(f'और इंडिया में सबसे सस्ती मिलती है, {c1} और {c2} से।'); e = b(f'आना जाना, लगभग {rng(lo, hh)} रुपये।')
        s = scene(a, dict(k='map', hot=[d, e1, e2], first=c), T('या फिर Flight', 'Delhi या Bengaluru'), [card(e, 'आना-जाना' + grn(f'{inr(lo)}-{inr(hh)[1:]}', 1.1), 1, 62)], wipe=1); s['x'] = -10; side[0] = 620
        s['titles'].append(dict(at=d, a='सस्ती Flight यहाँ से', b=f'{e1} और {e2}', badge=''))

    def flight():
        if L: return train()
        sec('flight'); lo, hh = M['flight']; c1, c2 = M['cities']; e1, e2 = M['cities_en']
        a = b(dict(guide='फ़्लाइट?', quiz='फ़्लाइट कितने की?', wallet='सबसे पहले, फ़्लाइट।', bill='पहला खर्चा, फ़्लाइट।', days='पहले पहुँचना।')[con]); c = b('दिल्ली या बेंगलुरु से फ़्लाइट ले सकते हो।'); d = b(f'और इंडिया में सबसे सस्ती मिलती है, {c1} और {c2} से।')
        e = b(f'आना जाना, लगभग {rng(lo, hh)} रुपये।'); g = b(f'{M["home_hi"]} से, हम {say(M["go_sum"])} मान लेते हैं।'); pay(g, M['go_sum'])
        s = scene(a, dict(k='map', hot=[d, e1, e2], first=c), T('Flight कहाँ से?', 'Delhi या Bengaluru', badge()), [card(e, 'आना-जाना' + grn(f'{inr(lo)}-{inr(hh)[1:]}', 1.1), 1, 62)], wipe=1); s['x'] = -10; side[0] = 620
        s['titles'].append(dict(at=d, a='सस्ती Flight यहाँ से', b=f'{e1} और {e2}', badge=''))
        km = F['air_km']; hi, en = (t['stops'][0]['hi'], t['stops'][0]['name']) if t.get('stops') else (t['hi'], t['name'])
        if km > 15:
            a = b(f'{t["air_hi"]} उतरकर,' if t['air_hi'] != hi else 'एयरपोर्ट से,'); c = b(f'{hi} करीब {say(round(km, -1))} किलोमीटर है।'); d = b('बस या टैक्सी ले लो।')
            s = scene(a, toon(1, 'bus'), T(f'Airport से {en}', f'करीब {round(km, -1)} km'), [card(d, 'Bus या Taxi', 1)])

    def stay():
        sec('stay'); a = b(dict(guide='होटल?', quiz='रुकने का खर्चा?', wallet='अब होटल।', bill='दूसरा खर्चा, होटल।', days='अब रुकना।')[con]); c = b(f'दो लोगों का सादा कमरा, करीब {say(M["room"])} रुपये रात।'); d = b(f'आधा हिस्सा, {N[n]} रात के {say(M["stay_sum"])}।'); pay(d, M['stay_sum'])
        scene(a, toon(3, 'bed'), T('Hotel', '2 लोग, 1 कमरा', badge()), [card(c, '1 रात' + grn(inr(M['room']), 1.5), 0, 70), card(d, f'{n} रात, आधा हिस्सा' + grn(inr(M['stay_sum']), 1.3), 1, 60)], wipe=1)

    def food():
        fs = F['foods'][:2]; sec('food'); a = b(dict(guide='खाना?', quiz='खाने में क्या?', wallet='अब खाना।', bill='तीसरा खर्चा, खाना।', days='अब खाना।')[con]); c = b(' और '.join(f['hi'] for f in fs) + ', ज़रूर खाना!'); d = b(f'दिन का, करीब {say(M["food"])} रुपये।'); e = b(f'{N[D]} दिन के, {say(M["food_sum"])}।'); pay(e, M['food_sum'])
        m = next((f['pic'] for f in fs if f.get('pic')), None)
        s = scene(a, dict(k=m['kind'], id=m['id']) if m else toon(4, 'thali'), T('खाना', ' + '.join(f['screen'] for f in fs) if len(' + '.join(f['screen'] for f in fs)) < 30 else fs[0]['screen'], badge()), [card(d, '1 दिन' + grn(inr(M['food']), 1.5), 0, 70), card(e, f'{D} दिन' + grn(inr(M['food_sum']), 1.3), 1, 60)], wipe=1)

    def move():
        sec('move'); a = b(dict(guide='और घूमना।', quiz='घूमने का खर्चा?', wallet='अब घूमना।', bill='चौथा खर्चा, घूमना।', days='अब घूमना।')[con]); c = b(t['by_hi'] if t.get('by_hi') else 'बस, ऑटो और शेयर टैक्सी से,' if t.get('country', 'India') == 'India' else 'मेट्रो, बस और टैक्सी से,' if t['country'] in METRO else 'बस और टैक्सी से,'); d = b(f'{"शहर बदलने का किराया भी जोड़कर" if any(x.get("leg") for x in F["days"]) else t.get("move_hi", "सब मिलाकर")}, करीब {say(M["move_sum"])} रुपये।'); pay(d, M['move_sum'])
        scene(a, toon(0, 'boat' if 'boat' in t.get('move_en', '').lower() else 'bus'), T('घूमना', 'Bus + Auto + Shared Taxi' if t.get('country', 'India') == 'India' else t['move_en'] if t.get('move_en') else 'Metro + Bus + Taxi' if t['country'] in METRO else 'Bus + Taxi', badge()), [card(d, f'पूरे {D} दिन' + grn(inr(M['move_sum']), 1.4), 1, 66)], wipe=1)

    def days():
        sec('days'); intro = b(dict(guide='अब देखना क्या है?', quiz=f'{N[D]} दिन में क्या देखें?', wallet='अब रास्ता देखो!', bill='अब घूमना शुरू!', days='अब दिन के हिसाब से देखो!')[con]); first = True
        for i, d in enumerate(F['days'], 1):
            if i == 3 and D > 3: sec('days2')
            if i == 5 and F['days'][0].get('city') and D > 5: sec('days3')
            if i == 1 and d.get('city'): b(f'पहले, {d["city_hi"]}।')
            if d.get('leg'):                                             # country trips: on to the next city
                g = d['leg']; a = b(f'अब चलो, {d["city_hi"]}।'); c = b(f'{g["say"]}।'); e = b(f'किराया, करीब {say(g["inr"])} रुपये।')
                scene(a, toon(2, g['art']), T(f'{g["start"]} से', d['city'], f'दिन {i}'), [card(c, g['screen'], 1, 84), card(e, 'किराया' + grn(inr(g['inr']), 1.5), 0, 66)], wipe=1, day=i)
            for k, s in enumerate(d['spots']):
                a = b(f'{ORD[i]} दिन, {s["hi"]}।' if k == 0 else f'{"फिर" if i % 2 else "और वहीं से"}, {s["hi"]}।'.replace('और वहीं से', 'उसके बाद'))
                c = b(s['line']) if s['line'] else a; cs = []
                if s.get('price'): e = b(f'{s.get("fee_hi", "टिकट")}, करीब {say(s["price"])} रुपये।'); cs.append(card(e, s.get('fee_en', 'Ticket') + grn(inr(s['price']), 1.5), 0, 66))
                elif s['ticket'] == 'free': e = b('और ये फ़्री है।'); cs.append(card(e, 'FREE', 'stamp', 120))
                if s.get('closed') and s['closed']['day'] in DAYHI: e = b(f'{DAYHI[s["closed"]["day"]]} को बंद रहता है।'); cs.append(card(e, f'{s["closed"]["day"]} को बंद', 1, 70))
                m = s.get('pic'); scene(intro if first else a, dict(k=m['kind'], id=m['id']) if m else blur('pin'), T(s['screen'], '', f'दिन {i}' + (f'  ·  {badge()}' if first and con == 'quiz' else '')), cs, wipe=int(k == 0 and i in (1, 3)), day=i); first = False
        e = b(f'फिर {F["back"]["say"]}, घर वापसी!' if F.get('back') else 'फिर घर वापसी!'); c = b(f'सारे टिकट मिलाकर, करीब {say(M["tickets"])} रुपये।'); pay(c, M['tickets'])
        scene(e, toon(1, 'ticket'), T('घर वापसी', ''), [card(c, 'सारे Ticket' + grn(inr(M['tickets']), 1.5), 1, 70)], day=D)

    def season():
        g, r = runs(F['good']), runs(F['rain']); f = lambda x: MHI[x[0]] if x[0] == x[1] else f'{MHI[x[0]]} से {MHI[x[1]]}'; h = lambda x: MON[x[0]] if x[0] == x[1] else f'{MON[x[0]]}-{MON[x[1]]}'
        sec('season'); a = b('अब टाइमिंग।' if con == 'guide' else 'जाएँ कब?'); c = b(' और '.join(f(x) for x in g[:2]) + ', सबसे बढ़िया।'); cs = [card(c, ' + '.join(h(x) for x in g[:2]) + grn('सबसे बढ़िया', 1.1), 0, 70)]
        if r: d = b(f'{f(r[0])}, बारिश से परेशानी हो सकती है।'); cs[0]['end'] = d; cs.append(card(d, h(r[0]) + '<div style="color:#1565c0">बारिश</div>', 0, 74))
        scene(a, dict(k='cal', n=2, good=[c, F['good']], bad=[d, F['rain']] if r else None), T('कब जाएँ?', '', badge()), cs, wipe=1)

    isvisa = lambda x: bool(x.get('visa'))

    def visa():
        v = next((x for x in F['tips'] if isvisa(x)), None)
        if not v: return
        sec('visa'); a = b('सबसे पहले वीज़ा।'); c = b(v['say']); d = b(v['doc'])
        scene(a, toon(0), T('Visa', 'Indian Passport'), [card(c, v['title'], 1, 84), card(d, v['doc_screen'], 0, 70)], wipe=1)

    def tips():
        if con == 'guide':
            L3 = [x for x in F['tips'] if not isvisa(x)]
            if not L3: return
            sec('rules'); a = b(f'{N[len(L3)]} बातें मत भूलना!' if len(L3) > 1 else 'एक बात मत भूलना!')
            for i, x in enumerate(L3):
                c = b((['एक, ', 'दो, ', 'तीन, '][i] if len(L3) > 1 else '') + x['say']); scene(a if i == 0 else c, toon(4) if i % 2 == 0 or not clips else clip(2 + i), T((f'{i + 1}. ' if len(L3) > 1 else '') + x['title'], x['sub']), [card(c, 'ध्यान रहे!', 'stamp', 96)], wipe=int(i == 0))
            return
        if not F['tips']: return
        sec('rules'); a = b('दो बातें याद रखना।' if len(F['tips']) > 1 else 'और एक बात याद रखना।')
        for i, x in enumerate(F['tips']):
            c = b(x['say']); scene(a if i == 0 else c, toon(1, '') if con == 'guide' and not clips else clip(2 + i), T(x['title'], x['sub']), [card(c, 'ध्यान रहे!', 'stamp', 96)] if i == 0 else [], wipe=int(i == 0))

    def total():
        if con == 'guide':                                            # spoken line by line, like the Thailand reel
            sec('total'); a = b('अब पूरा हिसाब!'); b(f'{N[D]} दिन, एक इंसान, कमरा दो लोगों में।'); rows = []
            for hh, en2, v in ((M['go_hi'] if 'go_hi' in M else ('ट्रेन' if L else 'फ़्लाइट'), M['go'], M['go_sum']), ('होटल', f'{n} रात Hotel', M['stay_sum']), ('खाना', 'खाना', M['food_sum']), ('घूमना', 'घूमना', M['move_sum']), ('टिकट', 'Tickets', M['tickets'])):
                rows.append([en2, inr(v), b(f'{hh}, {say(v)}।')])
            c = b(f'कुल, लगभग {say(R)} रुपये!')
            if L and M['flight']: b(f'{M["home_hi"]} से फ़्लाइट लोगे, तो करीब {say(round((M["flight_used"] - M["go_sum"]) / 500) * 500 or 500)} रुपये ज़्यादा।')
            scene(a, dict(k='table', n=5, rows=rows), T('पूरा हिसाब'), [card(c, 'कुल, लगभग' + red(inr(R), 1.6), 1, 66)], wipe=1); return
        sec('total'); rows = [[M['go'], M['go_sum']], ['Hotel', M['stay_sum']], ['खाना', M['food_sum']], ['घूमना', M['move_sum']], ['Tickets', M['tickets']]]
        a = b(dict(guide='अब पूरा हिसाब!', quiz='तो कुल कितना?', wallet='अब जेब देखो!', bill='अब पूरा बिल!', days='अब कुल हिसाब!')[con]); c = b(f'खर्चा, करीब {say(R)} रुपये, एक इंसान का।'); cs = [card(c, 'कुल' + (red if con == 'wallet' else grn)(inr(R), 1.7), 1, 66)]
        if con == 'wallet': d = b(f'और बचे, {say(W - R)}!'); cs[0]['end'] = d; cs.append(card(d, 'बचे' + grn(inr(W - R), 1.7), 1, 66))
        else: b('हो गया ना बजट में?')
        if L and M['flight']: b(f'{M["home_hi"]} से फ़्लाइट लोगे, तो करीब {say(round((M["flight_used"] - M["go_sum"]) / 500) * 500 or 500)} रुपये ज़्यादा।')
        scene(a, dict(k='table', n=0, rows=[[x, inr(v)] for x, v in rows]), T(dict(guide='पूरा हिसाब', quiz='कुल कितना?', wallet='अब जेब देखो!', bill='पूरा बिल', days='कुल हिसाब')[con], '', badge()), cs, wipe=1)

    for f in ([visa] if con == 'guide' else []) + (dict(guide=[season, flight, days, stay, food, move], days=[flight, days, stay, food, move], quiz=[flight, stay, food, days, move], wallet=[flight, stay, food, move, days], bill=[flight, stay, food, move, days])[con]) + ([tips, total] if con == 'guide' else [season, tips, total]): f()
    sec('end'); x = [('जो हर बार प्लान कैंसिल करता है!', 'जो प्लान Cancel करता है'), ('जो हमेशा कहता है, पैसे नहीं हैं!', 'जो कहता है पैसे नहीं हैं'), ('जिसके साथ जाना है!', 'जिसके साथ जाना है'), ('जिसे घूमना सबसे ज़्यादा पसंद है!', 'जिसे घूमना पसंद है')][(turn // 2) % 4]
    if con == 'guide':
        v = any(isvisa(x) for x in F['tips']); v = v and 'नहीं' not in next(x for x in F['tips'] if isvisa(x))['title']; a = b(f'तो पहले {"वीज़ा" if v else "टिकट"}, फिर पैकिंग!'); c = b('वीडियो सेव कर लो, ट्रिप पर काम आएगा।')
        scene(a, clip(4), T(f'पहले {"Visa" if v else "Ticket"}', 'फिर Packing!'), [card(c, 'Video Save कर लो', 1, 84)], wipe=1, open=1)
    else: a = b('वीडियो सेव कर लो।'); c = b(f'और उसको भेजो, {x[0]}'); scene(a, clip(4), T('Video Save कर लो'), [card(c, 'उसको भेजो' + f'<div>{x[1]}</div>', 0, 64)], wipe=1, open=1)
    a = b('और पूरी आइटिनरेरी चाहिए?' if con == 'guide' else 'पूरी आइटिनरेरी चाहिए?'); c = b('मुझे फ़ॉलो करो,'); d = b('और कुछ भी कमेंट कर दो,'); e = b('मैं तुमको पूरी आइटिनरेरी डीएम कर दूँगा!')
    scene(a, toon(1), T('पूरी Itinerary चाहिए?'), [card(c, '1. Follow करो', 1, 104), card(d, '2. कुछ भी Comment करो', 0, 76), card(e, 'PDF आपके DM में!', 'stamp', 92)], open=1)
    script = [[i, ' '.join(x)] for i, x in S]
    # beat -> phrase number (the voice step cuts the text at every comma and full stop)
    at = {}
    for i, x in S:
        k = 0
        for j, y in enumerate(x): at[f'{i}.{j}'] = k; k += len(split(y))
        assert k == len(split(' '.join(x))), i
    return dict(concept=con, turn=turn, start=W if con == 'wallet' else 0, script=script, scenes=SC, pay=[] if con == 'guide' else PAY, at=at)
