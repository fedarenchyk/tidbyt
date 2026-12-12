// Store tablets report screen wake/sleep (and app start) here; the Tidbyt reads the summary.
// POST /ping   Authorization: Bearer <write key>  {store, name, event: wake|sleep|start, at: epoch ms, hours}
// GET  /status Authorization: Bearer <read key>   -> {now, stores: [{id, name, status: ok|warn|bad|unknown, missed, last}]}
// The Worker keeps only SHA-256 hashes of the keys (vars WRITE_KEY_SHA256, READ_KEY_SHA256).

const EVENTS = ['wake', 'sleep', 'start'];
const MINSK_OFFSET_MS = 3 * 3600_000; // Belarus is UTC+3 all year
const GRACE_MS = 30 * 60_000; // a report up to 30 min late still counts

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const auth = req.headers.get('authorization') || '';
    const token = auth.startsWith('Bearer ') ? auth.slice(7) : '';
    if (req.method === 'POST' && url.pathname === '/ping') {
      if (!(await keyMatches(token, env.WRITE_KEY_SHA256))) return text('forbidden', 403);
      let body;
      try {
        body = await req.json();
      } catch {
        return text('bad json', 400);
      }
      const { store, name, event, at, hours } = body || {};
      if (!/^[a-z0-9-]{1,40}$/.test(String(store)) || !EVENTS.includes(event) || !Number.isFinite(at)) {
        return text('bad ping', 400);
      }
      if (!validHours(hours)) return text('bad hours', 400);
      const key = `store:${store}`;
      const cur = JSON.parse((await env.STATUS.get(key)) || '{}');
      if (!(cur[event] >= at)) cur[event] = at;
      cur.name = String(name || store).slice(0, 60);
      cur.hours = hours;
      await env.STATUS.put(key, JSON.stringify(cur));
      return Response.json({ ok: true });
    }
    if (req.method === 'GET' && url.pathname === '/status') {
      if (!(await keyMatches(token, env.READ_KEY_SHA256))) return text('forbidden', 403);
      const now = Date.now();
      const list = await env.STATUS.list({ prefix: 'store:' });
      const stores = [];
      for (const k of list.keys) {
        const rec = JSON.parse(await env.STATUS.get(k.name));
        stores.push({ id: k.name.slice(6), name: rec.name, ...summarize(rec, now) });
      }
      return Response.json({ now, stores });
    }
    return text('not found', 404);
  },
};

async function keyMatches(token, expectedHex) {
  if (!token || !expectedHex) return false;
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(token));
  const hex = [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('');
  return hex === expectedHex;
}

function text(s, status) {
  return new Response(s, { status });
}

function validTime(t) {
  return t && Number.isInteger(t.hour) && Number.isInteger(t.minute) && t.hour >= 0 && t.hour < 24 && t.minute >= 0 && t.minute < 60;
}

function validHours(h) {
  if (!h || !validTime(h.open) || !validTime(h.close)) return false;
  return Object.entries(h.closeOn || {}).every(([d, t]) => /^[0-6]$/.test(d) && validTime(t));
}

// Times when the tablet should have reported: wake at opening, sleep at closing, Minsk time.
export function expectedEvents(hours, now, days = 4) {
  const out = [];
  const local = new Date(now + MINSK_OFFSET_MS);
  for (let i = days; i >= 0; i--) {
    const day = Date.UTC(local.getUTCFullYear(), local.getUTCMonth(), local.getUTCDate() - i);
    const weekday = new Date(day).getUTCDay();
    const close = (hours.closeOn && hours.closeOn[weekday]) || hours.close;
    const at = (t) => day + (t.hour * 60 + t.minute) * 60_000 - MINSK_OFFSET_MS;
    out.push(at(hours.open), at(close));
  }
  return out;
}

// ok: nothing missed; warn: one expected report missing; bad: two or more.
export function summarize(rec, now) {
  const last = Math.max(...EVENTS.map((e) => rec[e] || 0));
  if (!last || !rec.hours) return { status: 'unknown', missed: 0, last: null };
  const missed = expectedEvents(rec.hours, now).filter((t) => t > last + GRACE_MS && t + GRACE_MS < now).length;
  return { status: missed === 0 ? 'ok' : missed === 1 ? 'warn' : 'bad', missed, last };
}
