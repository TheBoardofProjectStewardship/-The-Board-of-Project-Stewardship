/**
 * Address feasibility intake for boardofprojectstewardship.com.
 * Emails editorial@ only. Never contacts the visitor.
 */
const ALLOWED_ORIGINS = new Set([
  "https://boardofprojectstewardship.com",
  "https://www.boardofprojectstewardship.com",
]);
const PROJECT_TYPES = new Set([
  "second-story",
  "rear-addition",
  "adu-dadu",
  "kitchen",
  "bath",
  "custom-home",
]);
const MAX_PER_IP_HOUR = 5;
const MAX_PER_IP_DAY = 12;

function corsHeaders(origin) {
  const allow = ALLOWED_ORIGINS.has(origin) ? origin : "https://boardofprojectstewardship.com";
  return {
    "Access-Control-Allow-Origin": allow,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
}

function json(body, status, origin) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...corsHeaders(origin) },
  });
}

function clip(value, max) {
  return String(value || "").trim().slice(0, max);
}

function validEmail(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

function validPhone(value) {
  const digits = value.replace(/\D/g, "");
  return digits.length >= 10 && digits.length <= 15;
}

async function rateLimit(env, ip) {
  if (!env.LIMITS || !ip) return true;
  const hourKey = `h:${ip}:${new Date().toISOString().slice(0, 13)}`;
  const dayKey = `d:${ip}:${new Date().toISOString().slice(0, 10)}`;
  const hour = Number((await env.LIMITS.get(hourKey)) || "0") + 1;
  const day = Number((await env.LIMITS.get(dayKey)) || "0") + 1;
  if (hour > MAX_PER_IP_HOUR || day > MAX_PER_IP_DAY) return false;
  await env.LIMITS.put(hourKey, String(hour), { expirationTtl: 7200 });
  await env.LIMITS.put(dayKey, String(day), { expirationTtl: 172800 });
  return true;
}

async function verifyTurnstile(env, token, ip) {
  if (!env.TURNSTILE_SECRET) return false;
  const body = new URLSearchParams();
  body.set("secret", env.TURNSTILE_SECRET);
  body.set("response", token);
  if (ip) body.set("remoteip", ip);
  const res = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
    method: "POST",
    body,
  });
  const data = await res.json();
  if (!data.success) return false;
  const host = String(data.hostname || "");
  return host === "boardofprojectstewardship.com" || host === "www.boardofprojectstewardship.com";
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders(origin) });
    }
    if (request.method !== "POST") {
      return json({ ok: false, error: "method" }, 405, origin);
    }
    if (origin && !ALLOWED_ORIGINS.has(origin)) {
      return json({ ok: false, error: "origin" }, 403, origin);
    }

    let payload;
    try {
      payload = await request.json();
    } catch {
      return json({ ok: false, error: "json" }, 400, origin);
    }

    if (clip(payload.company, 80)) {
      return json({ ok: true }, 200, origin);
    }

    const address = clip(payload.address, 160);
    const projectType = clip(payload.projectType, 40);
    const name = clip(payload.name, 80);
    const email = clip(payload.email, 120);
    const phone = clip(payload.phone, 40);
    const consent = payload.consent === true || payload.consent === "true" || payload.consent === "on";
    const page = clip(payload.page, 200);
    const token = clip(payload.turnstile, 2048);

    if (!address || address.length < 3) return json({ ok: false, error: "address" }, 400, origin);
    if (!PROJECT_TYPES.has(projectType)) return json({ ok: false, error: "projectType" }, 400, origin);
    if (!name) return json({ ok: false, error: "name" }, 400, origin);
    if (!phone) return json({ ok: false, error: "phone" }, 400, origin);
    if (email && !validEmail(email)) return json({ ok: false, error: "email" }, 400, origin);
    if (!validPhone(phone)) return json({ ok: false, error: "phone" }, 400, origin);
    if (!consent) return json({ ok: false, error: "consent" }, 400, origin);
    if (!token) return json({ ok: false, error: "turnstile" }, 400, origin);

    const ip = request.headers.get("CF-Connecting-IP") || "";
    if (!(await rateLimit(env, ip))) {
      return json({ ok: false, error: "rate" }, 429, origin);
    }
    if (!(await verifyTurnstile(env, token, ip))) {
      return json({ ok: false, error: "turnstile" }, 403, origin);
    }

    const text = [
      "Board of Project Stewardship address feasibility request",
      "The site does not auto-contact the visitor.",
      "",
      `Address or ZIP: ${address}`,
      `Project type: ${projectType}`,
      `Name: ${name}`,
      `Email: ${email || "(none)"}`,
      `Phone: ${phone || "(none)"}`,
      `Consent: yes`,
      `Page: ${page || "(none)"}`,
      `IP: ${ip || "(none)"}`,
    ].join("\n");

    try {
      await env.EMAIL.send({
        from: env.EMAIL_FROM || "Board of Project Stewardship <feasibility@mail.boardofprojectstewardship.com>",
        to: env.LEAD_NOTIFY_EMAIL || "editorial@boardofprojectstewardship.com",
        subject: `Feasibility request: ${projectType} at ${address}`.slice(0, 120),
        text,
      });
    } catch (err) {
      return json({ ok: false, error: "email" }, 502, origin);
    }

    return json({ ok: true }, 200, origin);
  },
};
