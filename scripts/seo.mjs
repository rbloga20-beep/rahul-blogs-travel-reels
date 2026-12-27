// The research agent's texts (maker/viral.py -> research/seo.json) for the posting jobs. Everything here is optional: a missing, old or
// odd entry gives null and the reel goes out with its usual caption and title. Switch: repository variable SEO_AUTO (off = never used).
import { ENV, readJson } from './lib.mjs';

const TAG = /^#[\p{L}\p{M}\p{N}_]{3,30}$/u, digits = (s) => (s.replace(/(?<=\d),(?=\d)/g, '').match(/\d+/g) || []);
export function seo(key, caption, now = Date.now()) {
  if (ENV.SEO_AUTO === 'off') return null;
  const s = readJson('research/seo.json', {})[key];
  if (!s || !(now - Date.parse(s.date) < 10 * 864e5) || !Array.isArray(s.hashtags) || s.hashtags.length !== 3 || !s.hashtags.every((t) => TAG.test(t))) return null;
  // no number may appear in the title that the reel's own caption does not state (the year is allowed)
  const have = new Set([...digits(caption), String(new Date(now).getFullYear()), String(new Date(now).getFullYear() + 1)]);
  const title = typeof s.title === 'string' && s.title.length <= 95 && s.title.includes('जा रहे हो?') && !/[<>]/.test(s.title) && digits(s.title).every((n) => have.has(n)) ? s.title : null;
  const tags = (Array.isArray(s.tags) ? s.tags : []).filter((t) => typeof t === 'string' && t && !/[<>,"]/.test(t));
  return { title, tags: tags.join('   ').length <= 480 ? tags : tags.slice(0, 8), hashtags: s.hashtags, description: typeof s.description === 'string' ? s.description : '' };
}
// Instagram and Facebook: the caption stays word for word, only its hashtag line gets the researched ones (five at most, Instagram's limit)
export function withTags(caption, s) {
  if (!s) return caption;
  const L = caption.split('\n'), i = L.findLastIndex((l) => l.startsWith('#')); if (i < 0) return caption;
  const old = L[i].match(/#[\p{L}\p{M}\p{N}_]+/gu) || [], seen = new Set(), out = [];
  for (const t of [...s.hashtags, old[0], '#RahulBlogs']) if (t && !seen.has(t.toLowerCase())) { seen.add(t.toLowerCase()); out.push(t); }
  L[i] = out.slice(0, 5).join(' '); return L.join('\n');
}
