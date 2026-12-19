// Guide reels: comment or DM -> "follow first" message -> itinerary PDF in the DM (Instagram + Facebook page).
// usage: node scripts/dm.mjs      (DRY_RUN=true sends nothing)      Switch: DM_REPLIES=on (default off)
// Meta rules: one private reply per comment within 7 days; other messages only within 24 h of the person's own message.
// Instagram tells us whether the person follows, but only after they have written to us. Facebook has no such check.
// PRIVACY: repo and Actions logs are public, so no names, user ids or message texts are ever stored or logged.
// What a person already got is read from the conversation itself; state/dm.json holds only comment ids.
import { ENV, on, log, sleep, graph, readJson, writeJson, pageToken } from './lib.mjs';

const MAX = parseInt(ENV.MAX_DM_PER_RUN || '40', 10);
// test mode: only chats/comments that contain this code are answered, nothing is saved
const CODE = (ENV.DM_TEST_CODE || '').toLowerCase();
const coded = (t) => !CODE || String(t || '').toLowerCase().includes(CODE);
const HOUR = 3600e3, DAY = 24 * HOUR;
const me = `@${ENV.IG_USERNAME || 'rahulblogsyt'}`;
const BUTTON = 'Follow कर लिया ✅';
const MARK = '🧳'; // starts every bot message, so messages Rahul typed himself can be told apart

const T = {
  askIG: (g) => `${MARK} धन्यवाद! आपकी ${g.country} की पूरी Itinerary PDF तैयार है।\n\n1️⃣ पहले ${me} को Follow कीजिए\n2️⃣ फिर यहीं "YES" लिखकर भेजिए\n\nPDF यहीं मिल जाएगी।`,
  askFB: (g) => `${MARK} धन्यवाद! आपकी ${g.country} की पूरी Itinerary PDF तैयार है।\n\n1️⃣ पहले हमारे Page "Rahul Blogs" को Follow कीजिए\n2️⃣ फिर यहीं "YES" लिखकर भेजिए\n\nPDF यहीं मिल जाएगी।`,
  notYet: () => `${MARK} अभी आपका Follow नहीं दिख रहा। पहले ${me} को Follow कीजिए, फिर नीचे वाला बटन दबाइए या "YES" लिखिए, PDF तुरंत मिल जाएगी।`,
  pdf: (g) => `${MARK} ये रही आपकी ${g.country} की पूरी Itinerary (PDF):\n${g.link}\n\nSave कर लीजिए और साथ जाने वाले दोस्तों को भी भेज दीजिए। शुभ यात्रा! ✈️`,
};
// public line under the comment, only after the DM really went out; they take turns so it never looks copy-pasted
const PUBLIC_OK = [
  "Thank you for commenting! ❤️ I've sent the itinerary to your inbox, please check 📩",
  'Thanks for the love! 🙌 Your itinerary is waiting in your inbox, go check your DMs 📩',
  "Thank you so much! 😍 Just sent you a DM for the itinerary, please check your inbox ✈️",
  "Done! ✅ Thanks for commenting, check your DMs for the itinerary 📩 (see Message Requests too)",
  "Sent! 🚀 Thank you for commenting, your itinerary is in your inbox. Happy travels! 🌴",
];
let turn = Math.floor(Math.random() * PUBLIC_OK.length);
const SPAM = /(https?:\/\/|www\.|t\.me|crypto|bitcoin|porn)/i;

// Error number only: Meta's error texts can contain user ids
const err = (r) => `HTTP ${r.status} code ${r.body?.error?.code ?? '-'}/${r.body?.error?.error_subcode ?? '-'}`;

const guides = readJson('guides.json', []);
// test mode can borrow an already posted reel, because the guide reel itself is not posted yet
if (CODE && guides.length) { const g = guides[guides.length - 1]; g.ig_media_id = ENV.DM_TEST_IG_MEDIA || ''; g.fb_post_id = ENV.DM_TEST_FB_POST || ''; }
const latest = guides[guides.length - 1];
const byText = (t) => guides.find((g) => g.words.some((w) => String(t || '').toLowerCase().includes(w)));

async function main() {
  if (!on('DM_REPLIES')) return log('DM replies are switched off');
  if (!latest) return log('no guides yet');
  const dry = on('DRY_RUN');
  const tok = await pageToken();
  const state = readJson('state/dm.json', { since: null, comments: {} });
  // conversations from before the switch-on are never touched
  if (!state.since) state.since = new Date().toISOString();
  const save = () => { if (!dry && !CODE) writeJson('state/dm.json', state); };
  save();
  const since = Date.parse(state.since);
  let sent = 0, failed = 0;
  const stop = () => sent >= MAX || failed >= 5;

  const send = async (ch, recipient, message) => {
    if (dry) { sent++; return true; }
    // Instagram too goes through the PAGE id: <IG id>/messages refuses with 200/2534066 (tested 2026-12-19)
    const r = await graph(`${ENV.FB_PAGE_ID}/messages`, { recipient, message, ...(ch.fb ? { messaging_type: 'RESPONSE' } : {}) }, 'POST', tok);
    if (!r.ok) { failed++; log(`${ch.name} message failed: ${err(r)}`); return false; }
    sent++; await sleep(1500); return true;
  };

  const channels = [
    { name: 'ig', fb: false, id: ENV.IG_USER_ID, post: 'ig_media_id', fields: 'id,text,username,timestamp', replyPath: 'replies' },
    { name: 'fb', fb: true, id: ENV.FB_PAGE_ID, post: 'fb_post_id', fields: 'id,message,from{id},created_time', replyPath: 'comments' },
  ].filter((c) => c.id);
  const mine = (ch, m) => m.from?.id === ch.id || (!ch.fb && !!ENV.IG_USERNAME && m.from?.username?.toLowerCase() === ENV.IG_USERNAME.toLowerCase());

  for (const ch of channels) {
    // 1) comments on the guide reels -> one private reply + one public line
    for (const g of guides) {
      if (!g[ch.post]) continue;
      let after = null;
      for (let page = 0; page < 10 && !stop(); page++) {
        const r = await graph(`${g[ch.post]}/comments`, { fields: ch.fields, limit: '50',
          ...(ch.fb ? { filter: 'stream', order: 'reverse_chronological' } : {}), ...(after ? { after } : {}) }, 'GET', tok);
        if (!r.ok) { log(`${ch.name} comments failed: ${err(r)}`); break; }
        for (const c of r.body.data || []) {
          if (stop()) break;
          const own = ch.fb ? c.from?.id === ch.id : c.username?.toLowerCase() === (ENV.IG_USERNAME || '').toLowerCase();
          if (state.comments[c.id] || own || !coded(c.text || c.message)) continue;
          const age = Date.now() - Date.parse(c.timestamp || c.created_time);
          if (age > 6.8 * DAY || SPAM.test(c.text || c.message || '')) { state.comments[c.id] = 'skip'; continue; }
          // marked before sending: a crash must never lead to a second message
          state.comments[c.id] = 'tried'; save();
          const ok = await send(ch, { comment_id: c.id }, { text: ch.fb ? T.askFB(g) : T.askIG(g) });
          state.comments[c.id] = ok ? 'sent' : 'failed'; save();
          if (ok && !dry) {
            const p = await graph(`${c.id}/${ch.replyPath}`, { message: PUBLIC_OK[turn++ % PUBLIC_OK.length] }, 'POST', tok);
            if (!p.ok) log(`${ch.name} public reply failed: ${err(p)}`);
          }
        }
        after = r.body.paging?.next ? r.body.paging.cursors?.after : null;
        if (!after) break;
      }
    }

    // 2) messages: follow check (Instagram) -> PDF
    const conv = await graph(`${ENV.FB_PAGE_ID}/conversations`, { platform: ch.fb ? 'messenger' : 'instagram', limit: '50',
      fields: 'updated_time,messages.limit(20){id,created_time,from,message}' }, 'GET', tok);
    if (!conv.ok) { log(`${ch.name} conversations failed: ${err(conv)}`); continue; }
    for (const cv of conv.body.data || []) {
      if (stop()) break;
      const msgs = (cv.messages?.data || []).slice().sort((a, b) => Date.parse(b.created_time) - Date.parse(a.created_time));
      const last = msgs[0];
      if (!last || mine(ch, last)) continue; // nothing new from the person
      const t = Date.parse(last.created_time);
      if (CODE && !msgs.some((m) => (mine(ch, m) ? (m.message || '').startsWith(MARK) : coded(m.message)))) continue;
      if ((!CODE && t < since) || Date.now() - t > 23 * HOUR) continue;
      const ours = msgs.filter((m) => mine(ch, m));
      const bot = ours.filter((m) => (m.message || '').startsWith(MARK));
      // Rahul is chatting with this person himself -> stay out of it
      if (!CODE && ours.some((m) => m.message && !m.message.startsWith(MARK) && Date.now() - Date.parse(m.created_time) < 3 * DAY)) continue;
      const lastBot = bot[0]?.message;
      const guide = byText(last.message) || guides.find((x) => lastBot?.includes(x.country)) || latest;
      if (bot.some((m) => m.message.includes(guide.link))) continue; // already has this PDF
      const to = { id: last.from.id };
      if (ch.fb) {
        // no follow check exists on Facebook: first message asks, the next answer gets the PDF
        if (!bot.length) { await send(ch, to, { text: T.askFB(guide), quick_replies: [{ content_type: 'text', title: BUTTON, payload: 'FOLLOWED' }] }); continue; }
      } else {
        const u = await graph(to.id, { fields: 'is_user_follow_business' }, 'GET', tok);
        if (!u.ok) { failed++; log(`ig follow check failed: ${err(u)}`); continue; }
        if (u.body.is_user_follow_business !== true) {
          await send(ch, to, { text: bot.length ? T.notYet() : T.askIG(guide), quick_replies: [{ content_type: 'text', title: BUTTON, payload: 'FOLLOWED' }] });
          continue;
        }
      }
      // link first (always works), then the PDF itself as an attachment
      if (await send(ch, to, { text: T.pdf(guide) }) && guide.file)
        await send(ch, to, { attachment: { type: 'file', payload: { url: guide.file } } });
    }
  }
  const keys = Object.keys(state.comments);
  state.comments = Object.fromEntries(keys.slice(-8000).map((k) => [k, state.comments[k]]));
  save();
  log(`DM run done: ${sent} messages ${dry ? '(dry run, nothing sent)' : 'sent'}, ${failed} failed`);
  if (failed >= 5) process.exitCode = 1;
}

main().catch((e) => { log('ERROR: ' + e.message); process.exit(1); });
