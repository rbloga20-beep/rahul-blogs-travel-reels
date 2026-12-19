// Local test run of the guide DM bot (the live one is worker/index.mjs on Cloudflare).
// usage: DM_REPLIES=on DM_TEST_CODE=word [DM_TEST_IG_MEDIA=id] [DRY_RUN=true] node scripts/dm.mjs
import { ENV, on, log, sleep, graph, readJson, pageToken } from './lib.mjs';
import { runDm } from './dm-core.mjs';

const code = ENV.DM_TEST_CODE || '', dry = on('DRY_RUN');
if (!on('DM_REPLIES')) log('DM replies are switched off');
else if (!code && !dry) log('local runs need DM_TEST_CODE (the live bot runs on Cloudflare)');
else {
  const guides = readJson('guides.json', []);
  if (code && guides.length) Object.assign(guides[guides.length - 1], { ig_media_id: ENV.DM_TEST_IG_MEDIA || '', fb_post_id: ENV.DM_TEST_FB_POST || '' });
  const tok = await pageToken(), seen = new Map();
  const r = await runDm({ graph: (p, q, m) => graph(p, q, m, tok), guides, log, sleep, dry, testCode: code,
    store: { get: async (k) => seen.get(k), set: async (k, v) => { seen.set(k, v); } },
    pageId: ENV.FB_PAGE_ID, igId: ENV.IG_USER_ID, igName: ENV.IG_USERNAME, since: 0 });
  log(`DM run done: ${r.sent} messages ${dry ? '(dry run, nothing sent)' : 'sent'}, ${r.failed} failed`);
}
