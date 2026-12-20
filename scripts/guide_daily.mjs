// Posts the next ready guide reel from the stock (stock.json), at most one a day, at 7:30 PM IST.
// The job starts early because GitHub starts scheduled jobs late, downloads the video, then waits for the exact time.
// Only reels with "approved": true are used. A reel that was tried once is never tried again by itself (no double posts).
// usage: node scripts/guide_daily.mjs            NOW=true = do not wait    DRY_RUN=true = check everything, post nothing
import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
import { log, sleep, readJson, writeJson } from './lib.mjs';

const dry = process.env.DRY_RUN === 'true', now = process.env.NOW === 'true';
const ist = (d = new Date()) => new Date(d.getTime() + 19800000).toISOString(), today = ist().slice(0, 10);
const stock = readJson('stock.json', []);
const due = stock.filter((g) => g.approved && !g.tried && (g.not_before || '') <= today), ready = due.filter((g) => g.guide.link && g.guide.file);
for (const g of due) if (!g.guide.file) log(`${g.guide.country}: waiting for its itinerary PDF link, skipped`);
log(`today ${today} (IST), ready in stock: ${ready.length}`);
if (!dry && stock.some((g) => g.tried === today)) { log('a guide reel was already sent today'); process.exit(0); }
const g = ready[0];
if (!g) { log(stock.some((x) => x.approved && !x.tried) ? 'the next reel is for a later day' : 'STOCK IS EMPTY'); process.exit(0); }

const caption = `guides/${g.guide.country.toLowerCase()}.txt`;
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
const pdf = await fetch(g.guide.file); const head = Buffer.from(await pdf.arrayBuffer()).subarray(0, 4).toString();
if (head !== '%PDF') throw new Error('itinerary PDF does not open');
log(`${g.guide.country}: video ${sec} s, cover and PDF are fine`);
if (dry) { log('dry run, nothing posted'); process.exit(0); }

const target = Date.parse(`${today}T14:00:00Z`);                         // 7:30 PM IST
if (!now) while (Date.now() < target) await sleep(Math.min(60000, target - Date.now()));
g.tried = today; writeJson('stock.json', stock);
const all = readJson('guides.json', []);
if (!all.some((x) => x.country === g.guide.country)) { all.push({ ...g.guide, ig_media_id: '', fb_post_id: '' }); writeJson('guides.json', all); }
const p = spawnSync('node', ['scripts/guide_post.mjs', g.guide.country, file, cover, String(g.cover_ms), g.video], { stdio: 'inherit' });
process.exitCode = p.status ?? 1;
