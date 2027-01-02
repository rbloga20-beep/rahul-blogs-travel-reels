// YouTube (@rahulblogsyt): the same reel as a Short. Rahul 2026-12-27: every reel goes to YouTube too.
// Switch: repository variable YT_POST (on/off). Without the three YT_ secrets nothing happens.
// usage: node scripts/youtube.mjs            the oldest reel that is on Instagram/Facebook but not on YouTube yet (one a run)
//        node scripts/youtube.mjs --check    shows which channel the key belongs to and what would be uploaded
//        node scripts/youtube.mjs --private  the same upload, but private (test)
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
import { seo } from './seo.mjs';
import { ENV, log, sleep, http, short, readJson, writeJson } from './lib.mjs';

export const CHANNEL = 'UCGvzSG4Sej15xUbbmEQCxtw', API = 'https://www.googleapis.com/youtube/v3', RELEASE = 'https://github.com/rbloga20-beep/rahul-blogs-travel-reels/releases/download/stock/';
const keyOf = (g) => g.id || g.country;
export const today = (ms = Date.now()) => new Date(ms + 330 * 60000).toISOString().slice(0, 10);          // the date in India
export const sentToday = (all, ms) => all.some((g) => g.yt_late === today(ms));
export const ready = () => ['YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN'].every((k) => ENV[k]);

// what the research agent found (title, tags, three hashtags) on top of the usual text; without it the usual text
export function text(g) {
  const u = usual(g), s = seo(keyOf(g), fs.readFileSync(`guides/${keyOf(g).toLowerCase()}.txt`, 'utf8'));
  if (!s) return u;
  const lines = u.description.split('\n\n').slice(0, -1), extra = s.description.split('\n\n').find((l) => l.startsWith('यह video उनके लिए'));
  if (extra && !/[<>]/.test(extra)) lines.splice(-2, 0, extra);
  return { title: s.title || u.title, description: [...lines, s.hashtags.join(' ')].join('\n\n'), tags: s.tags.length >= 5 ? s.tags : [...new Set([...s.tags, ...u.tags])].slice(0, 15) };
}
function usual(g) {
  const cap = fs.readFileSync(`guides/${keyOf(g).toLowerCase()}.txt`, 'utf8').replace(/\r/g, '').trim(), L = cap.split('\n');
  const clean = (s) => s.replace(/[\p{Extended_Pictographic}\p{Regional_Indicator}\uFE0F\u200D<>]/gu, '').replace(/\s+/g, ' ').trim();
  const m = clean(L[0]).match(/^(.+?) का पूरा (\d+) दिन का Guide/), cost = cap.match(/₹([\d,]+) से शुरू/);
  let title = m ? `${m[1]} जा रहे हो? ${m[2]} दिन का पूरा Guide${cost ? `, खर्चा ₹${cost[1]} से शुरू` : ''} | ${m[1]} Trip` : clean(L[0]);
  if (title.length > 95) title = title.split(' | ')[0]; if (title.length > 95) title = title.slice(0, 95).replace(/\s+\S*$/, '');
  // YouTube has no direct messages, so the lines about Follow + DM are replaced by the way to Instagram
  const tags = [...new Set((L.findLast((l) => l.startsWith('#')) || '').match(/#[\p{L}\p{M}\p{N}_]+/gu) || [])];
  const body = L.filter((l) => !l.startsWith('#') && !/DM|Follow|फ़ॉलो|Comment/i.test(l)).join('\n').replace(/\n{3,}/g, '\n\n').replace(/[<>]/g, '').trim();
  const description = [body, '📩 पूरी Itinerary PDF चाहिए? Instagram पर @rahulblogsyt को Follow करो और इसी reel पर कुछ भी Comment कर दो, PDF आपके DM में आ जाएगी।',
    'किराया, visa और दाम बदलते रहते हैं, जाने से पहले एक बार ज़रूर देख लेना।', [...tags, '#Shorts'].join(' ')].filter(Boolean).join('\n\n');
  return { title, description, tags: [...tags.map((t) => t.slice(1)), `${g.country} trip from India`, `${g.country} travel guide Hindi`, 'travel guide in hindi'].slice(0, 15) };
}

let tok;
export async function token() {
  if (tok) return tok;
  const r = await http('https://oauth2.googleapis.com/token', { method: 'POST', body: new URLSearchParams({ client_id: ENV.YT_CLIENT_ID, client_secret: ENV.YT_CLIENT_SECRET,
    refresh_token: ENV.YT_REFRESH_TOKEN, grant_type: 'refresh_token' }) }, 60000, { retry: true });
  if (!r.body.access_token) throw new Error('login: ' + (r.body.error_description || r.body.error || r.status));
  return (tok = r.body.access_token);
}
export const get = async (p, q) => { const r = await http(`${API}/${p}?${new URLSearchParams(q)}`, { headers: { Authorization: 'Bearer ' + await token() } }); if (!r.ok) throw new Error(`${p}: ` + short(r.body)); return r.body; };

export async function channel() {
  const c = (await get('channels', { part: 'snippet,contentDetails', mine: 'true' })).items?.[0];
  if (c?.id !== CHANNEL) throw new Error(`wrong channel: ${c ? c.snippet.title : 'none'}, nothing uploaded`);
  return c;
}

export async function upload(g, bytes, privacy = 'public', cover = null) {
  const c = await channel(), t = text(g);
  // a run that broke after the upload must not send the same reel again: look at the newest videos of the channel first
  const last = (await get('playlistItems', { part: 'snippet', playlistId: c.contentDetails.relatedPlaylists.uploads, maxResults: '50' })).items || [];
  // the researched title may have changed since the broken run, so "X जा रहे हो? 7 दिन" of the last two weeks counts as the same reel
  const start = (s) => s.match(/^.+? जा रहे हो\? \d+ दिन/)?.[0], mine = start(t.title) || start(usual(g).title);
  const taken = new Set(readJson('guides.json', []).filter((x) => keyOf(x) !== keyOf(g)).map((x) => x.yt_video_id).filter(Boolean));          // a video that belongs to another reel (the first Goa) is not this one
  const same = last.find((v) => !taken.has(v.snippet.resourceId.videoId) && ([t.title, usual(g).title].includes(v.snippet.title) || (mine && start(v.snippet.title) === mine && Date.now() - Date.parse(v.snippet.publishedAt) < 14 * 864e5))); if (same) { log('youtube: already there'); return same.snippet.resourceId.videoId; }
  const s = await http('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status', { method: 'POST',
    headers: { Authorization: 'Bearer ' + await token(), 'Content-Type': 'application/json', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': String(bytes.length) },
    body: JSON.stringify({ snippet: { ...t, categoryId: '19', defaultLanguage: 'hi', defaultAudioLanguage: 'hi' },
      status: { privacyStatus: privacy, selfDeclaredMadeForKids: false, containsSyntheticMedia: true, embeddable: true } }) });
  const loc = s.headers?.get('location'); if (!loc) throw new Error('start: ' + short(s.body));
  const r = await http(loc, { method: 'PUT', headers: { 'Content-Type': 'video/mp4' }, body: bytes }, 900000);          // one try only
  if (!r.body?.id) throw new Error('upload (the next run looks at the channel first): ' + short(r.body));
  let st = {};
  for (let k = 0; k < 40; k++) { await sleep(8000); st = (await get('videos', { part: 'status', id: r.body.id })).items?.[0]?.status || {}; if (/processed|rejected|failed/.test(st.uploadStatus)) break; }
  log(`youtube ${st.privacyStatus} https://youtube.com/shorts/${r.body.id} (${st.uploadStatus}${st.rejectionReason ? ' ' + st.rejectionReason : ''})`);
  if (/rejected|failed/.test(st.uploadStatus)) throw new Error('not accepted: ' + short(st));
  if (cover) {                                                             // best effort: the reel is already up
    const h = await http(`https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=${r.body.id}&uploadType=media`, { method: 'POST', headers: { Authorization: 'Bearer ' + await token(), 'Content-Type': 'image/jpeg' }, body: cover }, 120000);
    log(h.ok ? 'youtube cover set' : 'youtube cover failed: ' + short(h.body));
  }
  return r.body.id;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const check = process.argv.includes('--check'), priv = process.argv.includes('--private');
  const all = readJson('guides.json', []), stock = readJson('stock.json', []);
  const L = all.filter((g) => g.ig_media_id && !g.yt_video_id), g = L[0];
  log(`on Instagram but not on YouTube: ${L.map(keyOf).join(', ') || 'none'}`);
  if (g && check) log(JSON.stringify(text(g), null, 1));
  if (!ready()) { log('YouTube is not connected yet'); process.exit(0); }
  if (check) { log('channel ' + (await channel()).snippet.title); process.exit(0); }
  if (!g) process.exit(0);
  // one older reel a day (Rahul 2026-12-27); a reel that fails must not hold up the ones behind it
  if (!priv && sentToday(all)) { log('an older reel already went to YouTube today'); process.exit(0); }
  let sent = 0;
  for (const g of L) {
    try {
      const st = stock.find((x) => keyOf(x.guide) === keyOf(g)), r = await fetch(st?.video || RELEASE + keyOf(g).toLowerCase().replace(/ /g, '') + '.mp4'); if (!r.ok) throw new Error(`video HTTP ${r.status}`);
      const cr = st?.cover ? await fetch(st.cover).catch(() => null) : null;
      g.yt_video_id = await upload(g, Buffer.from(await r.arrayBuffer()), priv ? 'private' : 'public', cr?.ok ? Buffer.from(await cr.arrayBuffer()) : null);
      if (!priv) g.yt_late = today(); writeJson('guides.json', all); sent = 1; break;
    } catch (e) { log(`${keyOf(g)} FAILED: ${short(e.message)}`); }
  }
  if (!sent) process.exit(1);
}
