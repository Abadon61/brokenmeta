// "Mon personnage" (2026-12-12): public character lookup and Battle.net login.
//
// Blizzard's WoW: Forever profile API (namespace profile-forever-{region}): characters have no realm, their slug is
// name-surname; they appear from level 10 and after a logout; a player who turned off "Community Sites and Apps" in the
// Battle.net privacy settings answers 404.
//
//   GET    /v1/bnet/char?region=&slug=&lang=   public sheet of one character, trimmed (nothing stored, 5 min edge cache)
//   GET    /v1/bnet/login?challenge=&ret=      -> Battle.net authorization page (scopes openid wow.profile)
//   GET    /v1/bnet/callback                   -> back to the site with a one-time ticket in the URL fragment
//   POST   /v1/bnet/session  { ticket, verifier } -> { token }   (30 days, sent as Bearer)
//   GET    /v1/bnet/me       the account's characters + the saved goals and measures
//   PUT    /v1/bnet/me       { state }         saves goals and measures (32 KB at most)
//   POST   /v1/bnet/logout   ends this session
//   DELETE /v1/bnet/me       erases the account's data here
//
// What is stored: a salted hash of the Battle.net account id (never the id, the BattleTag, the e-mail or Blizzard's token),
// the list of the account's Forever characters, the goals and measures. Accounts unused for 12 months are purged.
import type { Env } from "./index";

export interface BnetEnv extends Env { BLIZZARD_CLIENT_ID: string; BLIZZARD_CLIENT_SECRET: string }
type J = (data: unknown, status: number, extra?: Record<string, string>) => Response;

const REGIONS = ["eu", "us", "kr", "tw"];
const OAUTH = "https://oauth.battle.net";
const SESSION_DAYS = 30, IDLE_DAYS = 365, LOGIN_MIN = 10, STATE_MAX = 32_768, LOOKUPS_PER_HOUR = 120;
const now = () => Math.floor(Date.now() / 1000);
const hex = (b: ArrayBuffer | Uint8Array) => [...new Uint8Array(b as ArrayBuffer)].map((x) => x.toString(16).padStart(2, "0")).join("");
const sha = async (s: string) => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
const rnd = (n: number) => hex(crypto.getRandomValues(new Uint8Array(n)));

let appToken: { v: string; exp: number } | null = null;
const basic = (env: BnetEnv) => "Basic " + btoa(`${env.BLIZZARD_CLIENT_ID}:${env.BLIZZARD_CLIENT_SECRET}`);

async function token(env: BnetEnv): Promise<string> {
  if (appToken && appToken.exp > now() + 60) return appToken.v;
  const r = await fetch(`${OAUTH}/token`, { method: "POST", headers: { Authorization: basic(env), "Content-Type": "application/x-www-form-urlencoded" }, body: "grant_type=client_credentials" });
  if (!r.ok) throw new Error(`blizzard token ${r.status}`);
  const d: any = await r.json();
  appToken = { v: d.access_token, exp: now() + d.expires_in };
  return appToken.v;
}

async function api(region: string, path: string, locale: string, tok: string): Promise<{ status: number; data: any }> {
  const r = await fetch(`https://${region}.api.blizzard.com${path}?namespace=profile-forever-${region}&locale=${locale}`, { headers: { Authorization: `Bearer ${tok}` } });
  return { status: r.status, data: r.ok ? await r.json() : null };
}

// "Judgement Judy" / "judgement-judy" -> the API's slug; letters of any alphabet, an apostrophe or a hyphen inside
export function slugOf(raw: string): string | null {
  const s = raw.normalize("NFC").trim().toLowerCase().replace(/\s+/g, "-");
  return /^[\p{L}\p{M}'’-]{2,40}$/u.test(s) ? s : null;
}

// keeps only what the page uses
function trim(region: string, slug: string, sum: any, eq: any, st: any, sp: any, pr: any, media: any) {
  const asset = (k: string) => (media?.assets || []).find((a: any) => a.key === k)?.value;
  const num = (v: any) => (v && typeof v === "object" ? v.effective ?? v.value : v);
  const sheet: Record<string, number> = {};
  for (const k of ["health", "strength", "agility", "stamina", "intellect", "spirit", "attack_power", "ranged_attack_power", "spell_power", "spell_healing", "melee_hit", "ranged_hit", "spell_hit", "melee_crit", "ranged_crit",
    "spell_crit", "melee_haste", "ranged_haste", "spell_haste", "expertise", "armor", "defense", "dodge", "parry", "block", "mana_regen"]) {
    const v = num(st?.[k]);
    if (typeof v === "number") sheet[k] = Math.round(v * 100) / 100;
  }
  return {
    region, slug: sum.character?.slug || slug, name: sum.name, surname: sum.surname || "", level: sum.level, race: { id: sum.race?.id, name: sum.race?.name }, cls: sum.character_class?.id,
    faction: sum.faction?.type, guild: sum.guild?.name || null, seen: sum.last_login_timestamp || null,
    media: { full: asset("main-raw") || null, avatar: asset("avatar") || null }, sheet,
    items: (eq?.equipped_items || []).filter((i: any) => !["SHIRT", "TABARD", "AMMO"].includes(i.slot?.type)).map((i: any) => ({
      slot: i.slot.type, id: i.item.id, name: i.name, q: i.quality?.type, ilvl: i.level?.value ?? null, bonus: i.bonus_list || [],
      ench: (i.enchantments || []).filter((e: any) => !e.enchantment_slot?.id).map((e: any) => ({ id: e.enchantment_id, text: e.display_string }))[0] || null,   // slot 0 = permanent enchant; 8 = weapon imbue (Windfury...), 1 = temporary
      set: i.set ? { id: i.set.item_set?.id, name: i.set.item_set?.name, worn: (i.set.items || []).filter((x: any) => x.is_equipped).length, of: (i.set.items || []).length } : null,
    })),
    groups: (sp?.specialization_groups || []).map((g: any) => ({
      active: !!g.is_active,
      talents: (g.specializations || []).flatMap((s: any) => (s.talents || []).map((t: any) => [t.talent?.name || t.spell_tooltip?.spell?.name, t.talent_rank])),
    })),
    profs: [...(pr?.primaries || []), ...(pr?.secondaries || [])].map((p: any) => ({ id: p.profession?.id, name: p.profession?.name, pts: Math.max(0, ...(p.tiers || []).map((t: any) => t.skill_points || 0)) })),
  };
}

async function getChar(request: Request, url: URL, env: BnetEnv, j: J, limited: (max: number) => Promise<boolean>): Promise<Response> {
  const region = url.searchParams.get("region") || "", slug = slugOf(url.searchParams.get("slug") || ""), lang = url.searchParams.get("lang") === "fr" ? "fr" : "en";
  if (!REGIONS.includes(region)) return j({ error: "bad_region" }, 400);
  if (!slug || !slug.includes("-")) return j({ error: "bad_name" }, 400);
  const key = new Request(`https://cache.brokenmeta/char2/${region}/${encodeURIComponent(slug)}/${lang}`);
  const cache = (caches as any).default as Cache;
  const hit = await cache.match(key);
  if (hit) return j(await hit.json(), 200, { "X-Cache": "hit" });
  if (await limited(LOOKUPS_PER_HOUR)) return j({ error: "rate_limited" }, 429, { "Retry-After": "3600" });
  const tok = await token(env), base = `/profile/wow/character/${encodeURIComponent(slug)}`, loc = lang === "fr" ? "fr_FR" : "en_US";
  const sum = await api(region, base, loc, tok);
  if (sum.status === 404 || sum.status === 403) return j({ error: "not_found" }, 404);
  if (!sum.data) return j({ error: "blizzard", status: sum.status }, 502);
  // talents in English: that is how the page finds them in the engine's trees
  const [eq, st, sp, pr, md] = await Promise.all([api(region, base + "/equipment", loc, tok), api(region, base + "/statistics", loc, tok), api(region, base + "/specializations", "en_US", tok),
    api(region, base + "/professions", loc, tok), api(region, base + "/character-media", loc, tok)]);
  if (!eq.data) return j({ error: "no_gear" }, 404);
  const out = trim(region, slug, sum.data, eq.data, st.data, sp.data, pr.data, md.data);
  await cache.put(key, new Response(JSON.stringify(out), { headers: { "Content-Type": "application/json", "Cache-Control": "max-age=300" } }));
  return j(out, 200);
}

const RET = /^\/(en\/)?wow-forever\/[a-z0-9/-]*$/;
const redirectUri = (url: URL) => `${url.origin}/v1/bnet/callback`;

async function login(url: URL, env: BnetEnv, j: J): Promise<Response> {
  const challenge = url.searchParams.get("challenge") || "", ret = url.searchParams.get("ret") || "";
  if (!/^[0-9a-f]{64}$/.test(challenge) || !RET.test(ret)) return j({ error: "bad_request" }, 400);
  const state = rnd(24);
  await env.DB.prepare("INSERT INTO bnet_logins (id, challenge, ret, created_at) VALUES (?, ?, ?, ?)").bind(await sha(state), challenge, ret, now()).run();
  const q = new URLSearchParams({ client_id: env.BLIZZARD_CLIENT_ID, redirect_uri: redirectUri(url), response_type: "code", scope: "openid wow.profile", state });
  return Response.redirect(`${OAUTH}/authorize?${q}`, 302);
}

async function accountChars(tok: string): Promise<any[]> {
  const all = await Promise.all(REGIONS.map(async (region) => {
    const r = await api(region, "/profile/user/wow", "en_US", tok).catch(() => ({ status: 0, data: null }));
    return (r.data?.wow_accounts || []).flatMap((a: any) => (a.characters || []).map((c: any) => ({
      region, name: c.name, surname: c.surname || "", slug: c.slug || `${c.name}-${c.surname || ""}`.toLowerCase(), level: c.level, cls: c.playable_class?.id, race: c.playable_race?.id, faction: c.faction?.type,
    })));
  }));
  return all.flat().filter((c) => c.surname).sort((a, b) => b.level - a.level).slice(0, 100);
}

async function callback(url: URL, env: BnetEnv): Promise<Response> {
  const state = url.searchParams.get("state") || "", code = url.searchParams.get("code");
  const row = await env.DB.prepare("DELETE FROM bnet_logins WHERE id = ? RETURNING challenge, ret, created_at").bind(await sha(state)).first<{ challenge: string; ret: string; created_at: number }>();
  const back = (ret: string, frag: string) => Response.redirect(`${env.CORS_ORIGIN}${ret}#${frag}`, 302);
  if (!row || row.created_at < now() - LOGIN_MIN * 60) return back("/wow-forever/mon-personnage/", "bnet_error=expired");
  if (!code) return back(row.ret, "bnet_error=refused");                       // the player said no on Battle.net's page
  const r = await fetch(`${OAUTH}/token`, { method: "POST", headers: { Authorization: basic(env), "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ grant_type: "authorization_code", code, redirect_uri: redirectUri(url) }) });
  if (!r.ok) return back(row.ret, "bnet_error=token");
  const tok: string = ((await r.json()) as any).access_token;
  const who = await fetch(`${OAUTH}/userinfo`, { headers: { Authorization: `Bearer ${tok}` } });
  const sub = who.ok ? String(((await who.json()) as any).sub || "") : "";
  if (!sub) return back(row.ret, "bnet_error=account");
  const uid = await sha(`bnet|${env.IP_SALT}|${sub}`), chars = await accountChars(tok), ticket = rnd(24);
  await env.DB.batch([
    env.DB.prepare("INSERT INTO bnet_users (id, chars, created_at, seen_at) VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET chars = excluded.chars, seen_at = excluded.seen_at").bind(uid, JSON.stringify(chars), now(), now()),
    env.DB.prepare("INSERT INTO bnet_tickets (id, user_id, challenge, created_at) VALUES (?, ?, ?, ?)").bind(await sha(ticket), uid, row.challenge, now()),
  ]);
  return back(row.ret, `bnet=${ticket}`);
}

// the ticket only works with the secret kept by the browser that started the login
async function session(request: Request, env: BnetEnv, j: J): Promise<Response> {
  const b: any = await request.json().catch(() => null);
  if (typeof b?.ticket !== "string" || typeof b?.verifier !== "string") return j({ error: "bad_request" }, 400);
  const row = await env.DB.prepare("DELETE FROM bnet_tickets WHERE id = ? RETURNING user_id, challenge, created_at").bind(await sha(b.ticket)).first<{ user_id: string; challenge: string; created_at: number }>();
  if (!row || row.created_at < now() - 120 || (await sha(b.verifier)) !== row.challenge) return j({ error: "expired" }, 401);
  const tok = rnd(32);
  await env.DB.prepare("INSERT INTO bnet_sessions (id, user_id, expires_at) VALUES (?, ?, ?)").bind(await sha(tok), row.user_id, now() + SESSION_DAYS * 86400).run();
  return j({ token: tok }, 200);
}

async function userOf(request: Request, env: BnetEnv): Promise<{ sid: string; uid: string } | null> {
  const m = /^Bearer ([0-9a-f]{64})$/.exec(request.headers.get("Authorization") || "");
  if (!m) return null;
  const sid = await sha(m[1]);
  const row = await env.DB.prepare("SELECT user_id FROM bnet_sessions WHERE id = ? AND expires_at > ?").bind(sid, now()).first<{ user_id: string }>();
  return row ? { sid, uid: row.user_id } : null;
}

async function me(request: Request, env: BnetEnv, j: J, limited: (max: number) => Promise<boolean>): Promise<Response> {
  const u = await userOf(request, env);
  if (!u) return j({ error: "signed_out" }, 401);
  if (request.method === "DELETE") {
    await env.DB.batch(["bnet_sessions", "bnet_tickets"].map((t) => env.DB.prepare(`DELETE FROM ${t} WHERE user_id = ?`).bind(u.uid)).concat(env.DB.prepare("DELETE FROM bnet_users WHERE id = ?").bind(u.uid)));
    return j({ ok: true }, 200);
  }
  if (request.method === "PUT") {
    if (await limited(300)) return j({ error: "rate_limited" }, 429);
    if (Number(request.headers.get("Content-Length") || 0) > STATE_MAX * 4) return j({ error: "too_large" }, 400);   // refused before it is read (4 bytes per character at most)
    const text = await request.text();
    if (text.length > STATE_MAX) return j({ error: "too_large" }, 400);
    let b: any; try { b = JSON.parse(text); } catch { return j({ error: "bad_json" }, 400); }
    if (!b?.state || typeof b.state !== "object" || Array.isArray(b.state)) return j({ error: "bad_request" }, 400);
    await env.DB.prepare("UPDATE bnet_users SET state = ?, seen_at = ? WHERE id = ?").bind(JSON.stringify(b.state), now(), u.uid).run();
    return j({ ok: true }, 200);
  }
  const row = await env.DB.prepare("UPDATE bnet_users SET seen_at = ? WHERE id = ? RETURNING chars, state").bind(now(), u.uid).first<{ chars: string; state: string | null }>();
  return row ? j({ chars: JSON.parse(row.chars), state: row.state ? JSON.parse(row.state) : null }, 200) : j({ error: "signed_out" }, 401);
}

export async function handleBnet(request: Request, url: URL, env: BnetEnv, j: J, limited: (max: number) => Promise<boolean>): Promise<Response | null> {
  if (!env.BLIZZARD_CLIENT_ID || !env.BLIZZARD_CLIENT_SECRET) return j({ error: "not_configured" }, 503);
  const p = url.pathname, m = request.method;
  if (p === "/v1/bnet/char" && m === "GET") return getChar(request, url, env, j, limited);
  if (p === "/v1/bnet/login" && m === "GET") return (await limited(60)) ? j({ error: "rate_limited" }, 429) : login(url, env, j);
  if (p === "/v1/bnet/callback" && m === "GET") return callback(url, env);
  if (p === "/v1/bnet/session" && m === "POST") return (await limited(60)) ? j({ error: "rate_limited" }, 429) : session(request, env, j);
  if (p === "/v1/bnet/me" && ["GET", "PUT", "DELETE"].includes(m)) return me(request, env, j, limited);
  if (p === "/v1/bnet/logout" && m === "POST") {
    const u = await userOf(request, env);
    if (u) await env.DB.prepare("DELETE FROM bnet_sessions WHERE id = ?").bind(u.sid).run();
    return j({ ok: true }, 200);
  }
  return null;
}

export function purgeBnet(env: Env): D1PreparedStatement[] {
  return [
    env.DB.prepare("DELETE FROM bnet_logins WHERE created_at < ?").bind(now() - 3600),
    env.DB.prepare("DELETE FROM bnet_tickets WHERE created_at < ?").bind(now() - 3600),
    env.DB.prepare("DELETE FROM bnet_sessions WHERE expires_at < ?").bind(now()),
    env.DB.prepare("DELETE FROM bnet_users WHERE seen_at < ?").bind(now() - IDLE_DAYS * 86400),
  ];
}
