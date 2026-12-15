// Store tablets report screen wake/sleep (and app start) here; the Tidbyt reads the summary.
// POST /ping   Authorization: Bearer <write key>  {store, name, event: wake|sleep|start, at: epoch ms, hours}
// GET  /status Authorization: Bearer <read key>   -> {now, stores: [{id, name, status: ok|warn|bad|unknown, missed, last}]}
// The Worker keeps only SHA-256 hashes of the keys (vars WRITE_KEY_SHA256, READ_KEY_SHA256).
//
// It also keeps the BMW 840i status for the Tidbyt (BMW CarData API, 50 calls a day):
// cron "7 3-21 * * *" (hourly, Minsk 06:07-00:07, none at night)   refresh the BMW token, read the car, store it in KV car:data
// GET  /car            Authorization: Bearer <read key>  -> {data: {fuel, liters, range, odo, lock, lat, lon, at}, fetched, error}
// POST /car/refresh     Authorization: Bearer <write key>  -> read the car now (one of the 50 daily calls)
// POST /car/bootstrap  Authorization: Bearer <write key> {refresh_token}  -> first sign-in, then one read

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
    if (req.method === 'GET' && url.pathname === '/car') {
      if (!(await keyMatches(token, env.READ_KEY_SHA256))) return text('forbidden', 403);
      const [data, meta] = await Promise.all([env.STATUS.get('car:data', 'json'), env.STATUS.get('car:meta', 'json')]);
      return Response.json({ data, ...(meta || {}) });
    }
    if (req.method === 'POST' && url.pathname === '/car/bootstrap') {
      if (!(await keyMatches(token, env.WRITE_KEY_SHA256))) return text('forbidden', 403);
      const body = await req.json().catch(() => ({}));
      if (typeof body.refresh_token !== 'string' || body.refresh_token.length < 10) return text('bad token', 400);
      await env.STATUS.put('car:tokens', JSON.stringify({ refresh_token: body.refresh_token, access_token: null, expires: 0 }));
      const result = await updateCar(env);
      return Response.json(result);
    }
    if (req.method === 'POST' && url.pathname === '/car/refresh') {
      if (!(await keyMatches(token, env.WRITE_KEY_SHA256))) return text('forbidden', 403);
      return Response.json(await updateCar(env));
    }
    return text('not found', 404);
  },

  async scheduled(event, env, ctx) {
    ctx.waitUntil(updateCar(env));
  },
};

const BMW_CLIENT_ID = 'e678d701-52fb-47f1-bc1f-4d7568cf084a';
const BMW_VIN = 'WBAGV41070CJ81647';
const BMW_KEYS = {
  fuel: 'vehicle.drivetrain.fuelSystem.level',
  liters: 'vehicle.drivetrain.fuelSystem.remainingFuel',
  range: 'vehicle.drivetrain.lastRemainingRange',
  odo: 'vehicle.vehicle.travelledDistance',
  lock: 'vehicle.cabin.door.lock.status',
  lat: 'vehicle.cabin.infotainment.navigation.currentLocation.latitude',
  lon: 'vehicle.cabin.infotainment.navigation.currentLocation.longitude',
};
const CARDATA = 'https://api-cardata.bmwgroup.com';

// The container lists the keys we read; a new one is made when BMW_KEYS changes (BMW allows 10 per user).
async function bmwContainer(env, access) {
  const want = Object.values(BMW_KEYS).sort().join(',');
  const have = await env.STATUS.get('car:container', 'json');
  if (have && have.keys === want) return have.id;
  const res = await fetch(`${CARDATA}/customers/containers`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${access}`, 'x-version': 'v1', Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: 'tidbyt', purpose: 'Tidbyt display', technicalDescriptors: Object.values(BMW_KEYS) }),
  });
  const c = await res.json().catch(() => ({}));
  if (!res.ok || !c.containerId) throw new Error(`container create failed: ${res.status} ${JSON.stringify(c).slice(0, 200)}`);
  await env.STATUS.put('car:container', JSON.stringify({ id: c.containerId, keys: want }));
  return c.containerId;
}

async function bmwToken(env) {
  const tok = await env.STATUS.get('car:tokens', 'json');
  if (!tok) throw new Error('no BMW sign-in yet');
  if (tok.access_token && tok.expires > Date.now() + 60_000) return tok.access_token;
  const res = await fetch('https://customer.bmwgroup.com/gcdm/oauth/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded', Accept: 'application/json' },
    body: new URLSearchParams({ grant_type: 'refresh_token', refresh_token: tok.refresh_token, client_id: BMW_CLIENT_ID }),
  });
  const d = await res.json().catch(() => ({}));
  if (!res.ok || !d.access_token) throw new Error(`token refresh failed: ${res.status} ${d.error || ''} ${d.error_description || ''}`.trim());
  await env.STATUS.put('car:tokens', JSON.stringify({
    refresh_token: d.refresh_token || tok.refresh_token,
    access_token: d.access_token,
    expires: Date.now() + (d.expires_in || 3600) * 1000,
  }));
  return d.access_token;
}

async function updateCar(env) {
  const now = Date.now();
  try {
    const access = await bmwToken(env);
    const container = await bmwContainer(env, access);
    const res = await fetch(`${CARDATA}/customers/vehicles/${BMW_VIN}/telematicData?containerId=${container}`, {
      headers: { Authorization: `Bearer ${access}`, 'x-version': 'v1', Accept: 'application/json' },
    });
    if (!res.ok) throw new Error(`CarData ${res.status} ${(await res.text()).slice(0, 200)}`);
    const t = (await res.json()).telematicData || {};
    const val = (k) => (t[k] ? t[k].value : null);
    const num = (k) => (val(k) == null ? null : Number(val(k)));
    const data = {
      fuel: num(BMW_KEYS.fuel),
      liters: num(BMW_KEYS.liters),
      range: num(BMW_KEYS.range),
      odo: num(BMW_KEYS.odo),
      lock: val(BMW_KEYS.lock),
      lat: num(BMW_KEYS.lat),
      lon: num(BMW_KEYS.lon),
      at: (t[BMW_KEYS.odo] || t[BMW_KEYS.fuel] || {}).timestamp || null,
    };
    if (data.fuel != null) await env.STATUS.put('car:data', JSON.stringify(data));
    await env.STATUS.put('car:meta', JSON.stringify({ fetched: now, error: null }));
    return { ok: true, data };
  } catch (e) {
    const meta = (await env.STATUS.get('car:meta', 'json')) || {};
    await env.STATUS.put('car:meta', JSON.stringify({ ...meta, error: String(e.message || e), failed: now }));
    return { ok: false, error: String(e.message || e) };
  }
}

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
