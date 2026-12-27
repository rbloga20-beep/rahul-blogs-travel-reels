// Saves what the posting job learned (which reel was sent, its post numbers) on top of the newest version of the repository,
// because the maker may have added new reels to the same files while the posting job was waiting.
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
import { readJson, writeJson } from './lib.mjs';

const git = (...a) => execFileSync('git', a, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] });
const mine = { stock: readJson('stock.json', []), guides: readJson('guides.json', []) };
for (let i = 1; i <= 8; i++) {
  git('fetch', '-q', 'origin', 'main'); git('reset', '-q', '--hard', 'origin/main');
  const stock = readJson('stock.json', []), guides = readJson('guides.json', []);
  const key = (x) => x.id || x.country;
  for (const m of mine.stock) if (m.tried) { const s = stock.find((x) => x.video === m.video && key(x.guide) === key(m.guide)); if (s) s.tried = m.tried; }
  for (const m of mine.guides) {
    const g = guides.find((x) => key(x) === key(m));
    if (!g) guides.push(m); else { g.ig_media_id ||= m.ig_media_id; g.fb_post_id ||= m.fb_post_id; if (m.yt_video_id) g.yt_video_id ||= m.yt_video_id; if (m.yt_late) g.yt_late ||= m.yt_late; }
  }
  writeJson('stock.json', stock); writeJson('guides.json', guides); git('add', 'stock.json', 'guides.json');
  if (!git('diff', '--cached', '--name-only').trim()) { console.log('state: nothing new'); process.exit(0); }
  git('commit', '-q', '-m', `guide reel ${new Date().toISOString().slice(0, 10)}`);
  try { git('push', '-q', 'origin', 'HEAD:main'); console.log('state saved'); process.exit(0); } catch { await new Promise((r) => setTimeout(r, 5000 * i)); }
}
console.error('could not save the state'); process.exit(1);
