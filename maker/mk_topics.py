"""Writes topics.json. One line per guide: name | spoken Hindi | nights | airport | airport city (Hindi) | trawell | budgetyourtrip | momondo | wikivoyage | extra search words"""
import json, os
T = """
Munnar|मुन्नार|3|COK|कोच्चि|kerala/munnar|india/munnar|munnar|Munnar|kerala
Manali|मनाली|4|KUU|कुल्लू|himachal/manali|india/kullu|manali|Manali|himachal
Goa|गोवा|3|GOI|गोवा|goa|india/goa|goa|Goa|goa
Jaipur|जयपुर|2|JAI|जयपुर|rajasthan/jaipur|india/jaipur|jaipur|Jaipur|rajasthan
Srinagar|श्रीनगर|4|SXR|श्रीनगर|jammu-kashmir/srinagar|india/srinagar|srinagar|Srinagar|kashmir
Darjeeling|दार्जिलिंग|3|IXB|बागडोगरा|west-bengal/darjeeling|india/darjiling|darjeeling|Darjeeling|west bengal
Udaipur|उदयपुर|2|UDR|उदयपुर|rajasthan/udaipur|india/udaipur|udaipur|Udaipur|rajasthan
Rishikesh|ऋषिकेश|3|DED|देहरादून|uttarakhand/rishikesh|india/rishikesh|rishikesh|Rishikesh|uttarakhand
Gangtok|गंगटोक|4|IXB|बागडोगरा|sikkim/gangtok|india/gangtok|gangtok|Gangtok|sikkim
Ooty|ऊटी|3|CJB|कोयंबटूर|tamilnadu/ooty|india/ooty|ooty|Ooty|tamil nadu nilgiri
Varanasi|वाराणसी|2|VNS|वाराणसी|uttar-pradesh/varanasi|india/varanasi|varanasi|Varanasi|uttar pradesh
Shillong|शिलॉन्ग|4|GAU|गुवाहाटी|meghalaya/shillong|india/shillong|shillong|Shillong|meghalaya
Leh|लेह|5|IXL|लेह|jammu-kashmir/ladakh|india/leh|leh|Leh|ladakh
Coorg|कूर्ग|2|IXE|मंगलुरु|karnataka/coorg|india/madikeri|madikeri|Kodagu|karnataka
Hampi|हम्पी|2|VDY|विद्यानगर|karnataka/hampi|india/hampi|hampi|Hampi|karnataka
Shimla|शिमला|3|IXC|चंडीगढ़|himachal/shimla|india/shimla|shimla|Shimla|himachal
Jaisalmer|जैसलमेर|2|JSA|जैसलमेर|rajasthan/jaisalmer|india/jaisalmer|jaisalmer|Jaisalmer|rajasthan
Wayanad|वायनाड|3|CCJ|कोझिकोड|kerala/wayanad|india/wayanad|wayanad|Wayanad|kerala
Kodaikanal|कोडाइकनाल|3|IXM|मदुरै|tamilnadu/kodaikanal|india/kodaikanal|kodaikanal|Kodaikanal|tamil nadu
Alleppey|अलेप्पी|2|COK|कोच्चि|kerala/alleppey|india/alappuzha|alappuzha|Alappuzha|kerala
Amritsar|अमृतसर|2|ATQ|अमृतसर|punjab/amritsar|india/amritsar|amritsar|Amritsar|punjab
Nainital|नैनीताल|3|PGH|पंतनगर|uttarakhand/nainital|india/nainital|nainital|Nainital|uttarakhand
Mysore|मैसूर|2|MYQ|मैसूर|karnataka/mysore|india/mysuru|mysore|Mysore|karnataka
Agra|आगरा|2|AGR|आगरा|uttar-pradesh/agra|india/agra|agra|Agra|uttar pradesh
Pondicherry|पॉन्डिचेरी|2|MAA|चेन्नई|tamilnadu/pondicherry|india/pondicherry|pondicherry|Puducherry|pondicherry
Mahabaleshwar|महाबलेश्वर|2|PNQ|पुणे|maharashtra/mahabaleshwar|india/mahabaleshwar|mahabaleshwar|Mahabaleshwar|maharashtra
Puri|पुरी|2|BBI|भुवनेश्वर|orissa/puri|india/puri|puri|Puri|odisha
Dharamshala|धर्मशाला|3|DHM|धर्मशाला|himachal/dharamshala|india/dharamshala|dharamshala|Dharamsala|himachal
Jodhpur|जोधपुर|2|JDH|जोधपुर|rajasthan/jodhpur|india/jodhpur|jodhpur|Jodhpur|rajasthan
Mount Abu|माउंट आबू|2|UDR|उदयपुर|rajasthan/mount-abu|india/mount-abu|mount-abu|Mount Abu|rajasthan
Mussoorie|मसूरी|3|DED|देहरादून|uttarakhand/mussoorie|india/mussoorie|mussoorie|Mussoorie|uttarakhand
Chikmagalur|चिकमगलूर|2|IXE|मंगलुरु|karnataka/chikmagalur|india/chikmagalur|chikmagalur|Chikmagalur|karnataka
Rameswaram|रामेश्वरम|2|IXM|मदुरै|tamilnadu/rameswaram|india/rameswaram|rameswaram|Rameswaram|tamil nadu
Madurai|मदुरै|2|IXM|मदुरै|tamilnadu/madurai|india/madurai|madurai|Madurai|tamil nadu
Gokarna|गोकर्ण|2|GOI|गोवा|karnataka/gokarna|india/gokarna|gokarna|Gokarna|karnataka
Varkala|वर्कला|2|TRV|तिरुवनंतपुरम|kerala/varkala|india/varkala|varkala|Varkala|kerala
Khajuraho|खजुराहो|2|HJR|खजुराहो|madhya-pradesh/khajuraho|india/khajuraho|khajuraho|Khajuraho|madhya pradesh
Pachmarhi|पचमढ़ी|2|BHO|भोपाल|madhya-pradesh/pachmarhi|india/pachmarhi|pachmarhi|Pachmarhi|madhya pradesh
Aurangabad|औरंगाबाद|2|IXU|औरंगाबाद|maharashtra/aurangabad|india/aurangabad|aurangabad|Aurangabad|ajanta ellora
Tawang|तवांग|5|TEZ|तेज़पुर|arunachal-pradesh/tawang|india/tawang|tawang|Tawang|arunachal
Kanyakumari|कन्याकुमारी|2|TRV|तिरुवनंतपुरम|tamilnadu/kanyakumari|india/kanyakumari|kanyakumari|Kanyakumari|tamil nadu
Visakhapatnam|विशाखापट्टनम|2|VTZ|विशाखापट्टनम|andhra/visakhapatnam|india/visakhapatnam|visakhapatnam|Visakhapatnam|araku andhra
Hyderabad|हैदराबाद|2|HYD|हैदराबाद|telangana/hyderabad|india/hyderabad|hyderabad|Hyderabad|telangana
Bhubaneswar|भुवनेश्वर|2|BBI|भुवनेश्वर|orissa/bhubaneswar|india/bhubaneswar|bhubaneswar|Bhubaneswar|odisha konark
Ajmer Pushkar|अजमेर पुष्कर|2|KQH|किशनगढ़|rajasthan/pushkar|india/pushkar|pushkar|Pushkar|rajasthan
""".strip()
K = 'name hi nights iata air_hi trawell byt momondo voy region'.split()
R = [dict(zip(K, l.split('|'))) for l in T.splitlines()]
for r in R: r['nights'] = int(r['nights']); r['slug'] = r['name'].lower().replace(' ', '-')
json.dump(R, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'topics.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0); print(len(R))
