// YouTube has no direct messages, so whoever asks for the itinerary under one of our reels gets the link of its PDF as a reply (Rahul 2027-01-02).
// Switch: repository variable YT_COMMENTS (on/off). Logs are public, so they never show a comment or a name.
// usage: node scripts/yt_comments.mjs [--dry]     state: state/yt_replied.json keeps only comment ids, so nobody is answered twice
import { pathToFileURL } from 'node:url';
import { log, sleep, http, short, readJson, writeJson } from './lib.mjs';
import { CHANNEL, API, ready, token, channel, get } from './youtube.mjs';

const SELF = 'https://rahul-blogs-dm.rbloga20.workers.dev', STATE = 'state/yt_replied.json', MAX = 15, DAYS = 14;          // a reply costs 50 of the 10,000 units a day

// itinerary in all its spellings: itenary, itanary, itinary, iternary, इटिनरी, आइटनरी ...
const ITIN = /(^|[^a-z])[ae]?i+n?t+[a-z]{0,3}n[a-z]{0,5}r[a-z]{0,4}(?![a-z])|(^|[^a-z])etin[a-z]{0,3}r[a-z]{0,3}(?![a-z])|(आ?इ|ई|आय)ट[\u0900-\u097F]{0,3}न[\u0900-\u097F]{0,6}/;
const WANT = /(send|share|give|bhej|भेज|भेजो|chahiye|chaiye|chahie|चाहिए|please|plz|pls|dedo|de do|दे दो|want|need)/, THING = /(pdf|पीडीएफ|plan|प्लान|link|लिंक|guide|गाइड|checklist|list|लिस्ट|detail|डिटेल)/;
const SHORT = /^(ok|okay|okk+|yes|yess*|ha|haa+n?|han|ji|send|send me|send it|bhejo|bhej do|please|plz|pls|interested|me|pdf|plan|link|guide|details?|done|followed|subscribed|हाँ|हां|जी|ओके|भेजो|भेज दो|प्लीज|पीडीएफ|लिंक|प्लान)$/;
const BAD = /(wrong|fake|galat|ग़?लत|गलत|bakwas|बकवास|bekar|बेकार|don'?t (need|want)|https?:|www\.)/;
export function wants(text, g) {
  const t = String(text || '').toLowerCase().normalize('NFC').replace(/\s+/g, ' ').trim(); if (!t || BAD.test(t)) return false;
  if (ITIN.test(t)) return true;
  if (WANT.test(t) && THING.test(t) && t.length < 160) return true;
  const bare = t.replace(/[^\p{L}\p{M}\p{N} ]/gu, ' ').replace(/\s+/g, ' ').trim(); if (SHORT.test(bare)) return true;          // the reel says: comment anything
  const names = [g.country, ...(g.words || [])].map((w) => w.toLowerCase()); return names.some((w) => bare === w || new RegExp(`^${w.replace(/[^\p{L}\p{M}\p{N} ]/gu, '.')} (trip|plan|tour|guide|pdf|please|plz)$`, 'u').test(bare));
}
export const linkOf = (g) => (/workers\.dev\//.test(g.link || '') ? g.link : `${SELF}/itinerary/${g.country.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.pdf`);
export function reply(g, id) {
  const what = g.what || `${g.country} की पूरी Itinerary PDF`, n = [...id].reduce((a, c) => a + c.charCodeAt(0), 0) % 3;
  return [`Comment के लिए धन्यवाद! ${what} ये रही: ${linkOf(g)}`, `ये लो, ${what}: ${linkOf(g)}`, `शुक्रिया! ${what} यहाँ है: ${linkOf(g)}`][n] + '\nदबाने से न खुले तो link copy करके browser में खोल लेना।';
}
// only comments of viewers on our guide reels, not answered yet, not older than two weeks
export function todo(threads, guides, done, now = Date.now()) {
  const G = new Map(guides.filter((g) => g.yt_video_id && !g.removed && (g.file || g.link)).map((g) => [g.yt_video_id, g])), L = [];
  for (const t of threads) {
    const c = t.snippet.topLevelComment, s = c.snippet, g = G.get(t.snippet.videoId), mine = (x) => x.authorChannelId?.value === CHANNEL;
    if (!g || done[c.id] || mine(s) || now - Date.parse(s.publishedAt) > DAYS * 864e5 || (t.replies?.comments || []).some((r) => mine(r.snippet))) continue;
    if (wants(s.textOriginal || s.textDisplay, g)) L.push({ id: c.id, g });
  }
  return L;
}

async function main() {
  const dry = process.argv.includes('--dry'); if (!ready()) return log('YouTube is not connected');
  await channel(); const done = readJson(STATE, {}), threads = []; let page = '';
  for (let k = 0; k < 2; k++) { const r = await get('commentThreads', { part: 'snippet,replies', allThreadsRelatedToChannelId: CHANNEL, order: 'time', maxResults: '100', ...(page && { pageToken: page }) }); threads.push(...(r.items || [])); page = r.nextPageToken; if (!page) break; }
  const L = todo(threads, readJson('guides.json', []), done), fine = {}; let sent = 0, bad = 0; log(`youtube: ${threads.length} comments read, ${L.length} ask for the PDF`);
  for (const { id, g } of L.slice(0, MAX)) {
    const u = linkOf(g); fine[u] ??= await fetch(u, { method: 'GET' }).then(async (r) => { await r.body?.cancel(); return r.ok && /pdf/.test(r.headers.get('content-type') || ''); }).catch(() => false);
    if (!fine[u]) { log(`the PDF of ${g.id || g.country} does not open, its comments wait`); bad++; continue; }
    if (dry) { log(`(dry) would answer one comment under ${g.id || g.country}`); continue; }
    const r = await http(`${API}/comments?part=snippet`, { method: 'POST', headers: { Authorization: 'Bearer ' + await token(), 'Content-Type': 'application/json' }, body: JSON.stringify({ snippet: { parentId: id, textOriginal: reply(g, id) } }) });
    if (!r.ok) { const why = r.body?.error?.errors?.[0]?.reason || short(r.body); log('reply failed: ' + why); bad++; if (/quota|insufficient|rateLimit/i.test(why)) break; if (/notFound|Disabled|processingFailure/i.test(why)) { done[id] = 'failed'; writeJson(STATE, done); } continue; }
    done[id] = new Date().toISOString().slice(0, 10); writeJson(STATE, Object.fromEntries(Object.entries(done).slice(-5000))); sent++; log(`youtube: PDF link sent under ${g.id || g.country}`); await sleep(4000);
  }
  if (bad && !sent) process.exitCode = 1;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main().catch((e) => { log('YOUTUBE COMMENTS FAILED ' + e.message); process.exit(1); });
