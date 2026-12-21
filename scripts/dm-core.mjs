// Guide reels: any comment -> follow check -> follower: itinerary at once; everyone else: "Have you followed me?" YES / NO.
// YES -> follow check again -> itinerary, or "please follow first". NO -> "please follow first". (Rahul's rule, 2026-12-19)
// Shared by worker/index.mjs (live, Cloudflare) and scripts/dm.mjs (local test run).
// Meta rules: one private reply per comment within 7 days; other messages only within 24 h of the person's own message.
// Instagram shows the follow only for people who have written to us before (else error 230), so new people get the question.
// Facebook: no follow check exists, and Messenger refuses every later message to outsiders without App Review (error 10,
// tested 2026-12-19). Only the one private reply to a comment is allowed, so there the link goes out in that first DM.
// PRIVACY: names, user ids and message texts are never stored or logged; only comment ids are stored.
const HOUR = 3600e3, DAY = 24 * HOUR;
const MARK = '🧳'; // starts every bot message, so messages Rahul typed himself can be told apart
const NO = /^\s*(no+|nope|nahi+n?|नहीं|नही|ना)(?![\p{L}\p{M}])/iu;
const SPAM = /(https?:\/\/|www\.|t\.me|crypto|bitcoin|porn)/i;

const doc = (g) => g.what || `${g.country} की पूरी Itinerary`;      // a tips reel sends a checklist, not an itinerary
const texts = (me) => ({
  ask: (g) => `${MARK} Thank you! ❤️ आपकी ${doc(g)} तैयार है।\n\nHave you followed me? 👇`,
  notYet: () => `${MARK} आपने अभी Follow नहीं किया है। पहले ${me} को Follow कर लीजिए, फिर YES दबाइए, मैं आपको PDF भेज दूँगा।`,
  pdf: (g) => `${MARK} ये रही आपकी ${doc(g)} (PDF):\n${g.link}\n\nSave कर लीजिए और साथ जाने वाले दोस्तों को भी भेज दीजिए। शुभ यात्रा! ✈️`,
  fb: (g) => `${MARK} Thank you! ❤️ ये रही आपकी ${doc(g)} (PDF):\n${g.link}\n\nऐसी और guides के लिए हमारे Page "Rahul Blogs" को Follow कर लीजिए। शुभ यात्रा! ✈️`,
});
// public line under the comment, only after the DM really went out; they take turns so it never looks copy-pasted
export const PUBLIC_OK = [
  "Thank you for commenting! ❤️ I've sent the itinerary to your inbox, please check 📩",
  'Thanks for the love! 🙌 Your itinerary is waiting in your inbox, go check your DMs 📩',
  "Thank you so much! 😍 Just sent you a DM for the itinerary, please check your inbox ✈️",
  "Done! ✅ Thanks for commenting, check your DMs for the itinerary 📩 (see Message Requests too)",
  "Sent! 🚀 Thank you for commenting, your itinerary is in your inbox. Happy travels! 🌴",
];
// Error number only: Meta's error texts can contain user ids
const err = (r) => `HTTP ${r.status} code ${r.body?.error?.code ?? '-'}/${r.body?.error?.error_subcode ?? '-'}`;

/** graph(path, params, method) -> {ok,status,body}; store.get(id)/set(id, value) keeps comment ids.
 *  testCode: answer only chats/comments that contain it. maxSend / maxPages keep a run inside free limits. */
export async function runDm({ graph, guides, store, log, sleep, pageId, igId, igName, since, testCode = '', dry = false,
  maxSend = 40, maxPages = 10, chats = 50 }) {
  const latest = guides[guides.length - 1];
  if (!latest) { log('no guides yet'); return { sent: 0, failed: 0, more: false }; }
  const T = texts(`@${igName}`), code = testCode.toLowerCase(), name = String(igName || '').toLowerCase();
  const coded = (t) => !code || String(t || '').toLowerCase().includes(code);
  const byText = (t) => guides.find((g) => g.words.some((w) => String(t || '').toLowerCase().includes(w)));
  let sent = 0, failed = 0, turn = Math.floor(Math.random() * PUBLIC_OK.length);
  const stop = () => sent >= maxSend || failed >= 5;

  const send = async (ch, recipient, message) => {
    if (dry) { sent++; return true; }
    // Instagram too goes through the PAGE id: <IG id>/messages refuses with 200/2534066 (tested 2026-12-19)
    const r = await graph(`${pageId}/messages`, { recipient, message, ...(ch.fb ? { messaging_type: 'RESPONSE' } : {}) }, 'POST');
    if (!r.ok) { failed++; log(`${ch.name} message failed: ${err(r)}`); return false; }
    sent++; await sleep(1000); return true;
  };
  const channels = [
    { name: 'ig', fb: false, id: igId, post: 'ig_media_id', fields: 'id,text,username,timestamp,from{id}', replyPath: 'replies' },
    { name: 'fb', fb: true, id: pageId, post: 'fb_post_id', fields: 'id,message,from{id},created_time', replyPath: 'comments' },
  ].filter((c) => c.id);
  const mine = (ch, m) => m.from?.id === ch.id || (!ch.fb && !!name && m.from?.username?.toLowerCase() === name);
  const yesNo = [{ content_type: 'text', title: 'YES ✅', payload: 'YES' }, { content_type: 'text', title: 'NO ❌', payload: 'NO' }];
  const follows = async (id) => (id ? graph(id, { fields: 'is_user_follow_business' }, 'GET') : { ok: false, status: 0 });

  for (const ch of channels) {
    // 1) comments on the guide reels -> one private reply + one public line
    for (const g of guides) {
      if (!g[ch.post]) continue;
      let after = null;
      for (let page = 0; page < maxPages && !stop(); page++) {
        const r = await graph(`${g[ch.post]}/comments`, { fields: ch.fields, limit: '50',
          ...(ch.fb ? { filter: 'stream', order: 'reverse_chronological' } : {}), ...(after ? { after } : {}) }, 'GET');
        if (!r.ok) { log(`${ch.name} comments failed: ${err(r)}`); break; }
        let fresh = 0;
        for (const c of r.body.data || []) {
          if (stop()) break;
          const own = ch.fb ? c.from?.id === ch.id : c.username?.toLowerCase() === name;
          if (own || !coded(c.text || c.message) || await store.get(c.id)) continue;
          fresh++;
          const age = Date.now() - Date.parse(c.timestamp || c.created_time);
          if (age > 6.8 * DAY || SPAM.test(c.text || c.message || '')) { await store.set(c.id, 'skip'); continue; }
          // marked before sending: a crash must never lead to a second message
          await store.set(c.id, 'tried');
          const known = !ch.fb && (await follows(c.from?.id)).body?.is_user_follow_business === true;
          const ok = await send(ch, { comment_id: c.id }, ch.fb ? { text: T.fb(g) } : known ? { text: T.pdf(g) } : { text: T.ask(g), quick_replies: yesNo });
          // the file itself is only allowed within 24 h of the person's own message; the link above is enough otherwise
          if (ok && known && g.file && !dry)
            await graph(`${pageId}/messages`, { recipient: { id: c.from.id }, message: { attachment: { type: 'file', payload: { url: g.file } } } }, 'POST');
          await store.set(c.id, ok ? 'sent' : 'failed');
          if (ok && !dry) {
            const p = await graph(`${c.id}/${ch.replyPath}`, { message: PUBLIC_OK[turn++ % PUBLIC_OK.length].replace('itinerary', g.what ? 'checklist' : 'itinerary') }, 'POST');
            if (!p.ok) log(`${ch.name} public reply failed: ${err(p)}`);
          }
        }
        after = r.body.paging?.next ? r.body.paging.cursors?.after : null;
        if (!after || !fresh) break; // newest first: a page without anything new means the rest is done
      }
    }
    // 2) messages: follow check -> PDF. Instagram only: Messenger chats are Rahul's own to answer (see the top)
    if (ch.fb) continue;
    const conv = await graph(`${pageId}/conversations`, { platform: 'instagram', limit: String(chats),
      fields: 'updated_time,messages.limit(20){id,created_time,from,message}' }, 'GET');
    if (!conv.ok) { log(`${ch.name} conversations failed: ${err(conv)}`); continue; }
    for (const cv of conv.body.data || []) {
      if (stop()) break;
      const msgs = (cv.messages?.data || []).slice().sort((a, b) => Date.parse(b.created_time) - Date.parse(a.created_time));
      const last = msgs[0];
      if (!last || mine(ch, last)) continue; // nothing new from the person
      const t = Date.parse(last.created_time);
      const ours = msgs.filter((m) => mine(ch, m)), bot = ours.filter((m) => (m.message || '').startsWith(MARK));
      if (code && !bot.length && !msgs.some((m) => !mine(ch, m) && coded(m.message))) continue;
      if ((!code && t < since) || Date.now() - t > 23 * HOUR) continue;
      // Rahul is chatting with this person himself -> stay out of it
      if (!code && ours.some((m) => m.message && !m.message.startsWith(MARK) && Date.now() - Date.parse(m.created_time) < 3 * DAY)) continue;
      const lastBot = bot[0]?.message;
      const guide = byText(last.message) || guides.find((x) => lastBot?.includes(x.country)) || latest;
      if (lastBot?.includes(guide.link)) continue; // just got this PDF (a newer comment asks again, so then it is sent again)
      const to = { id: last.from.id };
      if (bot.length && NO.test(last.message || '')) { await send(ch, to, { text: T.notYet(), quick_replies: yesNo }); continue; }
      const u = await follows(to.id);
      if (!u.ok) { failed++; log(`ig follow check failed: ${err(u)}`); continue; }
      if (u.body.is_user_follow_business !== true) {
        await send(ch, to, { text: bot.length ? T.notYet() : T.ask(guide), quick_replies: yesNo });
        continue;
      }
      // link first (always works), then the PDF itself as an attachment
      if (await send(ch, to, { text: T.pdf(guide) }) && guide.file)
        await send(ch, to, { attachment: { type: 'file', payload: { url: guide.file } } });
    }
  }
  return { sent, failed, more: sent >= maxSend };
}
