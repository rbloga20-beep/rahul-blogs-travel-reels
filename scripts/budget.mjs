// The last look at the money right before posting (Rahul 2027-01-02: Goa went out with Rs 1,77,500 for 4 days).
// The maker's inspector (maker/budget.py) puts a stamp on every guide whose budget it believes. Here, without any AI, so it always works:
//   'good'  stamp, and the caption shows exactly the total that was stamped, inside the limits
//   'plain' no stamp yet (the AI was busy), but the total is inside the limits: only used when no stamped reel is ready, so no evening stays empty
//   'bad'   never posted
export const LIMITS = { home: [900, 7500], away: [3000, 40000] };                       // rupees a day, everything included
export function money(g, caption, home) {
  if (g.tips || g.series) return { state: 'good', why: 'no budget in this reel' };
  const total = [...new Set([...caption.matchAll(/₹\s?([\d,]+)/g)].map((m) => +m[1].replaceAll(',', '')))], days = +(caption.match(/(\d+) दिन/)?.[1] || 0), b = g.budget || {};
  if (total.length !== 1 || !days) return { state: 'bad', why: `total or days not readable: ${total} / ${days}` };
  const [lo, hi] = LIMITS[home ? 'home' : 'away'], day = total[0] / days;
  if (day < lo || day > hi) return { state: 'bad', why: `Rs ${Math.round(day)} a day is outside ${lo}-${hi}` };
  if (!b.ok) return { state: 'plain', why: 'not stamped yet' };
  return b.total === total[0] && b.days === days ? { state: 'good', why: `Rs ${total[0]} for ${days} days` } : { state: 'bad', why: `caption says ${total[0]} / ${days} days, stamped was ${b.total} / ${b.days}` };
}
