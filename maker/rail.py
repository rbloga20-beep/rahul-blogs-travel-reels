"""Train first for places inside India (Rahul's rule, 2026-12-20): direct trains and fares to the station of every place.
Fares come from erail.in's table "Approximate fare", which has no reservation/superfast charges, so a little is added and rounded up."""
import concurrent.futures as cf
from net import *

FROM = [('NDLS', 'Delhi', 'दिल्ली'), ('SBC', 'Bengaluru', 'बेंगलुरु'), ('CSMT', 'Mumbai', 'मुंबई'), ('SC', 'Hyderabad', 'हैदराबाद'), ('MAS', 'Chennai', 'चेन्नई'), ('HWH', 'Kolkata', 'कोलकाता'), ('ADI', 'Ahmedabad', 'अहमदाबाद'), ('PUNE', 'Pune', 'पुणे')]
# place: station code, station name, spoken name, road km from the station to the place
TO = {k: v.split('|') for k, v in {
    'munnar': 'ERS|Ernakulam|एर्नाकुलम|125', 'manali': 'CDG|Chandigarh|चंडीगढ़|295', 'goa': 'MAO|Madgaon|मडगाँव|30', 'jaipur': 'JP|Jaipur|जयपुर|5', 'srinagar': 'JAT|Jammu Tawi|जम्मू|265', 'darjeeling': 'NJP|New Jalpaiguri|न्यू जलपाईगुड़ी|75',
    'udaipur': 'UDZ|Udaipur City|उदयपुर|3', 'rishikesh': 'HW|Haridwar|हरिद्वार|25', 'gangtok': 'NJP|New Jalpaiguri|न्यू जलपाईगुड़ी|120', 'ooty': 'CBE|Coimbatore|कोयंबटूर|85', 'varanasi': 'BSB|Varanasi|वाराणसी|5', 'shillong': 'GHY|Guwahati|गुवाहाटी|100',
    'coorg': 'MYS|Mysuru|मैसूरु|120', 'hampi': 'HPT|Hosapete|होसपेटे|13', 'shimla': 'KLK|Kalka|कालका|90', 'jaisalmer': 'JSM|Jaisalmer|जैसलमेर|2', 'wayanad': 'CLT|Kozhikode|कोझिकोड|75', 'kodaikanal': 'KQN|Kodaikanal Road|कोडाइकनाल रोड|80',
    'alleppey': 'ALLP|Alleppey|अलेप्पी|4', 'amritsar': 'ASR|Amritsar|अमृतसर|3', 'nainital': 'KGM|Kathgodam|काठगोदाम|35', 'mysore': 'MYS|Mysuru|मैसूरु|2', 'agra': 'AGC|Agra Cantt|आगरा|5', 'pondicherry': 'VM|Villupuram|विल्लुपुरम|40',
    'mahabaleshwar': 'PUNE|Pune|पुणे|120', 'puri': 'PURI|Puri|पुरी|2', 'dharamshala': 'PTKC|Pathankot Cantt|पठानकोट|90', 'jodhpur': 'JU|Jodhpur|जोधपुर|3', 'mount-abu': 'ABR|Abu Road|आबू रोड|28', 'mussoorie': 'DDN|Dehradun|देहरादून|35',
    'chikmagalur': 'DRU|Kadur|कडूर|40', 'rameswaram': 'RMM|Rameswaram|रामेश्वरम|2', 'madurai': 'MDU|Madurai|मदुरै|2', 'gokarna': 'GOK|Gokarna Road|गोकर्ण रोड|10', 'varkala': 'VAK|Varkala|वर्कला|3', 'khajuraho': 'KURJ|Khajuraho|खजुराहो|8',
    'pachmarhi': 'PPI|Pipariya|पिपरिया|50', 'aurangabad': 'CPSN|Aurangabad|औरंगाबाद|4', 'tawang': 'GHY|Guwahati|गुवाहाटी|450', 'kanyakumari': 'CAPE|Kanyakumari|कन्याकुमारी|1', 'visakhapatnam': 'VSKP|Visakhapatnam|विशाखापट्टनम|3',
    'hyderabad': 'SC|Secunderabad|सिकंदराबाद|8', 'bhubaneswar': 'BBS|Bhubaneswar|भुवनेश्वर|3', 'ajmer-pushkar': 'AII|Ajmer|अजमेर|14'}.items()}
up = lambda v, s=50: int(-(-v // s) * s)


def one(o, d):
    u = f'https://erail.in/trains-between-stations/x-{o[0]}/y-{d}'; x = text(get(u, tries=3, timeout=30) or '')
    m = re.search(r'Approximate fare [^,]*, (\d+) km Class (.*?) Adult ₹ ([\d ]+?) Child', x); n = re.search(r'There are (\d+) trains? between', x)
    if not m or not n: return None
    fare = dict(zip(m[2].split(), map(int, m[3].split()))); km, sl, ac = int(m[1]), fare.get('SL', 0), fare.get('3A', 0)
    if not sl or not ac or not 120 <= sl <= 1500 or not 2 <= ac / sl <= 3.8 or (km > 300 and not .25 <= sl / km <= .8): return None       # a fare that does not fit the distance is not used
    f = re.search(r'Fastest (\d+):(\d+) hr', x); f = f if f and km / (int(f[1]) + int(f[2]) / 60) < 110 else None          # a time no train can do is left out
    return dict(city=o[1], hi=o[2], km=km, trains=int(n[1]), sl=up(sl + 30), ac=up(ac + 50), fast=f'{int(f[1])}:{f[2]}' if f else '', url=u)


def rail(slug):
    """None when the place has no useful train; else the station and the fares, the nearer one of Delhi and Bengaluru as `base`."""
    if slug not in TO:                                             # a place the trend agent added carries its own station
        t = next((t for t in load(HERE + '/trend_topics.json', []) if t['slug'] == slug and t.get('rail')), None)
        if not t: return None
        TO[slug] = t['rail'].split('|')
    code, en, hi, road = TO[slug]
    with cf.ThreadPoolExecutor(2) as ex: R = [r for r in ex.map(lambda o: one(o, code), [o for o in FROM if o[0] != code]) if r]
    main = sorted((r for r in R if r['city'] in ('Delhi', 'Bengaluru')), key=lambda r: r['sl'])
    if not main: return None
    return dict(station=en, station_hi=hi, road=int(road), base=main[0], far=main[1] if len(main) > 1 else None, table=sorted(R, key=lambda r: r['sl']))


if __name__ == '__main__':
    import sys
    for s in sys.argv[1:] or TO: r = rail(s); print(s, r and (r['station'], r['road'], [(x['city'], x['sl'], x['ac'], x['fast'], x['trains']) for x in r['table']]))
