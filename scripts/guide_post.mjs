// Posts one finished guide video as a reel on Instagram + Facebook and writes the ids into guides.json (the DM bot reads them).
// A platform that already has an id is skipped, and a publish step is never repeated, so nothing goes out twice.
// Instagram's direct upload refused files above some 10 MB (2026-12-19, ProcessingFailedError on every address), so it gets a
// public link to the file instead (a temporary GitHub release asset).
// usage: node scripts/guide_post.mjs Thailand video.mp4 cover.jpg coverMs https://link/to/video.mp4
import fs from 'node:fs';
import { ENV, GRAPH, log, sleep, http, short, readJson, writeJson, pageToken, graph } from './lib.mjs';
import { ready, upload as youtube } from './youtube.mjs';
import { seo, withTags } from './seo.mjs';

const [country, file, cover, coverMs, link, coverLink] = process.argv.slice(2);   // coverLink = public link of the designed cover, may be empty
const entry = () => { const all = readJson('guides.json', []); return [all, all.find((g) => (g.id || g.country) === country)]; };   // country = the reel's key: a series reel has its own id
const save = (k, id) => { const [all, g] = entry(); g[k] = id; writeJson('guides.json', all); };
if (!entry()[1]) throw new Error('no such guide: ' + country);
const written = fs.readFileSync(`guides/${country.toLowerCase()}.txt`, 'utf8').replace(/\r/g, '').trim(), caption = withTags(written, seo(country, written));
const tok = await pageToken(), bytes = fs.readFileSync(file);

async function upload(url) {
  const r = await http(url, { method: 'POST', body: bytes, headers: { Authorization: 'OAuth ' + tok, offset: '0',
    file_size: String(bytes.length), 'Content-Type': 'application/octet-stream' } }, 900000, { retry: true });
  if (!r.ok || !r.body.success) throw new Error('upload failed: ' + short(r.body));
}
async function instagram(coverUrl = coverLink) {
  const c = await graph(`${ENV.IG_USER_ID}/media`, { media_type: 'REELS', video_url: link, caption, share_to_feed: true,
    ...(coverUrl ? { cover_url: coverUrl } : { thumb_offset: +coverMs }), is_ai_generated: true }, 'POST');
  // nothing is published yet at this point, so a second try without the designed cover is safe
  if (!c.body.id && coverUrl) { log('ig did not take the cover: ' + short(c.body)); return instagram(''); }
  if (!c.body.id) throw new Error('container: ' + short(c.body));
  log('ig is fetching the video');
  let st = {};
  for (let k = 0; k < 90 && st.status_code !== 'FINISHED'; k++) {
    await sleep(8000); st = (await graph(c.body.id, { fields: 'status_code,status' })).body;
    if (/ERROR|EXPIRED/.test(st.status_code) && coverUrl) { log('ig with the cover: ' + short(st)); return instagram(''); }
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
  const f = await graph(`${page}/video_reels`, { upload_phase: 'finish', video_id: vid, video_state: 'PUBLISHED', title: entry()[1].title || `${country} Full Travel Guide`, description: caption, is_ai_generated: true }, 'POST');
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
// YouTube comes last and never fails the run: what is missing here is brought by youtube.yml the next morning
if (ENV.YT_POST === 'on' && ready() && !entry()[1].yt_video_id) await youtube(entry()[1], bytes, 'public', coverLink ? fs.readFileSync(cover) : null).then((id) => save('yt_video_id', id)).catch((e) => log('YOUTUBE FAILED ' + e.message));
