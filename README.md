# Prometheus (STUDIO-01)

Tamamen yerel ve güvenli çalışan, **anahtarsız ücretsiz başlangıç + BYOK (Kendi API Anahtarını Getir)** mantığında masaüstü AI Stüdyo uygulaması (**Prometheus**, önceki kod adı `STUDIO-01`).  
Python + `pywebview` ile geliştirilmiştir.

## Özellikler

- **Fotoğraf Stüdyosu (`MOD-01` · Aktif)**:
  - **Anahtarsız Ücretsiz:** **Cloudflare Workers AI** (`FLUX.1 Schnell` + `FLUX.2 Klein 4B` düzenleme, filigransız, günlük **10.000 ücretsiz Neurons** (~55–170 görsel/gün)) ve yedek **Pollinations.ai** (`Flux`, 45 sn/görsel).
  - **BYOK (Doğrudan Resmi API):** **Google Gemini** (`Nano Banana 3` & `Nano Banana 2.1`), **OpenAI** (`GPT-Image-2.6 Sunburst` & `GPT-Image-2.6 Flare`), **HuggingFace** (`FLUX.1 Schnell`) ve kendi **Cloudflare** hesabınız.
  - **Yaratıcı Araçlar:** 10 hazır stil, **8 sosyal medya platform formatı** (Instagram, YouTube, Telefon, X/LinkedIn), `512 / 768 / 1024 / 1080p`, **4× Varyasyon üretimi**, **Tek tık Arka Plan Silme** (AI RMBG + çevrimdışı akıllı kenar silici), **2×/4× HD/4K Yükseltme** (`Studio` + `AI Enhance`), **Outpainting (Genişletme)**, **Poz / Kompozisyon Kilidi**, **`★ Şablon`** favori kütüphanesi, **Bölgesel Fırça Düzenleme**, pozlama/renk ayarları, **`↶ Geri Al` (`Ctrl+Z`) & sürüm film şeridi**, **`✦ Güçlendir`** ve otomatik **TR → EN** çeviri.
- **Video Stüdyosu (`MOD-02` · Aktif)**:
  - **5 Üretim Modu:** Metinden Video (`t2v`), Fotoğraftan Video (`i2v`), Videoyu Düzenle (`v2v`), Videoyu Uzat (`extend`) ve **YouTube / Uzun Video (`30sn–5 dk`)**.
  - **Bağımsız Kurgu / Timeline Stüdyosu (`MOD-02T` · `Kurgu` sekmesi · `Alt+3`):** Video Stüdyosu'ndan ayrı butonla ve alt dock sekmesiyle açılır; sürüklenebilir **Videolar + Sesler Medya Havuzu** (`list_videos`, `list_audio_library`), bilgisayardan video/ses sürükle-bırak (`import_dropped_video`, `import_dropped_audio`), klip bazlı ses & sessize alma, **çoklu `A-TRACK` ses kanalları** (kırpma, hız `0.5×–2.0×`, zaman konumu, ses seviyesi, giriş/çıkış fade, döngü, gerçek hızda önizleme), **A1/A2 hız ayarları**, **`-14 LUFS` master normalizasyon**, `xfade` geçişleri, `#FF4F00` ses dalga formu, zamanlı `T1` altyazı ve lightbox'tan tek tık **`+ Kurgu`** aktarımı içerir.
  - **İleri AI Video & Proje Yönetimi:** **1080p / 2K / 4K UHD & 60fps** yerel yükseltme, **AI Dudak Senkronizasyonu (`LatentSync` + yerel sesli portre yedeği)**, **Proje Kaydet / Aç** (YouTube & Timeline JSON projeleri), **`★ Şablon`** kütüphanesi ve canlı kullanım/kota takibi.
  - **9 Video Motoru:**
    - *3 Ücretsiz & Anahtarsız AI:* **LTX-Video Distilled**, **LTX-2.3 Audio** (sesli), **Wan 2.2 14B AOTI**.
    - *Çevrimdışı & Sınırsız:* **Sinematik Hareket Motoru** (`imageio-ffmpeg` + Pillow, 6 kamera hareketi, 30sn'ye kadar).
    - *5 Doğrudan Resmi API (BYOK):* **Google Gemini** (`Omni 1.2 Flash`), **OpenAI** (`Sora 2 Pro HD` & `Sora 2`), **Kling AI** (`Kling 3.0` & `Kling 2.6`).
  - **Karakter Kilidi & Görsel Tutarlılık:** Fotoğraf, galeri veya aktif videodan kalıcı karakter kaydedip (`./outputs/.characters/`) aynı videonun sahnelerinde ve sonraki videolarda aynı yüzü, kıyafeti ve sabit `seed`'i koruma.
  - **Ses, Seslendirme & Müzik:** Ücretsiz Türkçe/İngilizce nöral seslendirme (`edge-tts`, 10 TR/Çok Dilli/EN ses, hız/ton), 6 prosedürel FFmpeg ortam sesi, özel **MP3** yükleme ve destekleyen modellerde doğrudan AI ses üretimi.
- **Ses & Müzik Stüdyosu (`MOD-02B` · Aktif)**:
  - **4 Ses Modu:** **Seslendirme (TTS)**, **AI Müzik & Atmosfer**, **Ses Efektleri (SFX & Video Foley)** ve **Stüdyo Ses Temizleme (`-14 LUFS`) + Whisper Altyazı Çıkarma**.
  - **Hız, Uzunluk, Ses Şiddeti & Dinamik (Tüm Motorlarda):** Evrensel konuşma hızı (`0.50×–2.00×` + `0.7× / 0.85× / 1.0× / 1.25× / 1.5×` hızlı presetleri), `-15Hz..+15Hz` ton, hedef süreye sığdırma (`Oto / 1–120s`), Müzikte `3–180s` ve SFX'te `0.5–30s` özel süre sürgüsü, **`10–200%` (canlı dB göstergeli + `alimiter` klip korumalı) ses şiddeti**, **`Yumuşak / Dengeli / Güçlü`** vurgu/dinamik ve **`0.0–3.0s` giriş/çıkış yumuşatma**.
  - **Ücretsiz & Anahtarsız Motorlar:** **Edge Neural TTS** (10 ses · yerel sinirsel hız & ton), **Cloudflare Deepgram Aura-1** (`/tts` · 12 konuşmacı), **Cloudflare Whisper Large v3 Turbo** (`/transcribe` · metin + WebVTT + Timeline altyazı), **HuggingFace ResembleAI Chatterbox** (duygu & ses klonlama), **HuggingFace MusicGen**, **HuggingFace MMAudio** (metin→SFX & video→ses foley), ayrıca çevrimdışı **6 atmosfer yatağı** ve **8 SFX efekti**.
  - **BYOK (Doğrudan Resmi API):** **OpenAI `gpt-4o-mini-tts`** (`tts-1` yedekli · doğal `speed`), **Google Gemini `3.8 Flash TTS`** ve **Google Lyria 4** (`48 kHz` stereo AI müzik).
  - **Tek Tık Aktarım:** Canlı `#EA5A1C` ses dalga formu önizlemesi, `./outputs/audio/` kitaplığı ve tek tık **`→ Video Müziği`**, **`→ Timeline A2`**, **`→ Dudak Senkron`**, **`→ Timeline Altyazı`** bağlantıları.
- **Galeri, Ayarlar, TR / EN & İnteraktif Rehber (Aktif)**:
  - `./outputs/` altındaki tüm fotoğraf ve videolar için filtreli ızgara, token korumalı HTTP `Range` oynatma ve ortak lightbox.
  - **5 Doğrudan Resmi BYOK sağlayıcı** için maskelenmiş (`sk-••••1234`) yerel kasa ve bağlantı testi (`Google Gemini`, `OpenAI`, `Kling AI`, `Cloudflare`, `HuggingFace`).
  - Tam **TR / EN** dil desteği, anlaşılır hata kartları ve ilk açılışta (veya üst bardaki **`? REHBER`** ile) başlayan **9 adımlı interaktif rehber**.
- **3D & Oyun:** Yol haritası taslak ekranları.

## Ücretsiz Kişisel Cloudflare Hesabınızı Bağlama (2 Dakika · Önerilen)

Uygulama içindeki varsayılan anahtarsız Cloudflare proxy'si tüm kullanıcılar arasında **ortak günlük 10.000 Neurons ücretsiz havuzu** paylaşır; 30+ aktif kullanıcı olduğunda ortak kota hızla dolabilir.

Kendi tamamen izole günlük **10.000 Neurons (~57 FLUX.1 görsel, FLUX.2 düzenleme, Deepgram Aura-1 ses & Whisper altyazı)** kotanızı almak için uygulama içindeki **4 adımlı interaktif kurulum sihirbazını** açabilirsiniz (*kredi kartı gerekmez*):

- Üstteki **ORTAK HAVUZ** bandındaki **`✦ Adım Adım Kişisel Kota Kur (2 dk)`** butonundan,
- Üst bar'daki **`CF ORTAK`** göstergesinden,
- Açılış bilgilendirme penceresinden, **Ayarlar → Cloudflare** kartından veya fotoğraf kota hata kartından açılır.
- **Akıllı Doğrulama:** Cloudflare panel URL'sini olduğu gibi yapıştırdığınızda 32 karakterlik `Account ID` otomatik ayıklanır; token kaydetmeden önce hem `/user/tokens/verify` hem de `0-Neuron` Workers AI izni test edilir ve anahtar yalnızca cihazınızdaki şifreli kasada (`keyring`) saklanır.

## Güvenlik (BYOK)

- API anahtarları öncelikle işletim sisteminin şifreli kasasında (`keyring`) saklanır.
- Keyring kullanılamayan ortamlarda yerel `.vault_secret.json` yedeğine düşer (`.gitignore` tarafından hariç tutulur).
- Ham API anahtarları **asla** arayüze gönderilmez; UI yalnızca maskelenmiş gösterim alır.
- Kling AI doğrudan API bağlantısında `ACCESS_KEY:SECRET_KEY` (HS256 JWT) ve tekil API anahtarı desteklenir.

## Kurulum

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe main.py
```

## Dosya Yapısı

```text
├── main.py                # PyWebView penceresi ve JS köprüsü (StudioAPI)
├── vault.py               # Keyring + JSON fallback güvenli API anahtar kasası (5 doğrudan sağlayıcı)
├── generators.py          # MOD-01 7 fotoğraf motoru (ücretsiz + Nano Banana 3/2.1 + GPT-Image-2.6) ve testler
├── photo_tools.py         # 4× varyasyon, RMBG arka plan silme, 2×/4× HD/4K upscale, outpaint, poz haritası
├── video_generators.py    # MOD-02 9 video motoru (4 ücretsiz + Omni 1.2 / Sora 2 Pro / Kling 3.0 & 2.6)
├── video_tools.py         # 1080p/2K/4K & 60fps video yükseltme ve AI Dudak Senkronu (LatentSync)
├── timeline_studio.py     # Çok kanallı FFmpeg video kurgu (xfade, hız, dalga formu, zamanlı altyazı)
├── youtube_studio.py      # 30sn–5 dk YouTube storyboard, altyazı, Sahne Zinciri & birleştirme
├── projects_store.py      # Proje kaydet/aç (YouTube & Timeline) ve favori prompt/şablon kütüphanesi
├── usage_tracker.py       # Cloudflare 10.000 Neurons günlük takip ve BYOK USD maliyet tahmini
├── audio_engine.py        # Ücretsiz edge-tts (10 ses, hız/ton), 6 ortam sesi & AAC miks
├── audio_studio.py        # MOD-02B Ses Stüdyosu (Aura-1, Whisper, Chatterbox, MusicGen, MMAudio, SFX, -14 LUFS)
├── characters.py          # Kalıcı Karakter Kilidi ve görsel tutarlılık yardımcıları
├── media_server.py        # 127.0.0.1 token korumalı HTTP Range (206) video/ses/görsel sunucusu
├── tests/
│   └── test_studio01.py   # 12 testlik otomatik unittest paketi (backend + ses + CF sihirbaz + UI/i18n sözleşmeleri)
├── ui/
│   ├── index.html         # Sakin mat endüstriyel arayüz (TR/EN, Karakter Kilidi, 9 adımlı rehber, CF sihirbaz modalı)
│   ├── pro_studio.js      # Timeline, proje yönetimi, Pro fotoğraf/video ve kota paneli denetleyicisi
│   ├── audio_studio.js    # Ses & Müzik Stüdyosu (4 mod, hız/süre/şiddet/fade, dalga formu, Whisper, kitaplık)
│   └── cf_wizard.js       # 4 adımlı interaktif Cloudflare kişisel ücretsiz kota kurulum sihirbazı
├── cloudflare-worker/     # Ücretsiz Cloudflare Workers AI proxy'si (worker.js)
├── docs/
│   └── STUDIO-01_HANDOFF.md
├── requirements.txt
└── .gitignore
```
