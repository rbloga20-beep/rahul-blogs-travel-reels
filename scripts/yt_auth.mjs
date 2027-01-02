// One time, on the laptop: connects the YouTube channel. Prints Google's consent address; after "Allow" the key goes straight into .env (never shown).
import fs from 'node:fs'; import http from 'node:http'; import crypto from 'node:crypto';
import { ENV } from './lib.mjs';
const F = new URL('../.env', import.meta.url), PORT = 8767, redirect = `http://127.0.0.1:${PORT}`, state = crypto.randomBytes(16).toString('hex');
if (!ENV.YT_CLIENT_ID || !ENV.YT_CLIENT_SECRET) { console.log('YT_CLIENT_ID / YT_CLIENT_SECRET missing in .env'); process.exit(1); }
const s = http.createServer(async (q, a) => {
  const p = new URL(q.url, redirect).searchParams; if (!p.get('code') || p.get('state') !== state) { a.end('waiting for Google'); return; }
  const j = await (await fetch('https://oauth2.googleapis.com/token', { method: 'POST', body: new URLSearchParams({ code: p.get('code'), client_id: ENV.YT_CLIENT_ID, client_secret: ENV.YT_CLIENT_SECRET, redirect_uri: redirect, grant_type: 'authorization_code' }) })).json();
  const c = j.access_token && (await (await fetch('https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true', { headers: { Authorization: 'Bearer ' + j.access_token } })).json()).items?.[0];
  if (!j.refresh_token || c?.id !== 'UCGvzSG4Sej15xUbbmEQCxtw') { a.end('Not connected: ' + (c ? 'wrong channel ' + c.snippet.title : j.error || 'no key')); console.log('NOT CONNECTED', c?.snippet.title || j.error); return; }
  const t = fs.readFileSync(F, 'utf8').replace(/^\uFEFF/, '').split(/\r?\n/).filter((l) => !l.startsWith('YT_REFRESH_TOKEN=')).join('\n').trimEnd();
  fs.writeFileSync(F, `${t}\nYT_REFRESH_TOKEN=${j.refresh_token}\n`); a.end('Connected: ' + c.snippet.title + '. You can close this tab.'); console.log('CONNECTED', c.snippet.title); s.close(); process.exit(0);
});
s.listen(PORT, '127.0.0.1', () => console.log('https://accounts.google.com/o/oauth2/v2/auth?' + new URLSearchParams({ client_id: ENV.YT_CLIENT_ID, redirect_uri: redirect, response_type: 'code', access_type: 'offline', prompt: 'consent select_account', state,
  scope: 'https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/youtube.force-ssl' })));
