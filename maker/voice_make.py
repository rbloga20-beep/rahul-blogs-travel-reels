"""Text -> one single voice take (Gemini, voice Puck), then checked with Whisper."""
import base64, difflib, os, subprocess, unicodedata, wave
import numpy as np
import re
from hindi import say
from net import *


def tts(script, out):
    b = {'contents': [{'parts': [{'text': '\n\n'.join(x[1] for x in script)}]}], 'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': 'Puck'}}}}}; err = ''
    for a in range(4):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent', data=json.dumps(b).encode(), headers={'Content-Type': 'application/json', 'x-goog-api-key': env('GEMINI_API_KEY')}), timeout=500))
            raw = base64.b64decode(d['candidates'][0]['content']['parts'][0]['inlineData']['data'])
            w = wave.open(out, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(raw); w.close(); print('  voice', round(len(raw) / 48000, 1), 's'); return len(raw) / 48000
        except urllib.error.HTTPError as e:
            err = f'{e.code} {e.read().decode()[:200]}'
            if e.code == 429: break
            time.sleep(25)
        except Exception as e: err = type(e).__name__; time.sleep(10)
    raise RuntimeError('voice: ' + err)


def key(s):
    """Rough sound of a Hindi text: consonants only, so spelling differences do not count."""
    s = unicodedata.normalize('NFD', s); m = str.maketrans('खघछझठढथधफभशषणञङ', 'कगचजटडतदपबससननन'); return re.sub(r'[^क-ह]', '', s).translate(m)


def spoken(n):
    v = int(n.replace(',', '')); return say(v) if v < 10 ** 7 else n


def heard(work):
    """How much of every section Whisper hears back: {section: 0..1}"""
    from faster_whisper import WhisperModel
    C = load(work + '/voice/cues.json'); end = C.pop('_end'); S = dict(load(work + '/script.json')); L = list(C); R = {}
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', '48000', '-ac', '1', '-i', work + '/voice/voice.f32', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32)
    m = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=os.cpu_count())
    for i, s in enumerate(L):
        a, e = C[s][0][0], C[L[i + 1]][0][0] if i + 1 < len(L) else end
        r, _ = m.transcribe(x[int(a * 16000):int(e * 16000)], language='hi', beam_size=1, condition_on_previous_text=False); h = ' '.join(z.text for z in r)
        h = re.sub(r'\d[\d,]*', lambda n: ' ' + spoken(n.group()) + ' ', h)              # Whisper writes 6600, the script says छह हज़ार छह सौ: same thing
        R[s] = round(difflib.SequenceMatcher(None, key(S[s]), key(h), autojunk=False).ratio(), 2)
        if R[s] < .75:                                                  # listened to once more, more carefully, before the voice is blamed
            r, _ = m.transcribe(np.pad(x[int(a * 16000):int(e * 16000)], 8000), language='hi', beam_size=5, condition_on_previous_text=False, initial_prompt='होटल, फ़्लाइट, टिकट, रुपये'); h2 = re.sub(r'\d[\d,]*', lambda n: ' ' + spoken(n.group()) + ' ', ' '.join(z.text for z in r))
            v = round(difflib.SequenceMatcher(None, key(S[s]), key(h2), autojunk=False).ratio(), 2); print('   heard again', s, R[s], '->', v); R[s] = max(R[s], v)
        if R[s] < .6: print('   unclear', s, R[s], h[:160])
    return R
