# STUDIO-01 — Ücretsiz Cloudflare Workers AI Proxy

Bu klasör, **STUDIO-01** kullanıcılarının hiç API anahtarı girmeden **filigransız ve ücretsiz `FLUX.1 Schnell`** ile görsel üretebilmesi için hazır bir Cloudflare Worker içerir.

- Kredi kartı gerekmez; Cloudflare Workers Free planında günlük **10.000 Neurons** ücretsiz kota verir (00:00 UTC'de sıfırlanır, kota dolunca ücret kesmez).
- Varsayılan olarak `DAILY_LIMIT="0"` ile yapay görsel sınırı kapalıdır; uygulamadaki limit doğrudan Cloudflare'in günlük **10.000 Neurons** ücretsiz tavanıdır (~55–170 FLUX.1 Schnell görseli veya ~79 FLUX.2 Klein düzenlemesi/gün). Workers Paid plana geçilirse `DAILY_LIMIT` sayısal bir değere ayarlanabilir.
- **Uç noktalar:**
  - `GET /health` — servis, model listesi ve kota modu
  - `POST /generate` — `@cf/black-forest-labs/flux-1-schnell` metinden görsel
  - `POST /edit` — `@cf/black-forest-labs/flux-2-klein-4b` görsel düzenleme / outpaint
  - `POST /enhance` — `@cf/meta/llama-3.3-70b-instruct-fp8-fast` prompt güçlendirme
  - `POST /tts` — `@cf/deepgram/aura-1` metinden sese (MP3 base64)
  - `POST /transcribe` — `@cf/openai/whisper-large-v3-turbo` ses/video transkripsiyon ve WebVTT altyazı
- **Canlı Proxy URL:** `https://studio01-free-proxy.yagizbek-ai.workers.dev` (uygulamaya varsayılan olarak tanımlıdır).

## Kurulum (2 Yöntem)

### Yöntem A — Cloudflare Dashboard (Tarayıcıdan, 2 Dakika)
1. [dash.cloudflare.com](https://dash.cloudflare.com) adresinde ücretsiz hesap açın.
2. **Workers & Pages → Create → Create Worker** yolunu izleyin.
3. `worker.js` dosyasının içeriğini yapıştırıp **Deploy** edin.
4. Worker ayarlarında **Settings → Bindings → Add → Workers AI** seçin ve Variable name olarak `AI` yazın.
5. Oluşan adresi (`https://...workers.dev`) kopyalayın.

### Yöntem B — Wrangler CLI
```powershell
cd cloudflare-worker
npx wrangler login
npx wrangler deploy
```

## STUDIO-01'e Bağlama

- **Kendi kullanımınız / test:** STUDIO-01 → **Ayarlar → Cloudflare Workers AI** alanına `https://...workers.dev` adresini (veya doğrudan `ACCOUNT_ID:API_TOKEN` bilginizi) yapıştırıp **Kaydet → Test** yapın.
- **Son kullanıcılara dağıtım:** Uygulamayı başlatırken `STUDIO_CF_PROXY_URL=https://...workers.dev` ortam değişkenini ayarlayın veya `generators.py` içindeki `DEFAULT_CF_PROXY_URL` satırına kendi proxy adresinizi yazın.
