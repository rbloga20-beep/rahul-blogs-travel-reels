// Takes the new Meta token from the clipboard, checks it, saves it to .env and the GitHub secret. Never prints it.
// usage: node scripts/save_token.mjs    (copy the token in Meta first)
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { execFileSync } from 'node:child_process';
import { ROOT, GRAPH, ENV } from './lib.mjs';

const ps = (c) => execFileSync('powershell', ['-NoProfile', '-Command', c], { encoding: 'utf8' });
const die = (m) => { console.log('❌ ' + m + '\nकुछ नहीं बदला।'); process.exit(1); };
const NEED = ['pages_show_list', 'business_management', 'instagram_basic', 'instagram_manage_comments', 'instagram_content_publish',
  'pages_read_engagement', 'pages_read_user_content', 'pages_manage_posts', 'pages_manage_engagement', 'instagram_manage_messages', 'pages_messaging', 'pages_manage_metadata'];

const tok = ps('Get-Clipboard -Raw').trim();
if (!/^EAA[A-Za-z0-9]{50,}$/.test(tok)) die('क्लिपबोर्ड में Meta का टोकन नहीं है। Meta में टोकन Copy करके यह कमांड फिर चलाइए।');
const get = async (p) => (await fetch(`${GRAPH}/${p}${p.includes('?') ? '&' : '?'}access_token=${tok}`)).json();
const perms = await get('me/permissions');
if (!perms.data) die('Meta ने यह टोकन नहीं माना।');
const have = perms.data.filter((x) => x.status === 'granted').map((x) => x.permission);
const miss = NEED.filter((x) => !have.includes(x));
if (miss.length) die('टोकन में ये परमिशन नहीं हैं: ' + miss.join(', '));
const page = await get(`${ENV.FB_PAGE_ID}?fields=access_token`);
if (!page.access_token) die('यह टोकन Rahul Blogs Page नहीं खोल पा रहा।');

const f = path.join(ROOT, '.env');
const old = fs.readFileSync(f, 'utf8');
if (!/^META_SYSTEM_TOKEN=.*$/m.test(old)) die('.env में META_SYSTEM_TOKEN वाली लाइन नहीं मिली।');
// GitHub first: if that fails, .env still holds the old working token
try {
  execFileSync('gh', ['secret', 'set', 'META_SYSTEM_TOKEN', '-R', 'rbloga20-beep/rahul-blogs-travel-reels'],
    { input: tok, stdio: ['pipe', 'ignore', 'ignore'], env: { ...process.env, GH_CONFIG_DIR: path.join(os.homedir(), '.config', 'gh-rbloga20') } });
} catch { die('GitHub में टोकन सेव नहीं हुआ।'); }
fs.writeFileSync(f, old.replace(/^META_SYSTEM_TOKEN=.*$/m, () => 'META_SYSTEM_TOKEN=' + tok));
ps("Set-Clipboard -Value ' '");
console.log('✅ नया टोकन सही है और सेव हो गया (.env + GitHub)। क्लिपबोर्ड साफ़ कर दिया।');
