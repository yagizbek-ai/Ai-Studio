/**
 * STUDIO-01 Free Tier Proxy — Cloudflare Workers AI
 *
 * Endpoints:
 *   GET  /health    -> service & model status
 *   POST /generate  -> FLUX.1 Schnell text-to-image (shares DAILY_LIMIT=10)
 *   POST /edit      -> FLUX.2 Klein 4B image editing / multi-ref (shares DAILY_LIMIT=10)
 *   POST /enhance   -> Gemma 4 26B prompt enhancer (separate 40/day quota)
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

async function checkAndIncrementQuota(env, bucket, ip, dailyLimit) {
  const day = getUtcDay();
  const key = `quota:${bucket}:${day}:${ip}`;

  if (env.RATE_LIMIT && typeof env.RATE_LIMIT.get === "function") {
    const raw = await env.RATE_LIMIT.get(key);
    const used = Number.parseInt(raw || "0", 10) || 0;
    if (used >= dailyLimit) {
      return { allowed: false, remaining: 0 };
    }
    await env.RATE_LIMIT.put(key, String(used + 1), { expirationTtl: 86400 });
    return { allowed: true, remaining: Math.max(0, dailyLimit - (used + 1)) };
  }

  const cache = caches.default;
  const cacheReq = new Request(
    `https://quota.studio01.internal/${bucket}/${day}/${encodeURIComponent(ip)}`
  );
  const hit = await cache.match(cacheReq);
  let used = 0;
  if (hit) {
    used = Number.parseInt(await hit.text(), 10) || 0;
  }
  if (used >= dailyLimit) {
    return { allowed: false, remaining: 0 };
  }
  const next = used + 1;
  await cache.put(
    cacheReq,
    new Response(String(next), {
      headers: { "Cache-Control": "public, max-age=86400" },
    })
  );
  return { allowed: true, remaining: Math.max(0, dailyLimit - next) };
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

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    const url = new URL(request.url);
    const dailyLimit = Math.max(1, Number.parseInt(env.DAILY_LIMIT || "10", 10) || 10);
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
        return jsonResponse({ ok: false, error: "Geçersiz JSON gövdesi." }, 400);
      }

      const prompt = String(body?.prompt || "").trim();
      if (!prompt || prompt.length > 1500) {
        return jsonResponse(
          { ok: false, error: "Prompt 1 ile 1500 karakter arasında olmalıdır." },
          400
        );
      }

      const rawSteps = Number.parseInt(body?.steps ?? 4, 10);
      const steps = Number.isFinite(rawSteps) ? Math.min(8, Math.max(1, rawSteps)) : 4;

      const ip = getClientIp(request);
      const quota = await checkAndIncrementQuota(env, "img", ip, dailyLimit);
      if (!quota.allowed) {
        return jsonResponse(
          {
            ok: false,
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
          return jsonResponse({ ok: false, error: "Model görsel üretemedi." }, 502);
        }
        return jsonResponse(
          {
            ok: true,
            image: result.image,
            mime_type: "image/jpeg",
            remaining: quota.remaining,
          },
          200,
          { "X-RateLimit-Remaining": String(quota.remaining) }
        );
      } catch (err) {
        return jsonResponse(
          { ok: false, error: `Workers AI hatası: ${err?.message || String(err)}` },
          500
        );
      }
    }

    if (request.method === "POST" && url.pathname === "/edit") {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error: "Geçersiz JSON gövdesi." }, 400);
      }

      const prompt = String(body?.prompt || "").trim();
      const imageB64 = String(body?.image_base64 || "").trim();
      const mimeType = String(body?.mime_type || "image/jpeg").trim();
      if (!prompt || prompt.length > 1500) {
        return jsonResponse(
          { ok: false, error: "Düzenleme promptu 1 ile 1500 karakter arasında olmalıdır." },
          400
        );
      }
      if (!imageB64) {
        return jsonResponse({ ok: false, error: "Referans görsel eksik." }, 400);
      }

      const width = clampDim(body?.width, 768);
      const height = clampDim(body?.height, 768);

      const ip = getClientIp(request);
      const quota = await checkAndIncrementQuota(env, "img", ip, dailyLimit);
      if (!quota.allowed) {
        return jsonResponse(
          {
            ok: false,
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
          return jsonResponse({ ok: false, error: "Düzenleme modeli görsel üretemedi." }, 502);
        }
        return jsonResponse(
          {
            ok: true,
            image: result.image,
            mime_type: "image/jpeg",
            remaining: quota.remaining,
          },
          200,
          { "X-RateLimit-Remaining": String(quota.remaining) }
        );
      } catch (err) {
        return jsonResponse(
          { ok: false, error: `FLUX.2 Klein düzenleme hatası: ${err?.message || String(err)}` },
          500
        );
      }
    }

    if (request.method === "POST" && url.pathname === "/enhance") {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error: "Geçersiz JSON gövdesi." }, 400);
      }

      const prompt = String(body?.prompt || "").trim();
      const style = String(body?.style || "").trim();
      if (!prompt || prompt.length > 800) {
        return jsonResponse(
          { ok: false, error: "Prompt 1 ile 800 karakter arasında olmalıdır." },
          400
        );
      }

      const ip = getClientIp(request);
      const quota = await checkAndIncrementQuota(env, "enhance", ip, enhanceLimit);
      if (!quota.allowed) {
        return jsonResponse(
          { ok: false, error: "Günlük prompt güçlendirme limitine ulaşıldı." },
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
          return jsonResponse({ ok: false, error: "Prompt güçlendirilemedi." }, 502);
        }
        return jsonResponse({ ok: true, enhanced: text, remaining: quota.remaining });
      } catch (err) {
        return jsonResponse(
          { ok: false, error: `Prompt güçlendirme hatası: ${err?.message || String(err)}` },
          500
        );
      }
    }

    return jsonResponse({ ok: false, error: "Bulunamadı." }, 404);
  },
};
