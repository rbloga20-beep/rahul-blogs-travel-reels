// Guide DM bot on Cloudflare (free plan). Meta's webhook only WAKES the bot: the payload is never trusted or read, the bot
// asks Meta itself what is new. So a forged call can at most cause one extra check. A cron wakes it too, as a backstop.
// One Durable Object runs everything one after another, so nobody is messaged twice.
// Switch: MODE = off | test | on (wrangler.jsonc). Secrets: PAGE_TOKEN, HOOK_PATH.
import { DurableObject } from 'cloudflare:workers';
import { runDm } from '../scripts/dm-core.mjs';
import bundled from '../guides.json';
import privacy from './privacy.html';
import homepage from './home.html';

const GRAPH = 'https://graph.facebook.com/v26.0';
const GUIDES = 'https://raw.githubusercontent.com/rbloga20-beep/rahul-blogs-travel-reels/main/guides.json';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const plain = (text, status = 200) => new Response(text, { status, headers: { 'content-type': 'text/plain; charset=utf-8',
  'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer', 'cache-control': 'no-store', 'x-robots-tag': 'noindex',
  'strict-transport-security': 'max-age=31536000' } });
const same = (a, b) => {
  const x = new TextEncoder().encode(a || ''), y = new TextEncoder().encode(b || '');
  return x.length === y.length && x.length > 0 && crypto.subtle.timingSafeEqual(x, y);
};
const loadGuides = async (log) => {
  try { const r = await fetch(GUIDES, { cf: { cacheTtl: 300 } }); if (r.ok) return await r.json(); } catch { /* next line */ }
  log('guides: using the bundled list'); return bundled;
};
// Drive sends the file as "octet-stream", which Instagram refuses (100/2018007); this hands on the same Drive file as a real PDF
const pdfPath = (g) => `/itinerary/${g.country.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.pdf`;
// a tips reel has a PDF address of its own (/itinerary/tips-cash-abroad.pdf), which stands in its link (404 until 2027-01-02)
export const findPdf = (all, path) => all.find((x) => x.file && !x.id?.startsWith('Tips ') && pdfPath(x) === path) || all.find((x) => x.file && (x.link || '').endsWith('workers.dev' + path));
async function pdf(path) {
  const g = findPdf(await loadGuides(console.log), path);
  if (!g) return plain('Not found', 404);
  // Drive redirects to a second address, and the cache remembers that one: so it gets a new name every 10 minutes,
  // and a PDF replaced on Drive reaches people quickly
  const hop = await fetch(g.file, { redirect: 'manual' });
  const to = new URL(hop.headers.get('location') || g.file, g.file);
  const drive = /(^|\.)google(usercontent)?\.com$/.test(to.hostname);
  // the automatic guides keep their PDF as a release file on GitHub (its second address is signed, so nothing may be added to it)
  if (!drive && !/(^|\.)githubusercontent\.com$/.test(to.hostname)) return plain('Please try again later', 502);
  if (drive) to.searchParams.set('t', Math.floor(Date.now() / 600e3));
  const r = await fetch(to, { cf: { cacheTtl: 600, cacheEverything: true } });
  if (!r.ok || /text\/html/.test(r.headers.get('content-type') || '')) return plain('Please try again later', 502);
  return new Response(r.body, { headers: { 'content-type': 'application/pdf', 'x-content-type-options': 'nosniff', 'x-robots-tag': 'noindex',
    'content-disposition': `inline; filename="${g.id?.startsWith('Tips ') ? 'Travel_Checklist' : g.country + '_Itinerary'}_RahulBlogs.pdf"`, 'cache-control': 'public, max-age=300' } });
}
const bot = (env) => env.BOT.get(env.BOT.idFromName('bot'));

export default {
  async fetch(req, env) {
    const u = new URL(req.url);
    if (req.method === 'GET' && u.pathname.startsWith('/itinerary/')) return pdf(u.pathname);
    if (req.method === 'GET' && u.pathname === '/') return new Response(homepage, { headers: { 'content-type': 'text/html; charset=utf-8' } });
    if (req.method === 'GET' && u.pathname === '/privacy') return new Response(privacy, { headers: { 'content-type': 'text/html; charset=utf-8',
      'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer', 'strict-transport-security': 'max-age=31536000',
      'content-security-policy': "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'" } });
    if (!same(u.pathname.slice(1), env.HOOK_PATH)) return plain('Not found', 404);
    if (req.method === 'GET') {
      const q = u.searchParams;
      return q.get('hub.mode') === 'subscribe' && same(q.get('hub.verify_token'), env.VERIFY_WORD)
        ? plain(q.get('hub.challenge') || '') : plain('Forbidden', 403);
    }
    if (req.method !== 'POST') return plain('Method not allowed', 405);
    if (env.MODE !== 'off') await bot(env).wake(1500);
    return plain('ok');
  },
  async scheduled(e, env) { await timer(env, e.scheduledTime).catch(() => {}); if (env.MODE !== 'off') await bot(env).wake(0); },
};

export class Bot extends DurableObject {
  // many webhooks close together become one run
  async wake(ms) {
    const s = this.ctx.storage;
    if ((await s.getAlarm()) === null) await s.setAlarm(Date.now() + ms);
  }
  async alarm() {
    const { env } = this, s = this.ctx.storage;
    if (env.MODE === 'off') return;
    const test = env.MODE !== 'on';
    const log = (m) => console.log(m);
    // conversations from before the switch-on are never touched
    let since = await s.get('since');
    if (!test && !since) { since = Date.now(); await s.put('since', since); }
    let guides = (await loadGuides(log)).map((g) => (g.file ? { ...g, file: env.SELF_URL + pdfPath(g) } : g));
    if (test) guides = guides.map((g, i) => (i === guides.length - 1 ? { ...g, ig_media_id: env.TEST_IG_MEDIA || '', fb_post_id: env.TEST_FB_POST || '' } : { ...g, ig_media_id: '', fb_post_id: '' }));
    // free plan: 50 outside calls per run, so the 4 newest guides every time and the older ones in turn
    else if (guides.length > 6) {
      const old = guides.slice(0, -4), n = (await s.get('turn')) || 0;
      await s.put('turn', n + 1);
      guides = [old[n % old.length], ...guides.slice(-4)];
    }
    const graph = async (path, params, method) => {
      const get = method === 'GET';
      const url = `${GRAPH}/${path}${get ? '?' + new URLSearchParams(params) : ''}`;
      try {
        const r = await fetch(url, { method, signal: AbortSignal.timeout(20000), headers: { authorization: `Bearer ${env.PAGE_TOKEN}`,
          ...(get ? {} : { 'content-type': 'application/json' }) }, ...(get ? {} : { body: JSON.stringify(params) }) });
        return { ok: r.ok, status: r.status, body: await r.json().catch(() => ({})) };
      } catch { return { ok: false, status: 0, body: {} }; }
    };
    const pre = test ? 'test:' : 'c:';
    const r = await runDm({ graph, guides, log, sleep, testCode: test ? env.TEST_CODE || 'no-code-set' : '',
      store: { get: (k) => s.get(pre + k), set: (k, v) => s.put(pre + k, v) },
      pageId: env.PAGE_ID, igId: env.IG_ID, igName: env.IG_NAME, since: since || 0, maxSend: 10, maxPages: 2, chats: 20 });
    log(`run done (${env.MODE}): ${r.sent} sent, ${r.failed} failed`);
    if (r.more) await s.setAlarm(Date.now() + 5000);
  }
}


// GitHub's own schedule starts late or not at all (2026-12-21: none of the 4 timed runs of the daily reel started).
// This 5-minute Cloudflare cron starts the posting job on time instead: 19:25 IST (the job posts at 19:30), with backups
// at 19:55 and 20:55. The job itself posts at most one reel a day and still obeys the GUIDE_POST switch.
const REPO = 'rbloga20-beep/rahul-blogs-travel-reels';
async function dispatch(env, wf, inputs) {
  if (!env.GH_DISPATCH_TOKEN) return;
  await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${wf}/dispatches`, {
    method: 'POST', body: JSON.stringify({ ref: 'main', inputs }),
    headers: { authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, accept: 'application/vnd.github+json', 'user-agent': 'rahul-blogs-timer' } });
}
export function due(ms, slots = '19:25') {
  const ist = new Date(ms + 330 * 60000), m = ist.getUTCHours() * 60 + ist.getUTCMinutes();
  return slots.split(',').some(s => { const [h, mi] = s.split(':').map(Number), d = m - (h * 60 + mi); return [0, 30, 90].some(x => d >= x && d < x + 5); });
}
// Reels that are on Instagram/Facebook but not on YouTube go there in the morning, one a day at 7:00 IST
// (Rahul 2026-12-27). 7:40 and 8:20 are backups: the job itself sends at most one a day.
export function morning(ms) { const ist = new Date(ms + 330 * 60000), d = ist.getUTCHours() * 60 + ist.getUTCMinutes() - 420; return d >= 0 && d < 85 && d % 40 < 5; }
// viral research and SEO before the posting times: 5:40 and 17:40 IST, each once more 30 minutes later (a fresh research is not repeated)
export function study(ms) { const ist = new Date(ms + 330 * 60000), d = ist.getUTCHours() * 60 + ist.getUTCMinutes(); return [340, 370, 1060, 1090].some((x) => d >= x && d < x + 5); }
async function timer(env, ms) {
  if (study(ms)) await dispatch(env, 'research.yml', { force: 'false' });
  if (morning(ms)) await dispatch(env, 'youtube.yml', { mode: 'post', timer: 'true' });
  if (new Date(ms).getUTCMinutes() % 30 < 5) await dispatch(env, 'yt_comments.yml', { timer: 'true' });          // PDF links for YouTube comments (Rahul 2027-01-02), switch YT_COMMENTS
  if (due(ms, env.POST_SLOTS || '19:25')) await dispatch(env, 'guide.yml', { dry_run: 'false', timer: 'true' });
  // tips (Wednesday) and packing reels (Friday) at 1 PM IST, never in the evening slot (Rahul 2026-12-27)
  if ([3, 5].includes(new Date(ms + 330 * 60000).getUTCDay()) && due(ms, '12:55')) await dispatch(env, 'tips.yml', { dry_run: 'false', timer: 'true' });
}
