/**
 * STUDIO-01 Free Tier Proxy — Cloudflare Workers AI
 *
 * Endpoints:
 *   GET  /health    -> service, model & quota mode status
 *   POST /generate  -> FLUX.1 Schnell text-to-image (DAILY_LIMIT=0 => Cloudflare 10,000 Neurons/day free max)
 *   POST /edit      -> FLUX.2 Klein 4B image editing / multi-ref (DAILY_LIMIT=0 => Cloudflare 10,000 Neurons/day free max)
 *   POST /enhance   -> Llama 3.3 70B prompt enhancer (ENHANCE_LIMIT=0 => shares 10,000 Neurons/day free max)
 *   POST /tts       -> Deepgram Aura-1 text-to-speech (MP3 base64)
 *   POST /transcribe -> OpenAI Whisper Large v3 Turbo speech-to-text & VTT subtitles
 *
 * When DAILY_LIMIT / ENHANCE_LIMIT are 0 (default), no artificial per-IP image cap is applied
 * so users get the full Cloudflare Workers Free 10,000 Neurons/day ceiling (resets 00:00 UTC).
 * If a positive integer cap is configured (e.g. on Workers Paid), quota is incremented ONLY
 * after AI.run() succeeds, so safety-filter blocks (error 3030) or transient errors never count.
 */

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

const MODEL_GENERATE = "@cf/black-forest-labs/flux-1-schnell";
const MODEL_EDIT = "@cf/black-forest-labs/flux-2-klein-4b";
const MODEL_ENHANCE = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
const MODEL_TTS = "@cf/deepgram/aura-1";
const MODEL_WHISPER = "@cf/openai/whisper-large-v3-turbo";

const AURA_SPEAKERS = new Set([
  "angus",
  "asteria",
  "arcas",
  "orion",
  "orpheus",
  "athena",
  "luna",
  "zeus",
  "perseus",
  "helios",
  "hera",
  "stella",
]);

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

function uint8ArrayToBase64(bytes) {
  const chunkSize = 8192;
  let binary = "";
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const slice = bytes.subarray(i, Math.min(i + chunkSize, bytes.length));
    let chunkStr = "";
    for (let j = 0; j < slice.length; j++) {
      chunkStr += String.fromCharCode(slice[j]);
    }
    binary += chunkStr;
  }
  return btoa(binary);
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

function parseOptionalLimit(raw, fallback = 0) {
  if (raw === undefined || raw === null || String(raw).trim() === "") return fallback;
  const num = Number.parseInt(String(raw), 10);
  return Number.isFinite(num) && num >= 0 ? num : fallback;
}

function isNeuronsQuotaError(msg) {
  const lower = String(msg || "").toLowerCase();
  return (
    lower.includes("3036") ||
    lower.includes("10,000 neurons") ||
    lower.includes("10000 neurons") ||
    lower.includes("free allocation") ||
    lower.includes("workers_ai_free_allocation_exceeded") ||
    lower.includes("account limited")
  );
}

function isCapacityError(msg) {
  const lower = String(msg || "").toLowerCase();
  return (
    lower.includes("3040") ||
    lower.includes("out of capacity") ||
    lower.includes("temporarily exceeded")
  );
}

function isTimeoutError(msg) {
  const lower = String(msg || "").toLowerCase();
  return lower.includes("3007") || lower.includes("3008") || lower.includes("timeout") || lower.includes("aborted");
}

function mapUpstreamAiError(endpoint, err, fallbackPrefix) {
  const msg = err?.message || String(err);
  console.error(JSON.stringify({ event: "workers_ai_error", endpoint, message: msg }));
  if (isSafetyFlag(msg)) {
    return jsonResponse({ ok: false, error_code: "CF_3030", error: msg }, 422);
  }
  if (isNeuronsQuotaError(msg)) {
    return jsonResponse(
      {
        ok: false,
        error_code: "CF_NEURONS_LIMIT",
        error:
          "Cloudflare Workers AI günlük ücretsiz 10.000 Neurons üst sınırına ulaşıldı. Kota her gece 00:00 UTC'de sıfırlanır; isterseniz Ayarlar'dan kendi API anahtarınızı ekleyebilirsiniz.",
        retry_after: 3600,
      },
      429,
      { "Retry-After": "3600", "X-RateLimit-Remaining": "0" }
    );
  }
  if (isCapacityError(msg)) {
    return jsonResponse(
      {
        ok: false,
        error_code: "HTTP_503",
        error: "Cloudflare Workers AI sunucuları geçici olarak yoğun (3040). Birkaç saniye sonra tekrar deneyin.",
        retry_after: 15,
      },
      503,
      { "Retry-After": "15" }
    );
  }
  if (isTimeoutError(msg)) {
    return jsonResponse(
      {
        ok: false,
        error_code: "TIMEOUT",
        error: "Cloudflare Workers AI yanıt süresi aşıldı. Lütfen tekrar deneyin.",
      },
      504
    );
  }
  return jsonResponse(
    { ok: false, error_code: "HTTP_500", error: `${fallbackPrefix}: ${msg}` },
    500
  );
}

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    const url = new URL(request.url);
    const dailyLimit = parseOptionalLimit(env.DAILY_LIMIT, 10);
    const enhanceLimit = parseOptionalLimit(env.ENHANCE_LIMIT, 0);
    const dailyNeuronsLimit = parseOptionalLimit(env.DAILY_NEURONS_LIMIT, 10000) || 10000;

    if (request.method === "GET" && (url.pathname === "/health" || url.pathname === "/")) {
      return jsonResponse({
        ok: true,
        service: "studio01-free-proxy",
        model: MODEL_GENERATE,
        models: {
          generate: MODEL_GENERATE,
          edit: MODEL_EDIT,
          enhance: MODEL_ENHANCE,
          tts: MODEL_TTS,
          transcribe: MODEL_WHISPER,
        },
        daily_limit: dailyLimit > 0 ? dailyLimit : null,
        enhance_limit: enhanceLimit > 0 ? enhanceLimit : null,
        daily_neurons_limit: dailyNeuronsLimit,
        limit_mode: dailyLimit > 0 ? "per_ip_images" : "cloudflare_free_max",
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
      let used = 0;
      if (dailyLimit > 0) {
        used = await readQuota(env, "img", ip);
        if (used >= dailyLimit) {
          return jsonResponse(
            {
              ok: false,
              error_code: "CF_DAILY_LIMIT",
              error: `Günlük ücretsiz fotoğraf limitine (${dailyLimit}/${dailyLimit}) ulaşıldı. Kota her gece 00:00 UTC'de sıfırlanır; daha fazla üretim için Ayarlar'dan kendi API anahtarınızı ekleyebilirsiniz.`,
              daily_limit: dailyLimit,
              used,
              remaining: 0,
              retry_after: 3600,
            },
            429,
            {
              "Retry-After": "3600",
              "X-RateLimit-Limit": String(dailyLimit),
              "X-RateLimit-Remaining": "0",
            }
          );
        }
      }

      try {
        const result = await env.AI.run(MODEL_GENERATE, { prompt, steps });
        if (!result || !result.image) {
          return jsonResponse({ ok: false, error_code: "HTTP_502", error: "Model görsel üretemedi." }, 502);
        }
        let remaining = null;
        const headers = {};
        if (dailyLimit > 0) {
          const nextUsed = await incrementQuota(env, "img", ip, used);
          remaining = Math.max(0, dailyLimit - nextUsed);
          headers["X-RateLimit-Limit"] = String(dailyLimit);
          headers["X-RateLimit-Remaining"] = String(remaining);
        }
        return jsonResponse(
          {
            ok: true,
            image: result.image,
            mime_type: "image/jpeg",
            daily_limit: dailyLimit > 0 ? dailyLimit : null,
            remaining,
          },
          200,
          headers
        );
      } catch (err) {
        return mapUpstreamAiError("/generate", err, "Workers AI hatası");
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
      let used = 0;
      if (dailyLimit > 0) {
        used = await readQuota(env, "img", ip);
        if (used >= dailyLimit) {
          return jsonResponse(
            {
              ok: false,
              error_code: "CF_DAILY_LIMIT",
              error: `Günlük ücretsiz fotoğraf limitine (${dailyLimit}/${dailyLimit}) ulaşıldı. Kota her gece 00:00 UTC'de sıfırlanır; daha fazla üretim için Ayarlar'dan kendi API anahtarınızı ekleyebilirsiniz.`,
              daily_limit: dailyLimit,
              used,
              remaining: 0,
              retry_after: 3600,
            },
            429,
            {
              "Retry-After": "3600",
              "X-RateLimit-Limit": String(dailyLimit),
              "X-RateLimit-Remaining": "0",
            }
          );
        }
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
        let remaining = null;
        const headers = {};
        if (dailyLimit > 0) {
          const nextUsed = await incrementQuota(env, "img", ip, used);
          remaining = Math.max(0, dailyLimit - nextUsed);
          headers["X-RateLimit-Limit"] = String(dailyLimit);
          headers["X-RateLimit-Remaining"] = String(remaining);
        }
        return jsonResponse(
          {
            ok: true,
            image: result.image,
            mime_type: "image/jpeg",
            daily_limit: dailyLimit > 0 ? dailyLimit : null,
            remaining,
          },
          200,
          headers
        );
      } catch (err) {
        return mapUpstreamAiError("/edit", err, "FLUX.2 Klein düzenleme hatası");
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
      let used = 0;
      if (enhanceLimit > 0) {
        used = await readQuota(env, "enhance", ip);
        if (used >= enhanceLimit) {
          return jsonResponse(
            { ok: false, error_code: "HTTP_429", error: "Günlük prompt güçlendirme limitine ulaşıldı." },
            429,
            { "Retry-After": "3600" }
          );
        }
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
        let remaining = null;
        if (enhanceLimit > 0) {
          const nextUsed = await incrementQuota(env, "enhance", ip, used);
          remaining = Math.max(0, enhanceLimit - nextUsed);
        }
        return jsonResponse({ ok: true, enhanced: text, remaining });
      } catch (err) {
        return mapUpstreamAiError("/enhance", err, "Prompt güçlendirme hatası");
      }
    }

    if (request.method === "POST" && url.pathname === "/tts") {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error_code: "BAD_REQUEST", error: "Geçersiz JSON gövdesi." }, 400);
      }

      const text = String(body?.text || "").trim();
      if (!text || text.length > 1500) {
        return jsonResponse(
          { ok: false, error_code: "BAD_REQUEST", error: "Metin 1 ile 1500 karakter arasında olmalıdır." },
          400
        );
      }
      const rawSpeaker = String(body?.speaker || "orion").trim().toLowerCase();
      const speaker = AURA_SPEAKERS.has(rawSpeaker) ? rawSpeaker : "orion";

      try {
        const rawResp = await env.AI.run(
          MODEL_TTS,
          { text, speaker, encoding: "mp3" },
          { returnRawResponse: true }
        );
        if (!rawResp || !rawResp.ok) {
          let detail = `HTTP ${rawResp ? rawResp.status : "502"}`;
          try {
            const errTxt = await rawResp.text();
            if (errTxt) detail = `${detail}: ${errTxt.slice(0, 300)}`;
          } catch {}
          throw new Error(detail);
        }
        const bytes = new Uint8Array(await rawResp.arrayBuffer());
        if (!bytes.byteLength) {
          return jsonResponse({ ok: false, error_code: "HTTP_502", error: "TTS modeli boş ses döndürdü." }, 502);
        }
        return jsonResponse({
          ok: true,
          audio_base64: uint8ArrayToBase64(bytes),
          mime_type: "audio/mpeg",
          speaker,
          bytes: bytes.byteLength,
        });
      } catch (err) {
        return mapUpstreamAiError("/tts", err, "Deepgram Aura-1 TTS hatası");
      }
    }

    if (request.method === "POST" && url.pathname === "/transcribe") {
      let body;
      try {
        body = await request.json();
      } catch {
        return jsonResponse({ ok: false, error_code: "BAD_REQUEST", error: "Geçersiz JSON gövdesi." }, 400);
      }

      const rawAudio = String(body?.audio_base64 || "").trim();
      const cleanB64 = rawAudio.includes(",") ? rawAudio.split(",", 2)[1].trim() : rawAudio;
      if (!cleanB64) {
        return jsonResponse({ ok: false, error_code: "BAD_REQUEST", error: "Ses verisi (audio_base64) eksik." }, 400);
      }
      if (cleanB64.length > 13500000) {
        return jsonResponse(
          { ok: false, error_code: "BAD_REQUEST", error: "Ses dosyası çok büyük (maks ~10 MB sıkıştırılmış)." },
          413
        );
      }

      const rawTask = String(body?.task || "transcribe").trim().toLowerCase();
      const task = rawTask === "translate" ? "translate" : "transcribe";
      const rawLang = String(body?.language || "").trim().toLowerCase();
      const aiInput = { audio: cleanB64, task };
      if (/^[a-z]{2,3}(?:-[a-z]{2})?$/.test(rawLang)) {
        aiInput.language = rawLang;
      }

      try {
        const result = await env.AI.run(MODEL_WHISPER, aiInput);
        const text = String(result?.text || "").trim();
        const vtt = String(result?.vtt || "").trim();
        const segments = Array.isArray(result?.segments) ? result.segments : [];
        const wordCount = Number.isFinite(Number(result?.word_count))
          ? Number(result.word_count)
          : (text ? text.split(/\s+/).length : 0);
        return jsonResponse({
          ok: true,
          text,
          vtt,
          segments,
          word_count: wordCount,
        });
      } catch (err) {
        return mapUpstreamAiError("/transcribe", err, "Whisper transkripsiyon hatası");
      }
    }

    return jsonResponse({ ok: false, error_code: "HTTP_404", error: "Bulunamadı." }, 404);
  },
};
