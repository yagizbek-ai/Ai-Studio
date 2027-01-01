# STUDIO-01

Tamamen yerel ve güvenli çalışan, **anahtarsız ücretsiz başlangıç + BYOK (Kendi API Anahtarını Getir)** mantığında masaüstü AI Stüdyo uygulaması.  
Python + `pywebview` ile geliştirilmiştir.

## Özellikler

- **Fotoğraf Stüdyosu (`MOD-01` · Aktif)**:
  - **Anahtarsız Ücretsiz:** **Cloudflare Workers AI** (`FLUX.1 Schnell` + `FLUX.2 Klein 4B` düzenleme, filigransız, günde **30 görsel**) ve yedek **Pollinations.ai** (`Flux`, 45 sn/görsel).
  - **BYOK (Sınırsız):** **Google Gemini** (`3.1 Flash Image / Nano Banana 2`), **OpenAI** (`DALL-E 3` / `gpt-image-1`), **Fal.ai** (`FLUX.1 Schnell` / `FLUX Dev img2img`), **HuggingFace** (`FLUX.1 Schnell`) ve kendi **Cloudflare** hesabınız.
  - **Yaratıcı Araçlar:** 10 hazır stil, **8 sosyal medya platform formatı** (Instagram, YouTube, Telefon, X/LinkedIn), `512 / 768 / 1024 / 1080p`, yerel fotoğraf yükleme, **Bölgesel Fırça Düzenleme** (`Bölge Seç`), pozlama/renk ayarları, **`↶ Geri Al` (`Ctrl+Z`) & sürüm film şeridi**, **`✦ Güçlendir`** AI prompt güçlendirici ve otomatik **TR → EN** çeviri.
- **Video Stüdyosu (`MOD-02` · Aktif)**:
  - **5 Üretim Modu:** Metinden Video (`t2v`), Fotoğraftan Video (`i2v`), Videoyu Düzenle (`v2v`), Videoyu Uzat (`extend`) ve **YouTube / Uzun Video (`30sn–5 dk`)** (storyboard planlayıcı, Türkçe/İngilizce gömülü altyazı, Sahne Zinciri ve canlı ilerleme).
  - **16 Video Motoru:**
    - *3 Ücretsiz & Anahtarsız AI:* **LTX-Video Distilled**, **LTX-2.3 Audio** (sesli), **Wan 2.2 14B AOTI**.
    - *Çevrimdışı & Sınırsız:* **Sinematik Hareket Motoru** (`imageio-ffmpeg` + Pillow, 6 kamera hareketi, 30sn'ye kadar).
    - *12 BYOK Bulut Motoru:* **Kling AI (Doğrudan API v2.5 Turbo)**, **Replicate** (`Wan 2.2 Fast Ekonomik`, `Kling 2.1`), **Fal.ai** (`LTX-Video 13B Fast Ekonomik`, `Veo 3.1`, `Kling 2.5 Turbo Pro`, `Wan 2.2 A14B`, `Hailuo 02`, `Luma Ray 2`), **Google Gemini** (`Omni 1.2 Flash`), **OpenAI** (`Sora 2`) ve **Runway** (`Gen-4 / Gen-4.5`).
  - **Karakter Kilidi & Görsel Tutarlılık:** Fotoğraf, galeri veya aktif videodan kalıcı karakter kaydedip (`./outputs/.characters/`) aynı videonun sahnelerinde ve sonraki videolarda aynı yüzü, kıyafeti ve sabit `seed`'i koruma.
  - **Ses, Seslendirme & Müzik:** Ücretsiz Türkçe/İngilizce nöral seslendirme (`edge-tts`), 4 prosedürel FFmpeg ortam sesi, özel **MP3** yükleme ve destekleyen modellerde doğrudan AI ses üretimi.
- **Galeri, Ayarlar, TR / EN & İnteraktif Rehber (Aktif)**:
  - `./outputs/` altındaki tüm fotoğraf ve videolar için filtreli ızgara, token korumalı HTTP `Range` oynatma ve ortak lightbox.
  - **8 BYOK sağlayıcı** için maskelenmiş (`sk-••••1234`) yerel kasa ve bağlantı testi.
  - Tam **TR / EN** dil desteği, anlaşılır hata kartları ve ilk açılışta (veya üst bardaki **`? REHBER`** ile) başlayan **9 adımlı interaktif rehber**.
- **3D & Oyun:** Yol haritası taslak ekranları.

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
├── vault.py               # Keyring + JSON fallback güvenli API anahtar kasası (8 sağlayıcı)
├── generators.py          # MOD-01 fotoğraf motorları, stil/platform presetleri ve bağlantı testleri
├── video_generators.py    # MOD-02 16 video motoru, v2v/extend, Kling doğrudan & FFmpeg araçları
├── youtube_studio.py      # 30sn–5 dk YouTube storyboard, altyazı, Sahne Zinciri & birleştirme
├── audio_engine.py        # Ücretsiz edge-tts seslendirme, ortam sesleri & AAC miks
├── characters.py          # Kalıcı Karakter Kilidi ve görsel tutarlılık yardımcıları
├── media_server.py        # 127.0.0.1 token korumalı HTTP Range (206) MP4 yayın sunucusu
├── ui/
│   └── index.html         # Industrial Minimalist arayüz (TR/EN, Karakter Kilidi, 9 adımlı rehber)
├── cloudflare-worker/     # Ücretsiz Cloudflare Workers AI proxy'si (worker.js)
├── docs/
│   └── STUDIO-01_HANDOFF.md
├── requirements.txt
└── .gitignore
```
