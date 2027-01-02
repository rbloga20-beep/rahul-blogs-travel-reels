"""The itinerary PDF, from the same facts as the video. No photo credits inside (Rahul's rule), small file."""
import html, os, shutil, subprocess, sys
from PIL import Image
from net import *
from hindi import inr, MON
from plan import runs

CSS = """@font-face{font-family:B;src:url("fonts/Baloo2-Variable.ttf");font-weight:400 800}
@page{size:A4;margin:0}*{box-sizing:border-box}
body{margin:0;font-family:B;font-weight:500;color:#14204a;font-size:13.5pt;line-height:1.45;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.p{width:210mm;height:297mm;padding:15mm 15mm 18mm;position:relative;overflow:hidden;page-break-after:always;background:#fff}.p:last-child{page-break-after:auto}
h1{font-size:46pt;line-height:1.05;margin:0;font-weight:800}h2{font-size:24pt;line-height:1.15;margin:0 0 5mm;font-weight:800;color:AA}h3{font-size:15.5pt;line-height:1.2;margin:0 0 1mm;font-weight:800}
.hero{height:140mm;margin:-15mm -15mm 10mm;background-size:cover;background-position:center 55%;position:relative}.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(transparent 35%,rgba(10,16,40,.85))}
.hero div{position:absolute;left:15mm;right:15mm;bottom:9mm;color:#fff;z-index:1}.sub{font-size:17pt;font-weight:700;color:BB}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:5mm}.box{border:.7mm solid #d8deea;border-radius:4mm;padding:4mm 5mm;background:#f8fafd}.box.y{background:#fff7d9;border-color:#f3d66a}.box.r{background:#ffeff0;border-color:#f2b6bc}
ul{margin:1mm 0 0;padding-left:5.5mm}li{margin:.6mm 0}table{width:100%;border-collapse:collapse}td,th{padding:2.1mm 3mm;border-bottom:.3mm solid #d8deea;text-align:left}
th{background:AA;color:#fff;font-weight:700}td:last-child,th:last-child{text-align:right;font-weight:700;white-space:nowrap}tr.t td{background:#fff1b8;font-weight:800;font-size:14.5pt;border:0}
.day{display:grid;grid-template-columns:46mm 1fr;gap:6mm;margin-bottom:6mm;break-inside:avoid}.im{height:46mm;border-radius:4mm;background-size:cover;background-position:center}
.n{display:inline-block;background:BB;border-radius:10mm;padding:.3mm 4mm;font-size:12pt;font-weight:800;margin-bottom:1mm}
.f{position:absolute;left:15mm;right:15mm;bottom:7mm;display:flex;justify-content:space-between;font-size:9.5pt;color:#59648a;border-top:.3mm solid #d8deea;padding-top:2mm}.s{font-size:10pt;color:#59648a}.m{margin-top:5mm}"""
E = html.escape
DAYS = dict(Monday='सोमवार', Tuesday='मंगलवार', Wednesday='बुधवार', Thursday='गुरुवार', Friday='शुक्रवार', Saturday='शनिवार', Sunday='रविवार')


def make(F, media, th, W, out):
    t, M, L = F['topic'], F['money'], F.get('rail'); n, D = t['nights'], t['nights'] + 1; T = W + '/pdf'; shutil.rmtree(T, ignore_errors=True); os.makedirs(T + '/fonts'); shutil.copy(HERE + '/assets/fonts/Baloo2-Variable.ttf', T + '/fonts/')

    def img(i, w=460):
        Image.open(f'{W}/src/{i}_pdf.jpg').convert('RGB').resize((w, w), Image.LANCZOS).save(f'{T}/{i}.jpg', quality=76, optimize=True); return f'{i}.jpg'
    box = lambda h, b, c='': f'<div class="box {c}"><h3>{h}</h3>{b}</div>'; ul = lambda x: '<ul>' + ''.join(f'<li>{i}</li>' for i in x) + '</ul>'
    tb = lambda rows: '<table>' + ''.join(('<tr class="t">' if r[0] == 'कुल' else '<tr>') + (f'<th>{r[0]}</th><th>{r[1]}</th>' if i == 0 else f'<td>{r[0]}</td><td>{r[1]}</td>') + '</tr>' for i, r in enumerate(rows)) + '</table>'
    span = lambda m: ', '.join(MON[a] if a == b else f'{MON[a]} से {MON[b]}' for a, b in runs(m)); P = []; month = F['month']; c1, c2 = M['cities_en'] or ('', ''); fly = bool(M['flight']); r100 = lambda v: inr(round(v / 100) * 100)
    P.append(f'<div class="hero" style="background-image:url({img(media["clips"][0]["id"], 900)})"><div><h1>{E(t["name"])}</h1><span class="sub">{D} दिन की पूरी Itinerary</span></div></div><div class="grid">'
             + box('एक नज़र में', ul([f'{D} दिन, {n} रातें', f'सबसे अच्छा मौसम: {span(F["good"])}'] + ([f'बारिश से परेशानी: {span(F["rain"])}'] if F['rain'] else []) + ([f'Airport से दूरी: करीब {F["air_km"]} km'] if fly and not t.get('trips') else []) + ([f'Railway station: {L["station"]}, करीब {L["road"]} km'] if L else [])))
             + box('खर्चा, एक इंसान का', ul(([f'Train समेत ({L["base"]["city"]} से, Sleeper): <b>{inr(M["round"])} के आसपास</b>'] + ([f'{M["home"]} से Flight लेकर: {inr(M["by_air"])} के आसपास'] if fly else []) if L else [f'Flight समेत: <b>{inr(M["round"])} के आसपास</b>']) + [f'आने-जाने के बिना: {inr(M["land"])} के आसपास', 'कमरा 2 लोगों में बाँटकर']), 'y') + '</div>'
             + box('ये PDF कैसे इस्तेमाल करें', f'Phone में save कर लो। पहले checklist पूरी करो, फिर दिन के हिसाब से चलो। दाम {month} में देखे गए हैं और बदलते रहते हैं, इसलिए booking से पहले एक बार ज़रूर देख लेना।', 'm'))
    if L:
        P.append(f'<h2>{"पहला option: " if fly else ""}Train ({L["station"]} तक)</h2><table><tr><th>शहर</th><th>सबसे तेज़ train</th><th>Sleeper</th><th>3AC</th></tr>' + ''.join(f'<tr><td>{r["city"]}</td><td>{r["fast"] + " घंटे" if r["fast"] else "-"}</td><td><b>{inr(r["sl"])}</b></td><td>{inr(r["ac"])}</td></tr>' for r in L['table'])
                 + f'</table><p class="s">एक तरफ़ का लगभग किराया, एक इंसान का, सीधी train का ({month}). Superfast, Vande Bharat और Tatkal का किराया ज़्यादा होता है। Train का समय और seat IRCTC पर देख लेना। Trip के {D} दिन में train का सफ़र शामिल नहीं है।</p>'
                 + box(f'{L["station"]} से {E(t["name"])}', t['last']['pdf'] if t.get('last') else f'करीब {L["road"]} km। Bus या शेयर taxi मिल जाती है।' if L['road'] > 15 else 'Station पास ही है, auto या taxi से पहुँच जाओगे।', 'm')
                 + box('Seat जल्दी book करो', 'Sleeper की confirm seat जल्दी भर जाती है। IRCTC पर booking 60 दिन पहले खुलती है।', 'm y'))
    P.append((f'<h2>{"दूसरा option: " if L else ""}Flight कहाँ से सस्ती मिलेगी</h2>' + tb([('शहर', 'आना-जाना, लगभग')] + [(c, f'{r100(a)}-{r100(b)[1:]}') for c, a, b in M['table'][:8]])
             + f'<p class="s">ये {month} में दिखे किराए हैं। सबसे सस्ते {c1} और {c2} से मिले। तारीख के हिसाब से बदलते हैं। अपने शहर से वहाँ तक का किराया अलग से जोड़ना।</p>' if fly else '')
             + '<h2 class="m">जाने से पहले की checklist</h2>' + tb([('काम', 'कब'), ('☐ Flight या train book करो' if fly else '☐ Train की seat book करो', '1-2 महीने पहले'), ('☐ Hotel या homestay book करो', '3-4 हफ़्ते पहले'), ('☐ मौसम और रास्ते की खबर देखो', '1 हफ़्ता पहले'), ('☐ जगहों का समय और ticket दोबारा देखो', '2-3 दिन पहले'), ('☐ Aadhaar/ID, ticket और booking phone में रखो', 'निकलने से पहले')] if t.get('country', 'India') == 'India' else
             [('काम', 'कब'), ('☐ Passport देखो: कम से कम 6 महीने valid', 'सबसे पहले'), ('☐ Visa या e-visa का नियम official site पर देखो', '1-2 महीने पहले'), ('☐ Flight book करो', '1-2 महीने पहले'), ('☐ Hotel book करो', '3-4 हफ़्ते पहले'), ('☐ Forex card या थोड़ा cash, travel insurance', '1 हफ़्ता पहले'), ('☐ Passport, visa, ticket और booking की copy phone में', 'निकलने से पहले')]))

    def tick(s):
        if s.get('price'): return f'{s.get("fee_en", "Ticket")}: करीब {inr(s["price"])}'
        if s['ticket'] == 'free': return 'Entry free'
        if s['ticket'] == 'inside': return 'अलग ticket नहीं, पिछली जगह के ticket में शामिल'
        if s.get('single'): return f'Ticket: करीब {inr(s["single"])} (एक ही जगह लिखा मिला, gate पर देख लेना)'
        if s.get('note'): return s['note']
        return 'Ticket है या नहीं, gate पर या official site पर देख लेना'
    spare = [c['id'] for c in media['clips'][1:] + media['clips'][:1]]; cards = []; k = 0
    for i, d in enumerate(F['days'], 1):
        sp = d['spots']; pic = next((s['pic']['id'] for s in sp if s.get('pic')), None)
        if not pic: pic = spare[k % len(spare)]; k += 1
        li = []; g = d.get('leg')
        if g: li.append(f'{E(g["start"])} से {E(d["city"])}: {E(g["screen"])}, करीब {inr(g["inr"])}')
        for s in sp: li += [f'<b>{E(s["en"])}</b>' + (f': {E(s["line"])}' if s['line'] else ''), tick(s)] + ([f'{DAYS[s["closed"]["day"]]} को बंद रहता है'] if s.get('closed') and s['closed']['day'] in DAYS else [])
        if i == D and F.get('back'): li.append(f'{E(F["back"]["screen"])}, करीब {inr(F["back"]["inr"])}')
        if i == D: li.append('फिर घर वापसी')
        cards.append(f'<div class="day"><div class="im" style="background-image:url({img(pic)})"></div><div><b class="n">दिन {i}{", " + E(d["city"]) if d.get("city") else ""}</b><h3>{E(" + ".join(s["en"] for s in sp))}</h3>{ul(li)}</div></div>')
    for a in range(0, len(cards), 3): P.append(f'<h2>दिन {a + 1}' + (f' से {min(a + 3, D)}' if min(a + 3, D) > a + 1 else '') + '</h2>' + ''.join(cards[a:a + 3]))
    P.append('<h2>पूरा budget, एक इंसान का</h2>' + tb([(f'खर्चा ({D} दिन, {n} रात)', 'लगभग'), ((f'{L["base"]["city"]} से train, Sleeper, आना-जाना', inr(M['go_sum'])) if L else (f'{M["home"]} से flight, आना-जाना', inr(M['go_sum']))), (f'{n} रात होटल ({inr(M["room"])} का कमरा, आधा हिस्सा)', inr(M['stay_sum'])), (f'खाना, {D} दिन', inr(M['food_sum'])), ((f'Taxi, {t["move_en"]}' if t.get('move_en') else 'शहर में घूमना और एक शहर से दूसरे शहर जाना' if any(x.get('leg') for x in F['days']) else f'बस, ऑटो, शेयर टैक्सी ({"station" if L else "airport"} समेत)'), inr(M['move_sum'])), ('जगहों के ticket', inr(M['tickets'])), ('कुल', inr(M['round']))])
             + f'<p class="s">यह {month} के दामों से निकाला अनुमान है। Shopping, अपनी निजी गाड़ी या taxi' + (' और train में खाने का खर्चा' if L else ', और आपके शहर से वहाँ तक का किराया') + (f' इसमें नहीं है। {M["home"]} से flight लोगे, तो कुल करीब {inr(M["by_air"])}।' if L and fly else ' इसमें नहीं है।') + f'</p><div class="grid m">'
             + box('ध्यान रखना', ul([E(x['say']) for x in F['tips']] or ['जाने से पहले मौसम देख लेना']), 'r') + box('ज़रूर खाना', ul([E(f['en']) for f in F['foods'][:2]]), 'y') + '</div><div class="grid m">'
             + (box('Emergency number', ul(['सब के लिए एक number: <b>112</b>', 'Ambulance: <b>108</b>'])) + box('Tourist helpline', ul(['<b>1363</b> (24 घंटे, भारत सरकार)'])) if t.get('country', 'India') == 'India' else
                box('मुसीबत में', ul([f'{E(t["country"])} में Indian Embassy का number phone में save कर लो', 'Passport खो जाए: पहले police report, फिर embassy'])) + box('भारत सरकार की मदद', ul(['MADAD portal: <b>madad.gov.in</b>', 'विदेश में भारतीयों की शिकायत और मदद के लिए']))) + '</div>'
             + '<div class="box m y" style="text-align:center"><h3>ये PDF काम आई?</h3>उस दोस्त को भेजो जो साथ जाने वाला है, और अगली guide के लिए <b>@rahulblogsyt</b> को follow रखो।</div>')
    x = f'<!doctype html><html lang="hi"><head><meta charset="utf-8"><title>{E(t["name"])} {D} Day Itinerary - Rahul Blogs</title><style>{CSS.replace("AA", th["a"]).replace("BB", th["b"])}</style></head><body>'
    for i, p in enumerate(P): x += f'<section class="p">{p}<div class="f"><span>Rahul Blogs · @rahulblogsyt</span><span>{i + 1} / {len(P)}</span></div></section>'
    open(T + '/i.html', 'w', encoding='utf-8').write(x + '</body></html>')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome'); g = b.new_page(); g.goto('file:///' + (T + '/i.html').replace('\\', '/').lstrip('/')); g.evaluate('document.fonts.ready.then(()=>1)')
        full = lambda: g.evaluate("[...document.querySelectorAll('.p')].map((s,i)=>{const f=s.querySelector('.f').getBoundingClientRect().top;return [i+1,Math.round(Math.max(...[...s.children].filter(e=>!e.matches('.f')).map(e=>e.getBoundingClientRect().bottom))-f)]}).filter(a=>a[1]>0)")
        bad = full()
        for z in (.97, .94, .91, .88):                              # a page a little too full is set slightly smaller instead of losing the whole reel
            if not bad: break
            for a in bad: g.evaluate("([i,z])=>[...document.querySelectorAll('.p')[i-1].children].forEach(e=>{if(!e.matches('.f'))e.style.zoom=z})", [a[0], z])
            bad = full()
        if bad: raise RuntimeError(f'PDF page too full: {bad}')
        g.pdf(path=out + '.tmp', prefer_css_page_size=True, print_background=True); b.close()
    import pymupdf
    d = pymupdf.open(out + '.tmp'); pages = len(d); d.save(out, garbage=3, deflate=True, use_objstms=1); d.close(); os.remove(out + '.tmp'); size = os.path.getsize(out)
    if pages != len(P) or size > 2_500_000: raise RuntimeError(f'PDF: {pages} pages, {size} bytes')
    print(f'  PDF {pages} pages, {size // 1024} KB'); return pages


if __name__ == '__main__':
    W = f'{HERE}/work/{sys.argv[1]}'; make(load(W + '/facts.json'), load(W + '/media.json'), load(HERE + '/themes.json')[int(sys.argv[2])], W, W + '/itinerary.pdf')
