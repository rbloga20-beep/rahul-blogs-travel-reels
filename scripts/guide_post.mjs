// Posts one finished guide video as a reel on Instagram + Facebook and writes the ids into guides.json (the DM bot reads them).
// A platform that already has an id is skipped, and a publish step is never repeated, so nothing goes out twice.
// usage: node scripts/guide_post.mjs Thailand video.mp4 cover.jpg coverMs
import fs from 'node:fs';
import { ENV, GRAPH, log, sleep, http, short, readJson, writeJson, pageToken, graph } from './lib.mjs';

const [country, file, cover, coverMs] = process.argv.slice(2);
const entry = () => { const all = readJson('guides.json', []); return [all, all.find((g) => g.country === country)]; };
const save = (k, id) => { const [all, g] = entry(); g[k] = id; writeJson('guides.json', all); };
if (!entry()[1]) throw new Error('no such guide: ' + country);
const caption = fs.readFileSync(`guides/${country.toLowerCase()}.txt`, 'utf8').replace(/\r/g, '').trim();
const tok = await pageToken(), bytes = fs.readFileSync(file);

async function upload(url) {
  const r = await http(url, { method: 'POST', body: bytes, headers: { Authorization: 'OAuth ' + tok, offset: '0',
    file_size: String(bytes.length), 'Content-Type': 'application/octet-stream' } }, 900000, { retry: true });
  if (!r.ok || !r.body.success) throw new Error('upload failed: ' + short(r.body));
}
async function instagram() {
  const c = await graph(`${ENV.IG_USER_ID}/media`, { media_type: 'REELS', upload_type: 'resumable', caption, share_to_feed: true, thumb_offset: +coverMs }, 'POST');
  if (!c.body.id) throw new Error('container: ' + short(c.body));
  await upload(`https://rupload.facebook.com/ig-api-upload/v26.0/${c.body.id}`); log('ig uploaded');
  let st = {};
  for (let k = 0; k < 90 && st.status_code !== 'FINISHED'; k++) {
    await sleep(8000); st = (await graph(c.body.id, { fields: 'status_code,status' })).body;
    if (/ERROR|EXPIRED/.test(st.status_code)) throw new Error('processing: ' + short(st));
  }
  if (st.status_code !== 'FINISHED') throw new Error('processing not finished');
  const p = await graph(`${ENV.IG_USER_ID}/media_publish`, { creation_id: c.body.id }, 'POST');
  if (!p.body.id) throw new Error('publish (check the profile before any new try): ' + short(p.body));
  save('ig_media_id', p.body.id);
  log('instagram posted ' + (await graph(p.body.id, { fields: 'permalink' })).body.permalink);
}
async function facebook() {
  const page = ENV.FB_PAGE_ID, s = await graph(`${page}/video_reels`, { upload_phase: 'start' }, 'POST'), vid = s.body.video_id;
  if (!vid) throw new Error('start: ' + short(s.body));
  await upload(`https://rupload.facebook.com/video-upload/v26.0/${vid}`); log('fb uploaded');
  const f = await graph(`${page}/video_reels`, { upload_phase: 'finish', video_id: vid, video_state: 'PUBLISHED', title: `${country} Full Travel Guide`, description: caption }, 'POST');
  if (!f.ok && f.status !== 0) throw new Error('publish: ' + short(f.body));
  for (let k = 0; k < 90; k++) {
    await sleep(8000); const v = (await graph(vid, { fields: 'status,permalink_url' })).body, t = v.status || {};
    if (t.video_status === 'error') throw new Error('processing: ' + short(t));
    if (t.publishing_phase?.status === 'complete' || t.video_status === 'ready') {
      save('fb_post_id', vid); log('facebook posted ' + v.permalink_url);
      const fd = new FormData(); fd.append('source', new Blob([fs.readFileSync(cover)], { type: 'image/jpeg' }), 'cover.jpg');
      fd.append('is_preferred', 'true'); fd.append('access_token', tok);
      const h = await http(`${GRAPH}/${vid}/thumbnails`, { method: 'POST', body: fd }, 120000, { retry: true });
      return log(h.ok ? 'facebook cover set' : 'facebook cover failed: ' + short(h.body));
    }
  }
  throw new Error(`not confirmed yet, video id ${vid}: check the Page before any new try`);
}
const jobs = [];
if (!entry()[1].ig_media_id) jobs.push(instagram().catch((e) => { log('INSTAGRAM FAILED ' + e.message); process.exitCode = 1; }));
if (!entry()[1].fb_post_id) jobs.push(facebook().catch((e) => { log('FACEBOOK FAILED ' + e.message); process.exitCode = 1; }));
await Promise.all(jobs);
