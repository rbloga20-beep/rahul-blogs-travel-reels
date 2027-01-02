// Posts the next ready guide reel from the stock (stock.json), at most one a day, at 7:30 PM IST.
// The job starts early because GitHub starts scheduled jobs late, downloads the video, then waits for the exact time.
// Only reels with "approved": true are used. A reel that was tried once is never tried again by itself (no double posts).
// usage: node scripts/guide_daily.mjs            NOW=true = do not wait    DRY_RUN=true = check everything, post nothing
import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
import { log, sleep, readJson, writeJson } from './lib.mjs';
import { seo, withTags } from './seo.mjs';
import { money } from './budget.mjs';

const dry = process.env.DRY_RUN === 'true', now = process.env.NOW === 'true';
// TIPS=true: the short reels at 1 PM IST, apart from the daily guide (Rahul 2026-12-27: tips and packing reels go out at 1 PM only, 7:30 PM belongs to the guides).
// Wednesday = tips, Friday = packing (and other series reels); weekdays only, never Saturday or Sunday (Rahul 2026-12-21)
const tips = process.env.TIPS === 'true', HOUR = tips ? '07:30' : '14:00';
const ist = (d = new Date()) => new Date(d.getTime() + 19800000).toISOString(), today = ist().slice(0, 10);
const stock = readJson('stock.json', []), short = (x) => !!(x.tips || x.series);
const day = new Date(`${today}T12:00:00Z`).getUTCDay();
const due = stock.filter((g) => g.approved && !g.tried && (g.not_before || '') <= today && short(g) === tips), ready = due.filter((g) => g.guide.link && g.guide.file);
for (const g of due) if (!g.guide.file) log(`${g.guide.country}: waiting for its itinerary PDF link, skipped`);
log(`today ${today} (IST), ready in stock: ${ready.length}`);
if (tips && (day === 0 || day === 6)) { log('no tips reel on Saturday or Sunday'); process.exit(0); }
if (!dry && stock.some((g) => g.tried === today && short(g) === tips)) { log('this reel was already sent today'); process.exit(0); }
const key = (x) => x.guide.id || x.guide.country;
// Rahul 2026-12-24: one day a place abroad, the next day a place in India;
// inside each group the reels in the Thailand style ("guide") go before the older styles.
const homes = new Set([...readJson('maker/topics.json', []), ...readJson('maker/trend_topics.json', [])].filter((t) => (t.country || 'India') === 'India').map((t) => t.name));
const home = { has: (n) => homes.has(n) || [...homes].some((h) => n.startsWith(h + ' ')) };          // "Goa January 2027" is Goa
// the strict budget check (budget.mjs, Rahul 2027-01-02): a reel with an unbelievable total never goes out
const cash = new Map(ready.map((x) => { const f = `guides/${key(x).toLowerCase()}.txt`, m = fs.existsSync(f) ? money(x, fs.readFileSync(f, 'utf8'), home.has(x.guide.country)) : { state: 'bad', why: 'caption missing' }; log(`budget ${key(x)}: ${m.state}, ${m.why}`); return [x, m.state]; }));
const sure = ready.filter((x) => cash.get(x) === 'good'), safe = sure.length ? sure : ready.filter((x) => cash.get(x) === 'plain');
// inside the same kind the place that trends most this week goes first (research/latest.json, Rahul 2026-12-27); without fresh research the order of the stock stays
const R = readJson('research/latest.json', {}), fresh = Date.now() - Date.parse(R.at) < 3 * 864e5;
const hot = (x) => (fresh && R.places?.find((p) => p.name === x.guide.country)?.score) || 0;
const mains = [...safe].sort((a, b) => (b.style === 'guide') - (a.style === 'guide') || hot(b) - hot(a));
const last = stock.filter((x) => x.tried && !x.series && !x.tips).sort((a, b) => b.tried.localeCompare(a.tried)).slice(0, 1);
const wantHome = last.length === 1 && !home.has(last[0].guide.country);
const g = tips ? safe.find((x) => (day === 5 ? x.series : x.tips)) : mains.find((x) => home.has(x.guide.country) === wantHome) || mains[0];
if (!g) { log(stock.some((x) => x.approved && !x.tried) ? 'the next reel is for a later day' : 'STOCK IS EMPTY'); process.exit(0); }

const caption = `guides/${key(g).toLowerCase()}.txt`;
if (!fs.existsSync(caption)) throw new Error('caption missing: ' + caption);
fs.mkdirSync('temp', { recursive: true });
const r = await fetch(g.video);
if (!r.ok) throw new Error('video download: HTTP ' + r.status);
const bytes = Buffer.from(await r.arrayBuffer()), file = 'temp/guide.mp4', cover = 'temp/guide_cover.jpg';
fs.writeFileSync(file, bytes);
const sh = (c, a) => { const x = spawnSync(c, a, { encoding: 'utf8' }); if (x.status !== 0) throw new Error(`${c}: ${x.stderr}`); return x.stdout; };
const sec = +sh('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file]);
if (bytes.length !== g.bytes || Math.abs(sec - g.seconds) > 0.5) throw new Error(`wrong file: ${bytes.length} bytes, ${sec} s`);
sh('ffmpeg', ['-v', 'error', '-y', '-ss', String(g.cover_ms / 1000), '-i', file, '-frames:v', '1', '-q:v', '2', cover]);
// the designed cover (maker/thumb.py, Rahul 2026-12-27); when it does not open, the frame of the video is used as before
let link = '';
if (g.cover) try {
  const c = await fetch(g.cover), b = Buffer.from(await c.arrayBuffer());
  if (!c.ok || b.length < 50000 || b.readUInt16BE(0) !== 0xffd8) throw new Error(`HTTP ${c.status}, ${b.length} bytes`);
  fs.writeFileSync(cover, b); link = g.cover;
} catch (e) { log('designed cover left out: ' + e.message); }
log(link ? 'cover: ' + link : 'cover: a frame of the video');
const pdf = await fetch(g.guide.file); const head = Buffer.from(await pdf.arrayBuffer()).subarray(0, 4).toString();
if (head !== '%PDF') throw new Error('itinerary PDF does not open');
log(`${key(g)}: video ${sec} s, cover and PDF are fine`);
log('hashtags: ' + withTags(fs.readFileSync(caption, 'utf8').trim(), seo(key(g), fs.readFileSync(caption, 'utf8'))).split('\n').pop());
if (dry) { log('dry run, nothing posted'); process.exit(0); }

const target = Date.parse(`${today}T${HOUR}:00Z`);                       // 7:30 PM IST, tips 1 PM IST
// a run GitHub started very late (after midnight IST) would wait almost a whole day and block the next run: stop it
if (!now && target - Date.now() > 6 * 3600000) { log('started too late for today and too early for tomorrow, the next run will post'); process.exit(0); }
if (!now) while (Date.now() < target) await sleep(Math.min(60000, target - Date.now()));
g.tried = today; writeJson('stock.json', stock);
const all = readJson('guides.json', []);
if (!all.some((x) => (x.id || x.country) === key(g))) { all.push({ ...g.guide, ig_media_id: '', fb_post_id: '' }); writeJson('guides.json', all); }
const p = spawnSync('node', ['scripts/guide_post.mjs', key(g), file, cover, String(g.cover_ms), g.video, link], { stdio: 'inherit' });
process.exitCode = p.status ?? 1;
