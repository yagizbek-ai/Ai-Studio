/**
 * STUDIO-01 Free Tier Proxy — Cloudflare Workers AI
 *
 * Endpoints:
 *   GET  /health    -> service & model status
 *   POST /generate  -> FLUX.1 Schnell text-to-image (shares DAILY_LIMIT=30)
 *   POST /edit      -> FLUX.2 Klein 4B image editing / multi-ref (shares DAILY_LIMIT=30)
 *   POST /enhance   -> Llama 3.3 70B prompt enhancer (separate 40/day quota)
 *
 * Quota is incremented ONLY after AI.run() succeeds, so safety-filter blocks
 * (e.g. error 3030) or transient errors never consume a user's daily quota.
 */

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

const MODEL_GENERATE = "@cf/black-forest-labs/flux-1-schnell";
const MODEL_EDIT = "@cf/black-forest-labs/flux-2-klein-4b";
const MODEL_ENHANCE = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";

function jsonResponse(body, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      ...CORS_HEADERS,
      ...extraHeaders,
    },
  });
}

function getClientIp(request) {
  return (
    request.headers.get("CF-Connecting-IP") ||
    request.headers.get("X-Forwarded-For")?.split(",")[0]?.trim() ||
    "unknown"
  );
}

function getUtcDay() {
  return new Date().toISOString().slice(0, 10);
}

async function readQuota(env, bucket, ip) {
  const day = getUtcDay();
  const key = `quota:${bucket}:${day}:${ip}`;
  if (env.RATE_LIMIT && typeof env.RATE_LIMIT.get === "function") {
    const raw = await env.RATE_LIMIT.get(key);
    return Number.parseInt(raw || "0", 10) || 0;
  }
  const cache = caches.default;
  const cacheReq = new Request(
    `https://quota.studio01.internal/${bucket}/${day}/${encodeURIComponent(ip)}`
  );
  const hit = await cache.match(cacheReq);
  if (!hit) return 0;
  return Number.parseInt(await hit.text(), 10) || 0;
}

async function incrementQuota(env, bucket, ip, currentUsed) {
  const day = getUtcDay();
  const next = currentUsed + 1;
  const key = `quota:${bucket}:${day}:${ip}`;
  if (env.RATE_LIMIT && typeof env.RATE_LIMIT.put === "function") {
    await env.RATE_LIMIT.put(key, String(next), { expirationTtl: 86400 });
    return next;
  }
  const cache = caches.default;
  const cacheReq = new Request(
    `https://quota.studio01.internal/${bucket}/${day}/${encodeURIComponent(ip)}`
  );
  await cache.put(
    cacheReq,
    new Response(String(next), {
      headers: { "Cache-Control": "public, max-age=86400" },
    })
  );
  return next;
}

function base64ToUint8Array(b64) {
  const clean = b64.includes(",") ? b64.split(",", 2)[1] : b64;
  const binary = atob(clean);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

function clampDim(value, fallback = 768) {
  const num = Number.parseInt(value ?? fallback, 10);
  if (!Number.isFinite(num)) return fallback;
  const clamped = Math.min(1024, Math.max(512, num));
  return Math.round(clamped / 16) * 16;
}

function isSafetyFlag(msg) {
  const lower = String(msg || "").toLowerCase();
  return lower.includes("3030") || lower.includes("flagged");
}

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    const url = new URL(request.url);
    const dailyLimit = Math.max(1, Number.parseInt(env.DAILY_LIMIT || "30", 10) || 30);
    const enhanceLimit = Math.max(10, Number.parseInt(env.ENHANCE_LIMIT || "40", 10) || 40);

    if (request.method === "GET" && (url.pathname === "/health" || url.pathname === "/")) {
      return jsonResponse({
        ok: true,
        service: "studio01-free-proxy",
        model: MODEL_GENERATE,
        models: {
          generate: MODEL_GENERATE,
          edit: MODEL_EDIT,
          enhance: MODEL_ENHANCE,
        },
        daily_limit: dailyLimit,
      });
    }

    if (request.method === "POST" && (url.pathname === "/generate" || url.pathname === "/")) {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error_code: "BAD_REQUEST", error: "Geçersiz JSON gövdesi." }, 400);
      }

      const prompt = String(body?.prompt || "").trim();
      if (!prompt || prompt.length > 1500) {
        return jsonResponse(
          { ok: false, error_code: "BAD_REQUEST", error: "Prompt 1 ile 1500 karakter arasında olmalıdır." },
          400
        );
      }

      const rawSteps = Number.parseInt(body?.steps ?? 4, 10);
      const steps = Number.isFinite(rawSteps) ? Math.min(8, Math.max(1, rawSteps)) : 4;

      const ip = getClientIp(request);
      const used = await readQuota(env, "img", ip);
      if (used >= dailyLimit) {
        return jsonResponse(
          {
            ok: false,
            error_code: "HTTP_429",
            error: `Günlük ücretsiz görsel limitine (${dailyLimit}) ulaşıldı. Yarın tekrar deneyebilir veya Ayarlar'dan kendi API anahtarınızı ekleyebilirsiniz.`,
            retry_after: 3600,
          },
          429,
          { "Retry-After": "3600", "X-RateLimit-Remaining": "0" }
        );
      }

      try {
        const result = await env.AI.run(MODEL_GENERATE, { prompt, steps });
        if (!result || !result.image) {
          return jsonResponse({ ok: false, error_code: "HTTP_502", error: "Model görsel üretemedi." }, 502);
        }
        const nextUsed = await incrementQuota(env, "img", ip, used);
        const remaining = Math.max(0, dailyLimit - nextUsed);
        return jsonResponse(
          {
            ok: true,
            image: result.image,
            mime_type: "image/jpeg",
            remaining,
          },
          200,
          { "X-RateLimit-Remaining": String(remaining) }
        );
      } catch (err) {
        const msg = err?.message || String(err);
        if (isSafetyFlag(msg)) {
          return jsonResponse({ ok: false, error_code: "CF_3030", error: msg }, 422);
        }
        return jsonResponse(
          { ok: false, error_code: "HTTP_500", error: `Workers AI hatası: ${msg}` },
          500
        );
      }
    }

    if (request.method === "POST" && url.pathname === "/edit") {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error_code: "BAD_REQUEST", error: "Geçersiz JSON gövdesi." }, 400);
      }

      const prompt = String(body?.prompt || "").trim();
      const imageB64 = String(body?.image_base64 || "").trim();
      const mimeType = String(body?.mime_type || "image/jpeg").trim();
      if (!prompt || prompt.length > 1500) {
        return jsonResponse(
          { ok: false, error_code: "BAD_REQUEST", error: "Düzenleme promptu 1 ile 1500 karakter arasında olmalıdır." },
          400
        );
      }
      if (!imageB64) {
        return jsonResponse({ ok: false, error_code: "BAD_REQUEST", error: "Referans görsel eksik." }, 400);
      }

      const width = clampDim(body?.width, 768);
      const height = clampDim(body?.height, 768);

      const ip = getClientIp(request);
      const used = await readQuota(env, "img", ip);
      if (used >= dailyLimit) {
        return jsonResponse(
          {
            ok: false,
            error_code: "HTTP_429",
            error: `Günlük ücretsiz görsel limitine (${dailyLimit}) ulaşıldı. Yarın tekrar deneyebilir veya Ayarlar'dan kendi API anahtarınızı ekleyebilirsiniz.`,
            retry_after: 3600,
          },
          429,
          { "Retry-After": "3600", "X-RateLimit-Remaining": "0" }
        );
      }

      try {
        const bytes = base64ToUint8Array(imageB64);
        const blob = new Blob([bytes], { type: mimeType || "image/jpeg" });
        const form = new FormData();
        form.append("prompt", prompt);
        form.append("width", String(width));
        form.append("height", String(height));
        form.append("input_image_0", blob, "input.jpg");

        const formResponse = new Response(form);
        const result = await env.AI.run(MODEL_EDIT, {
          multipart: {
            body: formResponse.body,
            contentType: formResponse.headers.get("content-type"),
          },
        });
        if (!result || !result.image) {
          return jsonResponse({ ok: false, error_code: "HTTP_502", error: "Düzenleme modeli görsel üretemedi." }, 502);
        }
        const nextUsed = await incrementQuota(env, "img", ip, used);
        const remaining = Math.max(0, dailyLimit - nextUsed);
        return jsonResponse(
          {
            ok: true,
            image: result.image,
            mime_type: "image/jpeg",
            remaining,
          },
          200,
          { "X-RateLimit-Remaining": String(remaining) }
        );
      } catch (err) {
        const msg = err?.message || String(err);
        if (isSafetyFlag(msg)) {
          return jsonResponse({ ok: false, error_code: "CF_3030", error: msg }, 422);
        }
        return jsonResponse(
          { ok: false, error_code: "HTTP_500", error: `FLUX.2 Klein düzenleme hatası: ${msg}` },
          500
        );
      }
    }

    if (request.method === "POST" && url.pathname === "/enhance") {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error_code: "BAD_REQUEST", error: "Geçersiz JSON gövdesi." }, 400);
      }

      const prompt = String(body?.prompt || "").trim();
      const style = String(body?.style || "").trim();
      if (!prompt || prompt.length > 800) {
        return jsonResponse(
          { ok: false, error_code: "BAD_REQUEST", error: "Prompt 1 ile 800 karakter arasında olmalıdır." },
          400
        );
      }

      const ip = getClientIp(request);
      const used = await readQuota(env, "enhance", ip);
      if (used >= enhanceLimit) {
        return jsonResponse(
          { ok: false, error_code: "HTTP_429", error: "Günlük prompt güçlendirme limitine ulaşıldı." },
          429,
          { "Retry-After": "3600" }
        );
      }

      const styleHint = style && style !== "none" ? ` Style direction: ${style}.` : "";
      try {
        const result = await env.AI.run(MODEL_ENHANCE, {
          messages: [
            {
              role: "system",
              content:
                "You are an expert image prompt engineer. Expand the user's brief prompt into a vivid, detailed, studio-grade image generation prompt (lighting, composition, lens, texture, mood). Keep the exact SAME language as the user's input (Turkish stays Turkish, English stays English). Keep it concise (1-2 sentences, max 55 words). Output ONLY the enhanced prompt text with no quotes, labels, or explanations.",
            },
            {
              role: "user",
              content: `${prompt}${styleHint}`,
            },
          ],
          max_tokens: 220,
          temperature: 0.7,
        });
        const text = String(
          result?.response ||
            result?.choices?.[0]?.message?.content ||
            ""
        )
          .trim()
          .replace(/^["']|["']$/g, "");
        if (!text) {
          return jsonResponse({ ok: false, error_code: "HTTP_502", error: "Prompt güçlendirilemedi." }, 502);
        }
        const nextUsed = await incrementQuota(env, "enhance", ip, used);
        return jsonResponse({ ok: true, enhanced: text, remaining: Math.max(0, enhanceLimit - nextUsed) });
      } catch (err) {
        return jsonResponse(
          { ok: false, error_code: "HTTP_500", error: `Prompt güçlendirme hatası: ${err?.message || String(err)}` },
          500
        );
      }
    }

    return jsonResponse({ ok: false, error_code: "HTTP_404", error: "Bulunamadı." }, 404);
  },
};
