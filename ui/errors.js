/* Prometheus (STUDIO-01) Error Explainer & Actionable Error Card Renderer */
(function () {
  'use strict';

  function explainError(rawMsg, errorCode = '', context = 'photo', opts = {}) {
    const raw = String(rawMsg || '').trim();
    const lower = raw.toLowerCase();
    const codeUpper = String(errorCode || '').toUpperCase();
    const isEn = (opts && opts.lang) === 'en';
    const cfPersonal = Boolean(opts && opts.cfPersonal);

    if (codeUpper === 'CF_3030' || lower.includes('3030') || lower.includes('flagged')) {
      return {
        badge: 'KOD 3030',
        badgeEn: 'CODE 3030',
        title: isEn ? 'Blocked by Safety Filter' : 'Güvenlik Filtresi Engelledi',
        why: isEn
          ? 'Cloudflare FLUX.2 Klein flagged this photo and prompt combination (often a false positive on portraits or vague prompts). No daily credit was used. Try a clearer, simpler prompt, select a smaller area outside the face, or switch to Gemini (Nano Banana 3) / OpenAI (GPT-Image-2.6).'
          : 'Cloudflare FLUX.2 Klein modelinin güvenlik filtresi bu fotoğraf ve prompt kombinasyonunu engelledi (özellikle portrelerde veya kısa komutlarda yanlış pozitif olabiliyor). Günlük hakkınızdan düşmedi. Promptu daha net yazmayı, yüz dışındaki bir alanı seçmeyi veya Gemini (Nano Banana 3) / OpenAI (GPT-Image-2.6) denemeyi deneyin.',
        raw,
      };
    }

    if (codeUpper === 'HTTP_402' || lower.includes('402') || lower.includes('free_limit') || lower.includes('45 saniye')) {
      return {
        badge: 'HTTP 402',
        badgeEn: 'HTTP 402',
        title: isEn ? 'Free Cooldown Limit Reached' : 'Ücretsiz Hız Limiti Doldu',
        why: isEn
          ? 'Pollinations.ai allows 1 free image every 45 seconds per network. Wait for the countdown timer to finish, or switch to Cloudflare Workers AI (no watermark, 10 free photos/day on shared tier; 10,000 Neurons/day with your personal Cloudflare account).'
          : 'Pollinations.ai ücretsiz katmanda ağ başına 45 saniyede 1 görsel izni verir. Sayacın bitmesini bekleyebilir veya doğrudan Cloudflare Workers AI (filigransız, ortak katmanda günlük 10 ücretsiz fotoğraf; kişisel Cloudflare hesabıyla 10.000 Neurons) seçebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'CF_DAILY_LIMIT') {
      return {
        badge: '10/10 LİMİT',
        badgeEn: '10/10 LIMIT',
        title: isEn ? 'Daily Free Photo Limit Reached (10/10)' : 'Günlük Ücretsiz Fotoğraf Limiti Doldu (10/10)',
        why: isEn
          ? 'You have used all 10 free daily photos on the shared tier. Quota resets at 00:00 UTC. Link your own free Cloudflare account (~57/day) or add a Gemini / OpenAI API key in Settings.'
          : 'Ortak ücretsiz katmandaki günlük 10 fotoğraf hakkınızı tamamladınız. Kota her gece 00:00 UTC\'de sıfırlanır. Kendi ücretsiz Cloudflare hesabınızı bağlayabilir (~57/gün) veya Ayarlar\'dan Gemini / OpenAI anahtarı ekleyebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'CF_NEURONS_LIMIT' || codeUpper === 'HTTP_429' || lower.includes('429') || lower.includes('quota') || lower.includes('limitine')) {
      const isGemini = lower.includes('gemini') || lower.includes('faturalandırma') || lower.includes('billing');
      const isVideoCtx = context === 'video' || lower.includes('video') || lower.includes('omni');
      const isCfExplicit = codeUpper === 'CF_NEURONS_LIMIT' || lower.includes('cloudflare') || lower.includes('neuron');
      if (isGemini) {
        return {
          badge: codeUpper === 'CF_NEURONS_LIMIT' ? 'KOTA' : 'HTTP 429',
          badgeEn: codeUpper === 'CF_NEURONS_LIMIT' ? 'QUOTA' : 'HTTP 429',
          title: isEn ? 'Gemini Billing / Quota Required' : 'Gemini Kota / Faturalandırma Gerekli',
          why: isVideoCtx
            ? (isEn
                ? 'Google AI Studio free tier does not include video generation quota (Gemini Omni 1.2 Flash). Enable pay-as-you-go billing on your Google AI Studio account, or switch to free LTX-2.5 Audio / HunyuanVideo 1.5 / Wan 2.2 / Pollinations.ai or Offline Motion.'
                : 'Google AI Studio ücretsiz katmanında video üretim kotası kapalıdır (Gemini Omni 1.2 Flash). Google AI Studio hesabınızda faturalandırmayı açabilir veya ücretsiz LTX-2.5 Audio / HunyuanVideo 1.5 / Wan 2.2 / Pollinations.ai ya da Çevrimdışı Hareket Motorunu kullanabilirsiniz.')
            : (isEn
                ? 'Google AI Studio free tier does not include image generation quota. Enable pay-as-you-go billing on your Google AI Studio account or use Cloudflare Workers AI for free.'
                : 'Google AI Studio ücretsiz katmanında görsel üretim kotası kapalıdır. Google AI Studio hesabınızda faturalandırmayı açabilir veya ücretsiz Cloudflare Workers AI seçeneğini kullanabilirsiniz.'),
          raw,
        };
      }
      if (isVideoCtx && !isCfExplicit) {
        return {
          badge: 'VIDEO KOTA',
          badgeEn: 'VIDEO QUOTA',
          title: isEn ? 'Video Engine Quota / Rate Limit Reached' : 'Video Motoru Kota / Hız Limiti Doldu',
          why: isEn
            ? 'The free video servers (HuggingFace ZeroGPU / Pollinations) hit a temporary quota or rate limit. Switch to the unlimited Offline Motion Engine, add a free HuggingFace / Pollinations key in Settings, or use official Gemini / OpenAI / Kling API keys.'
            : 'Ücretsiz video sunucuları (HuggingFace ZeroGPU / Pollinations) geçici kota veya hız sınırına ulaştı. Sınırsız Çevrimdışı Hareket Motoruna geçebilir, Ayarlar’dan ücretsiz HuggingFace / Pollinations anahtarı ekleyebilir veya resmi Gemini / OpenAI / Kling anahtarınızı kullanabilirsiniz.',
          raw,
        };
      }
      if (!cfPersonal) {
        return {
          badge: 'ORTAK KOTA',
          badgeEn: 'SHARED QUOTA',
          title: isEn ? 'Shared Free Pool Limit Reached' : 'Ortak Ücretsiz Havuz Limiti Doldu',
          why: isEn
            ? 'The shared free Cloudflare pool (10 photos/day per user, shared upstream capacity) has reached its daily limit. It resets at 00:00 UTC. Click "Link Your Own Free Cloudflare Account" for an isolated 10,000 Neurons/day (~57 images/day) quota, or add a Gemini / OpenAI key in Settings.'
            : 'Ortak ücretsiz Cloudflare havuzu (kişi başı günlük 10 fotoğraf, paylaşılan üst kapasite) günlük limitine ulaştı. Kota her gece 00:00 UTC\'de sıfırlanır. "✦ Kendi Ücretsiz Cloudflare Hesabını Bağla" ile size özel 10.000 Neurons/gün (~57 görsel/gün) kotaya geçebilir veya Ayarlar\'dan Gemini / OpenAI anahtarı ekleyebilirsiniz.',
          raw,
        };
      }
      return {
        badge: 'KİŞİSEL KOTA',
        badgeEn: 'PERSONAL QUOTA',
        title: isEn ? 'Personal Cloudflare Quota Reached (10,000 Neurons/day)' : 'Kişisel Cloudflare Kotası Doldu (10.000 Neurons/gün)',
        why: isEn
          ? 'Your personal Cloudflare Workers AI daily allowance (10,000 Neurons/day) has been reached. Quota resets daily at 00:00 UTC, or add a Gemini / OpenAI API key in Settings for unlimited use.'
          : 'Kişisel Cloudflare Workers AI günlük kotanıza (10.000 Neurons/gün) ulaşıldı. Kota her gece 00:00 UTC\'de sıfırlanır; isterseniz Ayarlar sekmesinden Gemini / OpenAI anahtarınızı ekleyerek devam edebilirsiniz.',
        raw,
      };
    }

    if (
      codeUpper === 'BALANCE_EXHAUSTED' ||
      lower.includes('exhausted balance') ||
      lower.includes('insufficient_quota') ||
      lower.includes('insufficient balance') ||
      lower.includes('top up your balance')
    ) {
      return {
        badge: 'BAKİYE',
        badgeEn: 'BALANCE',
        title: isEn ? 'Insufficient API Balance' : 'API Bakiyesi Yetersiz',
        why: isEn
          ? 'Your API key is recognized, but the account has no remaining credits or billing is exhausted. Top up your provider balance or switch to one of the free engines.'
          : 'API anahtarınız geçerli görünüyor ancak hesabınızda kullanılabilir bakiye / kredi kalmamış. Sağlayıcı panelinden bakiye yükleyebilir veya ücretsiz motorlara geçebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'HTTP_401' || codeUpper === 'HTTP_403' || lower.includes('401') || lower.includes('403')) {
      return {
        badge: codeUpper.startsWith('HTTP_') ? codeUpper.replace('_', ' ') : 'HTTP 401/403',
        badgeEn: codeUpper.startsWith('HTTP_') ? codeUpper.replace('_', ' ') : 'HTTP 401/403',
        title: isEn ? 'API Key Rejected or Unauthorized' : 'API Anahtarı Geçersiz / Yetkisiz',
        why: isEn
          ? 'The selected service rejected your API key or lacks permission for this model. Open Settings, verify your key, and click Test.'
          : 'Seçili servis API anahtarınızı kabul etmedi veya bu model için yetkisi yok. Ayarlar sekmesinden anahtarınızı kontrol edip Test butonuna basın.',
        raw,
      };
    }

    if (codeUpper === 'HTTP_404' || lower.includes('404')) {
      return {
        badge: 'HTTP 404',
        badgeEn: 'HTTP 404',
        title: isEn ? 'Model or Endpoint Not Found' : 'Model / Adres Bulunamadı',
        why: isEn
          ? 'The requested model endpoint is unavailable or was renamed by the provider. Try switching to another model.'
          : 'İstenen model adresi sağlayıcı tarafında kaldırılmış veya değişmiş olabilir. Farklı bir model seçerek tekrar deneyin.',
        raw,
      };
    }

    if (codeUpper === 'FFMPEG_MISSING') {
      return {
        badge: 'FFMPEG',
        badgeEn: 'FFMPEG',
        title: isEn ? 'FFmpeg Component Missing' : 'FFmpeg Bileşeni Eksik',
        why: isEn
          ? 'Local video encoding requires imageio-ffmpeg. Run pip install imageio-ffmpeg in the project virtual environment.'
          : 'Yerel video kodlama için imageio-ffmpeg gereklidir. Proje sanal ortamında pip install imageio-ffmpeg komutunu çalıştırın.',
        raw,
      };
    }

    if (codeUpper === 'KEYFRAME_LIMIT') {
      return {
        badge: 'KEYFRAME',
        badgeEn: 'KEYFRAME',
        title: isEn ? 'Starter Frame Free Limit Hit' : 'Başlangıç Karesi Ücretsiz Limiti Doldu',
        why: isEn
          ? 'This video engine first tried to generate a starter image via free Cloudflare FLUX / Pollinations, and both hit temporary limits. Switch to LTX-2.5 Audio / HunyuanVideo 1.5 (direct text-to-video), upload your own image in Image-to-Video mode, or wait a moment and retry.'
          : 'Bu video motoru metinden başlangıç karesi üretirken ücretsiz Cloudflare FLUX ve yedek Pollinations limitine takıldı. Doğrudan metinden üreten LTX-2.5 Audio / HunyuanVideo 1.5 seçebilir, Fotoğraftan Video modunda kendi görselinizi yükleyebilir veya birkaç saniye bekleyip tekrar deneyebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'HF_TOKEN_REQUIRED') {
      return {
        badge: 'ÜCRETSİZ TOKEN',
        badgeEn: 'FREE TOKEN',
        title: isEn ? 'Free Personal HuggingFace Token Required' : 'Ücretsiz Kişisel HuggingFace Token Gerekli',
        why: isEn
          ? 'Even with 0 videos generated, Hugging Face ZeroGPU blocks anonymous or shared-ISP (CGNAT) IP requests. Create a free Read token (hf_...) at huggingface.co/settings/tokens (no credit card required) and paste it in Settings → HuggingFace to unlock your personal daily GPU quota across all 4 free AI video engines, or switch to the unlimited Offline Motion Engine right away.'
          : 'Hiç video üretmemiş olsanız bile Hugging Face ZeroGPU, anonim / paylaşılan internet (CGNAT) IP’lerinden gelen istekleri anında sınırlar. Ücretsiz bir Hugging Face hesabı açıp Read (hf_...) token oluşturarak Ayarlar → HuggingFace alanına yapıştırdığınızda (kredi kartı gerekmez) 4 ücretsiz AI video motorunda kişisel günlük GPU kotanız açılır. Token eklemeden hemen şimdi sınırsız Çevrimdışı Hareket Motorunu da kullanabilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'HF_ZEROGPU_LIMIT' || lower.includes('zerogpu')) {
      return {
        badge: 'ZEROGPU',
        badgeEn: 'ZEROGPU',
        title: isEn ? 'Free AI Video Quota Reached' : 'Ücretsiz AI Video Kotası Doldu',
        why: isEn
          ? 'The shared free HuggingFace ZeroGPU quota is temporarily exhausted. Switch to the other free AI video engine, pick the unlimited Offline Motion Engine, or add a free HuggingFace token or direct Gemini / OpenAI / Kling key in Settings.'
          : 'Ortak ücretsiz HuggingFace ZeroGPU kullanım kotası geçici olarak doldu. Diğer ücretsiz AI motorunu deneyebilir, sınırsız Çevrimdışı Hareket Motorunu seçebilir veya Ayarlar’dan ücretsiz HuggingFace token ya da doğrudan Gemini / OpenAI / Kling anahtarınızı ekleyebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'GEMINI_VIDEO_BILLING') {
      return {
        badge: 'HTTP 429',
        badgeEn: 'HTTP 429',
        title: isEn ? 'Gemini Video Billing Required' : 'Gemini Video İçin Faturalandırma Gerekli',
        why: isEn
          ? 'Gemini Omni 1.2 Flash video generation requires billing enabled in Google AI Studio. Switch to LTX-2.5 Audio, HunyuanVideo 1.5, Wan 2.2, Pollinations.ai, or Offline Motion Engine to generate for free.'
          : 'Gemini Omni 1.2 Flash video üretimi Google AI Studio’da faturalandırma gerektirir. Ücretsiz devam etmek için LTX-2.5 Audio, HunyuanVideo 1.5, Wan 2.2, Pollinations.ai veya Çevrimdışı Hareket Motorunu seçebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'KLING_BALANCE') {
      return {
        badge: 'KLING KREDİ',
        badgeEn: 'KLING CREDIT',
        title: isEn ? 'Kling API Balance Insufficient' : 'Kling API Bakiyesi Yetersiz',
        why: isEn
          ? 'Free credits on the Kling AI website are separate from Kling Developer API credits (Resource Pack). Check your Developer Console balance or switch to LTX-2.5 Audio, HunyuanVideo 1.5, Wan 2.2, Pollinations.ai, or Offline Motion.'
          : 'Kling AI web sitesindeki ücretsiz krediler ile Developer API kredileri (Resource Pack) birbirinden ayrıdır. Developer Console bakiyesini kontrol edebilir veya ücretsiz LTX-2.5 Audio / HunyuanVideo 1.5 / Wan 2.2 / Pollinations.ai / Hareket Motoruna geçebilirsiniz.',
        raw,
      };
    }


    if (codeUpper === 'HF_SCHEMA_CHANGED') {
      return {
        badge: 'ŞEMA',
        badgeEn: 'SCHEMA',
        title: isEn ? 'Free Space Interface Updated' : 'Ücretsiz Space Arayüzü Güncellendi',
        why: isEn
          ? 'This Hugging Face Space changed its API parameters or endpoint temporarily. Switch to another free AI video engine (LTX-2.5 Audio / HunyuanVideo 1.5 / MiniMax H3) or use the unlimited Offline Motion Engine.'
          : 'Bu Hugging Face Space’in API parametreleri veya uç noktası geçici olarak değişti. Diğer ücretsiz AI video motorlarına (LTX-2.5 Audio / HunyuanVideo 1.5 / MiniMax H3) veya sınırsız Çevrimdışı Hareket Motoruna geçebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'HF_SPACE_ERROR' || codeUpper === 'KLING_FAILED' || codeUpper === 'OPENAI_VIDEO_FAILED') {
      return {
        badge: codeUpper.replace(/_/g, ' '),
        badgeEn: codeUpper.replace(/_/g, ' '),
        title: isEn ? 'Video Engine Rejected Job' : 'Video Motoru İsteği Tamamlayamadı',
        why: isEn
          ? 'The remote video service encountered an error or busy queue. Verify your API key / quota or try a shorter duration (3–5s).'
          : 'Uzak video servisi geçici bir hata verdi veya kota/sıra yoğun. Anahtarınızı/kotanızı kontrol edip daha kısa süre (3–5s) veya başka bir motor deneyin.',
        raw,
      };
    }

    if (codeUpper === 'AUDIO_FAILED') {
      return {
        badge: 'AUDIO',
        badgeEn: 'AUDIO',
        title: isEn ? 'Audio Generation Failed' : 'Ses Üretimi Başarısız',
        why: isEn
          ? 'Could not synthesize or mix voiceover/music. Check your internet connection for free neural TTS or switch voiceover to None.'
          : 'Seslendirme veya müzik mikslenemedi. Ücretsiz seslendirme için internet bağlantınızı kontrol edebilir veya seslendirmeyi kapatarak tekrar deneyebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'HTTP_502' || codeUpper === 'HTTP_503' || lower.includes('502') || lower.includes('503')) {
      return {
        badge: codeUpper.startsWith('HTTP_') ? codeUpper.replace('_', ' ') : 'HTTP 503',
        badgeEn: codeUpper.startsWith('HTTP_') ? codeUpper.replace('_', ' ') : 'HTTP 503',
        title: isEn ? 'Server Temporarily Busy' : 'Sunucu Geçici Olarak Yoğun',
        why: isEn
          ? 'The upstream AI server is currently overloaded. Wait a few seconds and retry, or switch between Cloudflare and Pollinations.'
          : 'Uzak yapay zeka sunucusu şu an aşırı yoğun. Birkaç saniye bekleyip tekrar deneyin ya da Cloudflare ve Pollinations arasında geçiş yapın.',
        raw,
      };
    }

    if (codeUpper === 'TIMEOUT' || lower.includes('zaman aşım')) {
      return {
        badge: 'TIMEOUT',
        badgeEn: 'TIMEOUT',
        title: isEn ? 'Request Timed Out' : 'İstek Zaman Aşımına Uğradı',
        why: isEn
          ? 'The server took longer than 60 seconds to respond. Try a lower resolution (512 / 768) or retry in a moment.'
          : 'Sunucu 60 saniye içinde yanıt vermedi. Daha düşük bir çözünürlük (512 / 768) seçip tekrar deneyebilirsiniz.',
        raw,
      };
    }

    if (codeUpper === 'NETWORK' || lower.includes('bağlantısı')) {
      return {
        badge: 'NETWORK',
        badgeEn: 'NETWORK',
        title: isEn ? 'No Connection to Service' : 'Servise Bağlanılamadı',
        why: isEn
          ? 'Could not reach the AI server. Check your internet connection, VPN, or firewall settings and retry.'
          : 'Yapay zeka sunucusuna ulaşılamadı. İnternet bağlantınızı, VPN veya güvenlik duvarınızı kontrol edip tekrar deneyin.',
        raw,
      };
    }

    const httpMatch = raw.match(/HTTP\s*(\d{3})/i);
    const autoBadge = httpMatch
      ? `HTTP ${httpMatch[1]}`
      : (codeUpper && codeUpper !== 'API_ERROR' ? codeUpper.replace('_', ' ') : (isEn ? 'ERROR' : 'HATA'));

    return {
      badge: autoBadge,
      badgeEn: autoBadge,
      title: isEn ? 'Operation Failed' : 'İşlem Tamamlanamadı',
      why: isEn
        ? 'The request could not be completed. Review the technical detail below and try again or pick another model.'
        : 'İstek tamamlanamadı. Aşağıdaki teknik detayı inceleyip tekrar deneyebilir veya farklı bir model seçebilirsiniz.',
      raw,
    };
  }

  function renderErrorInto(box, message, errorCode = '', context = 'photo', deps = {}) {
    const state = deps.state || { lang: 'tr', cfPersonal: false, api: null, lastVideoModels: [] };
    const $ = deps.$ || ((id) => document.getElementById(id));
    const t = deps.t || ((k) => k);
    const switchTab = deps.switchTab || (() => {});
    const showToast = deps.showToast || (() => {});
    const updateVideoModelHint = deps.updateVideoModelHint || (() => {});
    const setVideoError = deps.setVideoError || (() => {});
    while (box.firstChild) box.removeChild(box.firstChild);
    if (!message) {
      box.classList.add('hidden');
      return;
    }
    const info = explainError(message, errorCode, context, { lang: state.lang, cfPersonal: state.cfPersonal });
    const codeUpper = String(errorCode || '').toUpperCase();

    const head = document.createElement('div');
    head.className = 'flex items-center gap-2 mb-1.5 flex-wrap';

    const badge = document.createElement('span');
    badge.className = 'bg-[#EF4444]/20 border border-[#EF4444]/60 text-[#FCA5A5] text-[9px] font-semibold uppercase tracking-wider px-1.5 py-0.5 shrink-0';
    badge.textContent = state.lang === 'en' ? info.badgeEn : info.badge;

    const title = document.createElement('span');
    title.className = 'text-[#FEE2E2] font-semibold text-[11px] font-sans';
    title.textContent = info.title;

    head.appendChild(badge);
    head.appendChild(title);
    box.appendChild(head);

    const why = document.createElement('p');
    why.className = 'text-[#E5E5E5] font-sans text-[11px] leading-relaxed';
    why.textContent = info.why;
    box.appendChild(why);

    if (
      context === 'video' &&
      ['HF_TOKEN_REQUIRED', 'HF_ZEROGPU_LIMIT', 'HF_SCHEMA_CHANGED', 'KEYFRAME_LIMIT', 'HF_SPACE_ERROR', 'CF_DAILY_LIMIT', 'CF_NEURONS_LIMIT', 'HTTP_429', 'HTTP_503', 'BALANCE_EXHAUSTED', 'KLING_BALANCE'].includes(codeUpper)
    ) {
      const actions = document.createElement('div');
      actions.className = 'mt-2.5 flex flex-wrap gap-1.5';
      const curModel = $('vid-model-select').value;
      const makeSwitchBtn = (label, targetModel, primary = false) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = primary
          ? 'font-mono text-[9px] uppercase tracking-wider px-2 py-1 border border-accent bg-accent/20 text-ink hover:bg-accent hover:text-[#111111] cursor-pointer transition-colors'
          : 'font-mono text-[9px] uppercase tracking-wider px-2 py-1 border border-line bg-bg text-ink hover:border-accent cursor-pointer transition-colors';
        b.textContent = label;
        b.addEventListener('click', () => {
          if (!targetModel) {
            switchTab('settings');
            return;
          }
          $('vid-model-select').value = targetModel;
          updateVideoModelHint();
          setVideoError('');
          showToast(t('toast.engineSwitched'), 'ok');
        });
        return b;
      };

      if (codeUpper === 'HF_TOKEN_REQUIRED') {
        const tokenBtn = document.createElement('button');
        tokenBtn.type = 'button';
        tokenBtn.className = 'font-mono text-[9px] uppercase tracking-wider px-2 py-1 border border-accent bg-accent text-[#111111] font-semibold hover:opacity-90 cursor-pointer transition-opacity';
        tokenBtn.textContent = state.lang === 'en' ? '✦ Get Free HF Token' : '✦ Ücretsiz HF Token Al';
        tokenBtn.addEventListener('click', () => {
          if (state.api && typeof state.api.open_external_url === 'function') {
            state.api.open_external_url('https://huggingface.co/settings/tokens');
          }
          switchTab('settings');
        });
        actions.appendChild(tokenBtn);
      }

      if (curModel !== 'local_motion') {
        actions.appendChild(makeSwitchBtn(t('err.switchLocal'), 'local_motion', codeUpper !== 'HF_TOKEN_REQUIRED'));
      }
      const polReady = (state.lastVideoModels || []).some((m) => m.id === 'pol_wan22_fast' && m.enabled);
      if (polReady && !String(curModel || '').startsWith('pol_')) {
        actions.appendChild(makeSwitchBtn(t('err.switchPollinations'), 'pol_wan22_fast', false));
      }
      if (codeUpper === 'KEYFRAME_LIMIT' && curModel !== 'hf_ltx25_free') {
        actions.appendChild(makeSwitchBtn(t('err.switchLtx25'), 'hf_ltx25_free', false));
      }
      const klingReady = (state.lastVideoModels || []).some((m) => m.id === 'kling_direct' && m.enabled);
      if (klingReady && curModel !== 'kling_direct') {
        actions.appendChild(makeSwitchBtn(t('err.switchKling'), 'kling_direct', false));
      }
      actions.appendChild(makeSwitchBtn(t('err.openSettings'), '', false));
      box.appendChild(actions);
    }

    if (
      context === 'photo' &&
      (
        codeUpper === 'CF_DAILY_LIMIT' ||
        codeUpper === 'CF_NEURONS_LIMIT' ||
        codeUpper === 'HTTP_429' ||
        /cloudflare|neurons|havuz|shared pool/i.test(String(message || ''))
      ) &&
      !state.cfPersonal
    ) {
      const cfBtn = document.createElement('button');
      cfBtn.type = 'button';
      cfBtn.className = 'mt-2.5 font-mono text-[9px] uppercase tracking-wider px-2.5 py-1.5 border border-accent bg-accent/20 text-ink hover:bg-accent hover:text-[#111111] cursor-pointer transition-colors';
      cfBtn.textContent = t('cfWiz.errCtaBtn');
      cfBtn.addEventListener('click', () => {
        if (window.StudioCFWizard && typeof window.StudioCFWizard.open === 'function') {
          window.StudioCFWizard.open(1);
        }
      });
      box.appendChild(cfBtn);
    }

    if (info.raw && info.raw !== info.why) {
      const detail = document.createElement('p');
      detail.className = 'mt-2 pt-1.5 border-t border-[#EF4444]/30 text-[9px] text-[#FCA5A5]/80 font-mono break-words leading-snug';
      detail.textContent = `${t('err.techDetail')} ${info.raw}`;
      box.appendChild(detail);
    }

    box.classList.remove('hidden');
  }

  window.STUDIO01_ERRORS = {
    explainError,
    renderErrorInto,
  };
})();
