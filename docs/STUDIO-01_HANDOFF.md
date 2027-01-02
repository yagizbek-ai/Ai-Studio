# STUDIO-01 — Tam Proje Devir Notu (Handoff Notebook)

> Bu dosya, proje bağlamı dolduğunda yeni bir sohbette **kaldığın yerden birebir aynı detayla** devam edebilmek için hazırlanmış harici teknik hafızadır. **Hiçbir API anahtarı, token veya gizli veri içermez.**

- **Son Güncelleme:** 2027-01-02 (Türkiye saati ~13:47 — Kurgu Efekti & Geçiş Stüdyosu + 10/gün bildirim temizliği tamamlandı)
- **Çalışma Klasörü:** `c:\Users\umity\OneDrive\Desktop\AI-Studio`
- **İşletim Sistemi / Kabuk:** Windows · PowerShell 5.1 (`ExecutionPolicy` `.ps1` betiklerini engeller)
- **Toplam Kaynak Kod:** **32.861 fiziksel satır** (33 modüler kaynak dosya; `tests/` ve dokümanlar hariç)

---

## 1. Ürün Vizyonu ve Tasarım Kuralları (KESİNLİKLE KORUNACAK)

- **Uygulama Adı:** `STUDIO-01 — Yerel AI Stüdyo`
- **Felsefe:**
  1. Uygulamayı indiren son kullanıcı **hiç API anahtarı girmeden** ücretsiz olarak fotoğraf ve video üretip düzenleyerek başlayabilmelidir.
  2. İsteyen kullanıcı **Ayarlar (BYOK)** sekmesinden kendi API anahtarını ekleyerek profesyonel bulut modellerini ve sınırsız kullanımı açar.
- **Estetik ("Industrial Minimalist / Tactile Studio" — Teenage Engineering × Linear):**
  - Klişe lacivert / mor-mavi neon gradyan / sol sidebar **KESİNLİKLE YOK**.
  - Arka plan: Mat antrasit `#111111`
  - Paneller / kartlar: `#181818`
  - Kenarlıklar: Keskin `1px solid #262626` (yumuşak gölge yerine)
  - Ana metin: `#F3F3F3`, İkincil metin: `#888888`
  - Tek vurgu rengi: Sinyal Turuncusu `#FF4F00`
  - Tipografi: `Space Grotesk` (başlıklar/UI) + `JetBrains Mono` (prompt, teknik etiket, telemetri)
  - Yerleşim:
    - Üstte **40px durum çubuğu** (sol: `STUDIO-01` · `BYOK // YEREL`; sağ: `TR | EN` dil anahtarı, `? BİLGİ`, `KEYRING` / `JSON YEDEK` çipi, yeşil nokta + `Yerel Kasa Aktif`).
    - Alt ortada yüzen **Floating Dock**: **6 aktif sekme** (`Fotoğraf`, `Video`, `Kurgu`, `Ses`, `Galeri`, `Ayarlar`, `Alt+1..6`; `3D` ve `Oyun` placeholder'ları kaldırıldı).
    - Aktif üretim sekmeleri **%30 sol kontrol paneli / %70 sağ noktalı (dot-grid) tuval**.

---

## 2. Dosya Haritası ve Satır Sayıları

| Dosya | Fiziksel Satır | Boş Hariç | Görev |
| --- | ---: | ---: | --- |
| [main.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/main.py) | 621 | 545 | PyWebView giriş noktası ve `StudioAPI` JS köprüsü (karakter kasası, ses/müzik yükleme, YouTube storyboard/render/ilerleme dahil) |
| [vault.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/vault.py) | 179 | 153 | `keyring` şifreli API kasası (`.vault_secret.json` yedeğiyle), **5 doğrudan resmi sağlayıcı** (`gemini`, `openai`, `kling`, `cloudflare`, `huggingface`), maskeli dönüş (`sk-••••1234`) |
| [generators.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/generators.py) | — | — | `MOD-01` **7 fotoğraf motoru** (ücretsiz Cloudflare FLUX.1/2 & Pollinations + doğrudan `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gpt-image-2.6-sunburst`, `gpt-image-2.6-flare`, `hf_flux`), maskeleme, pozlama/renk, **5 sağlayıcı bağlantı testi**, `BALANCE_EXHAUSTED` sınıfı |
| [video_generators.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/video_generators.py) | — | — | `MOD-02` video üretim (`t2v`, `i2v`, `v2v`, `extend`, `youtube`), **9 motor** (3 anahtarsız AI + çevrimdışı Hareket Motoru + 5 doğrudan resmi BYOK: `gemini_omni_video`, `openai_sora2_pro`, `openai_sora2`, `kling_direct` [3.0], `kling_v26` [2.6]) |
| [characters.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/characters.py) | 277 | 232 | `./outputs/.characters/` altında kalıcı Karakter Kilidi kasası (`save_character`, `list_characters`, `delete_character`, `build_consistency_prompt`, Galeri dışı) |
| [audio_engine.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/audio_engine.py) | 362 | 318 | Ücretsiz nöral seslendirme (`edge-tts`, 5 ses), OpenAI `tts-1` yedeği, 4 prosedürel FFmpeg ortam sesi, müzik yükleme ve AAC `192k` miks/mux |
| [youtube_studio.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/youtube_studio.py) | 820 | 747 | Uzun YouTube video stüdyosu (`30sn–5dk`): storyboard planlayıcı, sahne zinciri (`prev_last_frame`) + ortak seed + karakter tutarlılığı, Türkçe UTF-8 altyazı, senkron TTS, `ffmpeg concat` |
| [media_server.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/media_server.py) | 209 | 183 | Sadece `127.0.0.1` üzerinde rastgele token korumalı, HTTP `Range` (`206 Partial Content`) destekli MP4/görsel yayın sunucusu |
| [ui/index.html](file:///c:/Users/umity/OneDrive/Desktop/Gamee/ui/index.html) | 5.590+ | 5.264+ | Tailwind CSS CDN + Vanilla JS tek dosya arayüz, **300 / 300 TR/EN i18n anahtarı**, Karakter Kilidi modal/paneli, doğrudan Kling AI ayarı, tek tık yedek motor butonlu hata kartı ve **9 adımlı interaktif rehber** (`? REHBER`) |
| [timeline_effects_catalog.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_effects_catalog.py) | 373 | — | `MOD-02T` **34 FFmpeg `xfade` geçişi** (5 kategori) + **16 görsel klip efekti** (4 kategori) ve güvenli doğrusal filtre üreticisi |
| [timeline_fx.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_fx.py) | 474 | — | Renk/poz/dönüşüm/opaklık, klip efekt bağlayıcı (`include_effects`), ses DSP zinciri (Pitch, EQ, denoise, reverb, pan) ve UTF-8 altyazı çizici |
| [timeline_studio.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_studio.py) | 805 | — | Çok kanallı FFmpeg video/fotoğraf kurgu motoru (Ken Burns + efekt sıralaması, `xfade` `0.15–2.0s`, `A-TRACK` sessiz koruma, `-14 LUFS`, ducking) |
| [video_providers.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/video_providers.py) | 429 | — | Yeni nesil ücretsiz HF ZeroGPU (`LTX-2.5 Audio`, `HunyuanVideo 1.5`, `MiniMax H3`, `Wan 2.2 First-Last Frame`) + Pollinations.ai video ağ geçidi |
| [ui/timeline_effects.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_effects.js) | 716 | — | Sol panel `Geçişler`/`Efektler` kütüphanesi, sürükle-bırak, `Video ↔ Fotoğraf` arası canlı geçiş önizlemesi (`#tl-trans-out`) ve `#tl-fx-overlay` |
| [ui/timeline_direct.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_direct.js) | 648 | — | Orantılı `V1/T1/A+` kanal tuvali, tıklanabilir/sürüklenebilir geçiş eklem rozetleri (`.tl-joint-pill`), `FX` rozetleri ve kenardan kırpma |
| [ui/timeline_inspector.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_inspector.js) | 1.274 | — | Video/fotoğraf/altyazı/ses/**geçiş** Denetçisi (`Temel`, `Boyut`, `Renk`, `Efekt`, `Ses`, `Geçiş`) + canlı monitör önizleme |
| [ui/timeline_layout.css](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_layout.css) | 714 | — | Splitter/floating paneller, kısayol modalı, geçiş/efekt kartları, `.tl-joint-pill` ve `#tl-fx-overlay` stilleri |
| [cloudflare-worker/worker.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/cloudflare-worker/worker.js) | 341 | 312 | Canlı Cloudflare Worker kaynak kodu (`/health`, `/generate`, `/edit`, `/enhance`, `/tts`, `/transcribe`; `DAILY_LIMIT=10`) |
| [README.md](file:///c:/Users/umity/OneDrive/Desktop/Gamee/README.md) | 48 | 39 | Proje özeti ve kurulum kılavuzu |
| `requirements.txt` | 6 | 6 | `pywebview>=5.0`, `requests>=2.31.0`, `keyring>=25.0.0`, `Pillow>=10.0.0`, `imageio-ffmpeg>=0.5.1`, `edge-tts>=7.0.0` |
| `.gitignore` | — | — | `outputs/`, `venv/`, `.venv/`, `__pycache__/`, `*.env`, `.env*`, `*secret*.json`, `*.key`, `.DS_Store`, `Thumbs.db` |

```mermaid
flowchart LR
  UI["ui/index.html (PyWebView)"] <--> API["main.py (StudioAPI)"]
  API --> V["vault.py (OS Keyring, 7 Provider)"]
  API --> IMG["generators.py (MOD-01 Fotoğraf)"]
  API --> VID["video_generators.py (MOD-02 Video, 12 Motor)"]
  API --> YT["youtube_studio.py (30s–5dk Storyboard)"]
  API --> AUD["audio_engine.py (TTS / Ortam / Müzik)"]
  API --> MS["media_server.py (127.0.0.1 Range MP4)"]
  IMG --> CF["Cloudflare Worker (FLUX.1 / FLUX.2 / Llama 3.3)"]
  IMG --> POL["Pollinations.ai"]
  YT --> VID
  YT --> AUD
  VID --> AUD
  VID --> LTX["HF ZeroGPU: LTX-Video Distilled"]
  VID --> WAN["HF ZeroGPU: Wan 2.2 14B AOTI"]
  VID --> FF["Yerel imageio-ffmpeg + Pillow"]
  VID --> PRO["BYOK: Gemini / OpenAI / Fal / Runway / Replicate"]
```

---

## 3. Tamamlanan Özellikler

### A. `MOD-01 // FOTOĞRAF` (Tamamen Aktif)
- **Modeller:**
  - *Ücretsiz & Anahtarsız #1:* **Cloudflare Workers AI** (`FLUX.1 Schnell` `/generate` + `FLUX.2 Klein 4B` `/edit`, filigransız, günlük 10.000 ücretsiz Neurons üst sınırı (~55–170 görsel/gün)). Ayrıca Ayarlar'dan kendi `ACCOUNT_ID:API_TOKEN` veya Proxy URL'si girilebilir.
  - *Ücretsiz & Anahtarsız #2:* **Pollinations.ai** (`model=flux`, ağ başına 45 sn'de 1 görsel limiti, canlı geri sayım sayacı `BEKLE (44s)`).
  - *BYOK:* **Google Gemini** (`gemini-3.1-flash-image` / `gemini-3.1-flash-lite-image`), **OpenAI** (`dall-e-3` + `gpt-image-1` `/v1/images/edits`), **Fal.ai** (`flux/schnell` + `flux/dev/image-to-image`), **HuggingFace** (`FLUX.1-schnell`).
- **Yetenekler:**
  - Otomatik **TR → EN** prompt çevirisi (`translate.googleapis.com`, açılıp kapatılabilir).
  - Tek tıkla **`✦ Güçlendir`** (Cloudflare Llama 3.3 70B `/enhance` + yerel fallback).
  - **10 hazır stil** (renkli swatch örnekleriyle): Ham, Sinematik, Ürün Stüdyo, 3D Render, Mimari, Analog Film, İllüstrasyon, Siyah-Beyaz, IG Estetik, YouTube Kapak.
  - **8 platform formatı** (orantılı mini çerçevelerle): Özel, IG Post `1080×1350`, IG Story/Reels `1080×1920`, IG Kare `1080×1080`, YouTube Kapak `1280×720`, YouTube Banner `2560×1440`, Telefon Ekranı `1170×2532`, X/LinkedIn Kapak `1500×500`.
  - **4 çözünürlük katmanı:** `512`, `768`, `1024`, `1080p` (Lanczos yerel upscale + hafif keskinleştirme).
  - **Yerel fotoğraf yükleme** (`↑ Fotoğraf Yükle`), **Bölgesel Fırça Düzenleme** (`Bölge Seç` — maskelenmeyen pikseller orijinalle birebir korunur), **Pozlama & Renk** (`Ayarla`: Parlaklık, Kontrast, Doygunluk, Sıcaklık).
  - **Düzenleme Geçmişi & Geri Alma:** Üst barda `↶ Geri Al` (`Ctrl+Z` / `Ctrl+Y`), altta sürüm film şeridi (`ORJ`, `#2`, ...), `Basılı Tut: Önce` karşılaştırma tuşu.
  - **Çapraz geçiş:** Üst barda ve Galeri önizlemesinde **`→ Video`** tuşu.
  - Çıktılar `./outputs/images/` klasörüne otomatik kaydedilir.

### B. `MOD-02 // VIDEO` (Tamamen Aktif — Asıl Odak Modülü)
- **5 Üretim Modu (2×2 + tam genişlik `YouTube` seçici):**
  1. **`t2v` — Metinden Video**
  2. **`i2v` — Fotoğraftan Video** (Başlangıç karesi + opsiyonel bitiş karesi; yükleme veya galeriden seçme)
  3. **`v2v` — Videoyu Düzenle** (Mevcut videonun stilini / görünümünü değiştirme)
  4. **`extend` — Videoyu Uzat** (Mevcut videonun devamını üretip kesintisiz `ffmpeg concat` ile birleştirme)
  5. **`youtube` — YouTube / Uzun Video (`30sn–5 dk`)** ([youtube_studio.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/youtube_studio.py)):
     - Hedef süre (`30s / 1m / 2m / 3m / 5m`), `✦ Sahnelere Böl` (çok satırlı senaryo ayrıştırma → Gemini `gemini-3.5-flash-lite` / `gemini-3.5-flash` / `gemini-2.5-flash-lite` → OpenAI `gpt-4o-mini` → yerleşik TR/EN çok sahneli şablon).
     - Düzenlenebilir sahne kartları (`+ Sahne Ekle`, görsel prompt, seslendirme metni, süre, kamera/hareket).
     - Her sahne için `edge-tts` senkron seslendirme (sahne süresini otomatik uzatır), seçili görsel motor (`local_motion` veya herhangi bir AI motoru), Türkçe UTF-8 destekli alt bant gömülü altyazı (Pillow + `#FF4F00` sol şerit, `arialbd.ttf`/`segoeuib.ttf`/`calibrib.ttf`).
     - Stereo AAC normalizasyonu + FFmpeg `concat=n=N:v=1:a=1` + opsiyonel arka plan ortam/müzik miksi + canlı ilerleme takibi (`get_youtube_progress`).
- **16 Video Motoru:**
  - *Ücretsiz & Anahtarsız AI #1:* **LTX-Video Distilled** (`Lightricks/ltx-video-distilled` ZeroGPU Gradio API, sabit `seed` destekli).
  - *Ücretsiz & Anahtarsız AI #2:* **LTX-2.3 Audio** (`Lightricks/LTX-2-3` ZeroGPU Gradio API, 8 parametreli `/generate_video`, sesli AI video, sabit `seed` destekli).
  - *Ücretsiz & Anahtarsız AI #3:* **Wan 2.2 14B AOTI** (`zerogpu-aoti/wan2-2-fp8da-aoti-faster` ZeroGPU Gradio API, `steps=4`, sabit `seed` destekli).
  - *Ücretsiz · Çevrimdışı · Sınırsız:* **Sinematik Hareket Motoru** (`imageio-ffmpeg` + Pillow `BILINEAR` affine warp, 24fps H.264 `yuv420p` `+faststart`, **maks 30sn** tek klip).
  - *12 BYOK Pro & Ekonomik Bulut Motor (Ayarlar'dan anahtar eklenince otomatik açılır):*
    - **Kling AI — Doğrudan API (v2.5 Turbo)** (`kling_direct`, `api-singapore.klingai.com` / `api.klingai.com`, tek API anahtarı veya `ACCESS_KEY:SECRET_KEY` saf stdlib HS256 JWT, raw base64 `image` + `image_tail`).
    - **Replicate — Wan 2.2 Fast (Ekonomik Bulut)** (`wan-video/wan-2.2-t2v-fast` / `i2v-fast`, `last_image` + sabit `seed`).
    - **Fal.ai — LTX-Video 13B Fast (Ekonomik Bulut)** (`fal-ai/ltx-video-13b-distilled`, sabit `seed`).
    - **Google Gemini — Omni 1.2 Flash** (native AI ses, `t2v`, `i2v`, 2 kare geçiş, `v2v`, `extend`, karakter tutarlılık yönergesi).
    - **OpenAI — Sora 2**, **Fal.ai — Google Veo 3.1** (native AI ses), **Fal.ai — Wan 2.2 A14B** (`seed` destekli), **Fal.ai — Kling 2.5 Turbo Pro**, **Fal.ai — MiniMax Hailuo 02**, **Fal.ai — Luma Ray 2**, **Runway — Gen-4 / Gen-4.5**, **Replicate — Kling v2.1**.
- **Karakter Kilidi & Görsel Tutarlılık ([characters.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/characters.py)):**
  - `./outputs/.characters/` içinde kalıcı portre + görsel tanım + sabit seed (Galeri ve Git dışında).
  - Tek tık **`+ Yeni`** (fotoğraf yükleme / galeri) veya video tuvalinde **`Karakter Kaydet`** (aktif videodan otomatik kare çıkarır).
  - Seçili karakter tüm video motorlarında referans kare, tutarlılık prompt öneki ve sabit `seed` olarak enjekte edilir; YouTube modunda **`Sahne Zinciri`** son kareyi bir sonraki sahneye taşır.
- **`KEYFRAME_LIMIT` Düzeltmesi:**
  - `_generate_base_keyframe` artık Cloudflare FLUX ve yedek Pollinations birlikte limite takıldığında ham Pollinations fotoğraf mesajı yerine açıklayıcı `KEYFRAME_LIMIT` kartı döndürür (kısa ≤8 sn beklemede otomatik 1 kez yeniden dener; `ref_img` varsa güvenle karaktere düşer).
- **Ses & Müzik Motoru ([audio_engine.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/audio_engine.py)):**
  - *Ücretsiz Nöral Seslendirme (`edge-tts`):* `tr-TR-AhmetNeural`, `tr-TR-EmelNeural`, `en-US-AndrewNeural`, `en-US-AriaNeural`, `en-GB-SoniaNeural` (yeni event loop; hata durumunda OpenAI `tts-1` yedeği).
  - *Ortam Sesi (FFmpeg `lavfi` prosedürel stereo):* `cinematic_drone`, `lofi_pulse`, `rain_night`, `space_ambient`.
  - *Kendi Müziğini Yükle:* `↑ MP3` (`upload_audio` native seçici) ile özel arka plan müziği.
  - *Native AI Ses Seçeneği:* `gemini_omni_video`, `openai_sora2`, `fal_veo3` için doğrudan model içi ses üretimi anahtarı (`generate_audio`).
  - *Miks/Mux:* Seslendirme + ortam/müzik katmanları AAC `192k` olarak MP4 içine gömülür.
- **Arayüz & Altyapı:**
  - `upload_video()` native dosya seçici (`.mp4/.webm/.mov`, maks 150 MB) ve `upload_audio()` seçici.
  - `#frame-picker-modal` hem fotoğraf (`start`/`end`) hem video (`video`) seçimi destekler.
  - Video tuvalinde ve Galeri lightbox'ta tek tık **`Düzenle`** ve **`Uzat +`** butonları.
  - `LocalMediaServer` (`media_server.py`) ile base64 şişmesi olmadan token korumalı HTTP `Range` (`206`) akışı.
  - Küçük resimler `./outputs/videos/.thumbs/<stem>.jpg` içinde önbelleklenir (Galeri taraması `.thumbs` klasörünü atlar).
  - Windows `WinError 32` dosya kilidi önlemi: video silmeden ve lightbox kapatmadan önce `pause(); removeAttribute('src'); load();`.
  - Çıktılar `./outputs/videos/` klasörüne otomatik kaydedilir.

### C. Galeri, Ayarlar, Hata Kartları ve Çoklu Dil
- **Galeri:** `Tümü / Fotoğraflar / Videolar` filtre butonları, MP4 rozetli video kartları, ortak fotoğraf/video lightbox.
- **Ayarlar:** **8 sağlayıcı** kasası (`cloudflare`, `gemini`, `openai`, `fal`, `kling`, `huggingface`, `runway`, `replicate` — Ekle / Test / Sil), arayüz dili (`TR / EN`), `save_key`/`delete_key` hem `models` hem `video_models` listesini anında günceller.
- **Hata Kartları:** Ham HTTP kodları yerine 3 parçalı anlaşılır Türkçe/İngilizce kartlar (`CF_3030`, `KEYFRAME_LIMIT`, `KLING_BALANCE`, `KLING_FAILED`, `HTTP_402`, `HTTP_429`, `HTTP_401/403`, `HTTP_404`, `HTTP_502/503`, `TIMEOUT`, `NETWORK`, `FFMPEG_MISSING`, `HF_ZEROGPU_LIMIT`, `GEMINI_VIDEO_BILLING`, `FAL_QUEUE_FAILED`, `OPENAI_VIDEO_FAILED`, `RUNWAY_FAILED`, `REPLICATE_FAILED`, `AUDIO_FAILED`).
- **İnteraktif Adım Adım Rehber (`? REHBER` / `? TOUR`):** İlk açılışta (veya üst bardaki `? REHBER` butonuyla her zaman) 9 adımlı spotlight turu otomatik açılır (`studio01_tour_done`).
- **Açılış Kartı (`DİKKAT` / `NOTICE`):** Ücretsiz limitler ve BYOK bilgisi; `Rehberi Başlat`, `Bir daha gösterme` + üst bardaki `? BİLGİ` ile tekrar açılabilir.
- **TR / EN:** **327 / 327** tam anahtar eşitliği (`localStorage` `studio01_lang`).

### D. Yol Haritası (Taslak Sekmeler)
- `MOD-03 // 3D` — Henüz taslak (`Modül Hazırlanıyor`).
- `MOD-04 // OYUN` — Henüz taslak (`Modül Hazırlanıyor`).

---

## 4. Canlı Bulut Kaynakları (Gizli Anahtar İçermez)

- **GitHub Deposu:** `https://github.com/yagizbek-ai/Ai-Studio` *(hesap: `yagizbek-ai`)*
  - **Önemli:** GitHub en son `d10aa38` commit'ine kadar eşitlendi; yeni özellikler (Ses hız/süre/şiddet ve Cloudflare 4 adımlı kurulum sihirbazı) kullanıcı onayıyla `gh.cmd` Git Data REST API üzerinden tek atomik commit olarak eşitlenir. Kullanıcı açıkça istemedikçe GitHub'a push edilmez.
- **Cloudflare Account ID:** `c3c57087216712c0ccdcfd35f0563084`
- **Canlı Cloudflare Worker Proxy:** `https://studio01-free-proxy.yagizbek-ai.workers.dev`
  - Binding: `AI`, `DAILY_LIMIT="0"`, `ENHANCE_LIMIT="0"`, `DAILY_NEURONS_LIMIT="10000"` (Cloudflare 10.000 Neurons/gün ücretsiz tavanı; `3036`/`3040` hataları temiz `429`/`503` olarak döner)
  - Uçlar: `GET /health`, `POST /generate`, `POST /edit`, `POST /enhance` (`@cf/meta/llama-3.3-70b-instruct-fp8-fast`), `POST /tts` (`@cf/deepgram/aura-1`), `POST /transcribe` (`@cf/openai/whisper-large-v3-turbo`)
- **HuggingFace ZeroGPU Spaces (Ücretsiz & Anahtarsız):**
  - LTX-Video Distilled: `https://lightricks-ltx-video-distilled.hf.space`
  - Wan 2.2 14B AOTI Faster: `https://zerogpu-aoti-wan2-2-fp8da-aoti-faster.hf.space`
  - Yedek Wan 2.2 Spaces (tespit edildi, henüz bağlanmadı): `r3gm/wan2-2-fp8da-aoti-preview`, `dream2589632147/Dream-wan2-2-fp8da-aoti-preview-2`
  - İpucu: Kullanıcı Ayarlar'a ücretsiz bir `hf_...` token girerse ZeroGPU isteklerine `Authorization: Bearer` eklenerek anonim IP kotası yerine daha yüksek ücretsiz kota kullanılır.
- **Donanım Notu:** Kullanıcının ekran kartı `NVIDIA GeForce GT 740 (4 GB VRAM)` olduğu için büyük yerel difüzyon modelleri çalıştırılamaz; bulut API + hafif CPU `ffmpeg` hareket motoru doğru mimaridir.
- **Kayıtlı Anahtar Durumu:** Kullanıcının Windows `keyring` kasasında Google Gemini anahtarı kayıtlıdır (ücretsiz katman; görsel/video üretim için AI Studio'da faturalandırma gerekir). *Ham anahtar hiçbir yerde yazılı değildir.*

---

## 5. Yerel Ortam ve Komutlar (Windows / PowerShell 5.1)

- `.ps1` scriptleri engelli olduğundan **venv aktivasyonu yapma**; her zaman `.\venv\Scripts\python.exe` kullan.
- PowerShell 5.1 `&&` / `||` desteklemez; `;` kullan.
- **Uygulamayı Başlat:**
  ```powershell
  .\venv\Scripts\python.exe main.py
  ```
- **Sözdizimi Kontrolü:**
  ```powershell
  .\venv\Scripts\python.exe -m py_compile main.py vault.py generators.py media_server.py video_generators.py audio_engine.py youtube_studio.py
  ```
- **Bundled FFmpeg Doğrulama:**
  ```powershell
  .\venv\Scripts\python.exe -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
  ```
- **GitHub Push Notu:** Düz `git push` Windows Credential Manager penceresinde takılır. Push istenirse GitHub eklentisinin `gh.cmd` Git Data REST API'sini (`/git/blobs` → `/git/trees` → `/git/commits` → `PATCH /git/refs/heads/main`, Python `subprocess` `--input -` ile) kullan; `gh` ve `git` komutlarını aynı satırda zincirleme ve `gh auth setup-git` çalıştırma.

---

## 6. Çözülmüş Kritik Hatalar & Püf Noktalar

1. **ZeroGPU `event: error` / `data: null`:** Anonim IP arka arkaya birkaç video üretince ZeroGPU kota doldurur ve `data: null` döner → `video_generators.py` artık bunu `RateLimitError(..., code="HF_ZEROGPU_LIMIT")` olarak sınıflandırıp UI'da açıklayıcı `ZEROGPU` kartı gösterir.
2. **Cloudflare `FLUX.2 Klein 4B` Hata `3030`:** Güvenlik filtresi portrelerde/kısa promptlarda yanlış pozitif verebilir → Worker `422` + `CF_3030` döner, kotadan düşmez, arayüz anlaşılır mesaj gösterir.
3. **Pollinations Türkçe prompt hatası & HTTP `402`:** `"araba"` → `"Arab"` olarak algılanıyordu → otomatik TR→EN çeviri eklendi; `402` (45 sn limit) canlı sayaçla gösteriliyor.
4. **Gemini `imagen-3.0-generate-002` `404`:** Kaldırılan model yerine `gemini-3.1-flash-image` / `gemini-3.1-flash-lite-image` (`generateContent`) kullanılıyor.
5. **Windows CMD penceresi parlaması:** Tüm `ffmpeg` `subprocess` çağrılarında `creationflags=subprocess.CREATE_NO_WINDOW` kullanılıyor.
6. **Windows `WinError 32` (silinen MP4 kilitli):** JS'de `resetVideoElement(el)` ile `pause(); removeAttribute('src'); load();` çağrısı ve `media_server.py`'de `with open(...)` + `Connection: close` ile çözüldü.
7. **Cloudflare `/enhance` HTTP `502`:** `gemma-4-26b-a4b-it` yerine `@cf/meta/llama-3.3-70b-instruct-fp8-fast` ile çözüldü.

8. **2027-01-01 — 12 Video Modülü Düzeltmesi Tamamlandı:**
   - **YouTube Gemini 404:** `gemini-2.5-flash` yerine `gemini-3.5-flash-lite` → `gemini-3.5-flash` → `gemini-2.5-flash-lite` yedek zinciri + `thought` parçalarını filtreleme.
   - **Video Uzatma (`extend`) ses kaybı:** `_concat_videos_seamless` ses akışlarını algılayıp koruyor (sessiz+sesli kombinasyonlarda `anullsrc` ekler).
   - **Ses miksi (`mix_audio_into_video`):** Kaynak sesi (`preserve_source_audio=True`) duck ederek koruyor, anlatım videodan uzunsa `tpad` ile son kareyi uzatıp kesilmeyi önlüyor; başarısız ses miksinde yetim MP4/thumb siliniyor.
   - **ZeroGPU yedekleme & hata kartı:** `hf_wan_free` primary hatasında 17 parametreli `r3gm` yedek Space'i deniyor; video hata kartında tek tık `Çevrimdışı Hareket Motoru`, `LTX-Video`, `Kling AI` ve `Ayarlar` geçiş butonları var.
   - **YouTube prompt/zincir/ses tutarlılığı:** Çift stil/karakter öneki kaldırıldı; `idx > 0` için Sahne Zinciri (`prev_last_frame`) Karakter Kilidini ezmeden öncelikli kullanılıyor; `_finalize_scene_clip` motorun kendi AI sesini koruyor/seslendirmeyle miksliyor.
   - **`.mov` & `upload_video` & güvenlik:** `main.py` `VIDEO_EXTENSIONS` içine `.mov` eklendi, `upload_video` gerçek `width`/`height`/`duration`/`has_audio`/`model="upload"` döndürüyor; `characters.save_character(video_path)` ve YouTube `image_path` `./outputs/` sınır kontrolüne alındı.
   - **Diğer motor & arayüz düzeltmeleri:** `fal_kling_video` `effective_start_img` (Karakter Kilidi) kullanıyor; `hf_wan_free` `v2v` `9:16` artık `512×768`; `generate_audio=False` sesli modellerde sesi gerçekten şeritliyor; video silinince `btn-vid-save-char` kapanıyor; `kling_direct`/`upload`/ses/ortam EN çevirileri ve YouTube kalite grid düzeni düzeltildi.

9. **2027-01-01 — Aracı Servislerin Kaldırılması & Doğrudan En Güncel Modellere Geçiş:**
   - **Kaldırılan aracı sağlayıcılar:** `fal`, `replicate`, `runway` (`vault.py`, `generators.py`, `video_generators.py`, `ui/index.html` içinden tamamen temizlendi; `0` kalıntı).
   - **Korunan ücretsiz motorlar:** Fotoğrafta `cloudflare_flux` + `pollinations`; videoda `hf_ltx_free`, `hf_ltx23_free`, `hf_wan_free` (yedek `r3gm` dahil) ve `local_motion` hiç değiştirilmedi.
   - **Yükseltilen doğrudan resmi modeller:**
     - Fotoğraf (`7` motor): `gemini-nano-banana-3` (`v1beta/interactions`, hard-mask `image_metadata`), `gemini-nano-banana-2.1`, `gpt-image-2.6-sunburst` (`gpt-image-1` 404 yedeğiyle), `gpt-image-2.6-flare`, `hf_flux`.
     - Video (`9` motor): `gemini-omni-1.2-flash` (`timeout=600`), `sora-2-pro` (HD `1920×1080`, `16s`, otomatik boyutlandırılmış `input_reference`), `sora-2`, `kling-v3` (`mode="pro"`, `sound="on"/"off"`), `kling-v2-6`.
     - YouTube Storyboard: `gemini-helium` → `gemini-3.5-flash-lite` → `gemini-3.5-flash` ve `gpt-4.1-mini` → `gpt-4o-mini` (tüm `gemini-2.5-*` kaldırıldı).
   - **Yeni hata kartı:** `BALANCE_EXHAUSTED` (bakiye/kredi bitimini geçersiz anahtardan ayırır, tek tık Çevrimdışı Hareket / Ayarlar butonu sunar).
   - **Doğrulama:** **13 / 13** kontrol geçti (`py_compile`, 5 sağlayıcı, 7 fotoğraf modeli, 9 video modeli, `0` aracı/eski kalıntı, tüm mock payload'lar, `299 / 299` TR/EN i18n).

10. **2027-01-01 — Canlı ve Dokunsal Arayüz Yükseltmesi:**
   - **Sürükle-bırak köprüsü (`main.py`):** `import_dropped_image` (≤25 MB) ve `import_dropped_video` (≤35 MB, `.mp4/.webm/.mov`, otomatik thumbnail + `probe_media_info`) eklendi.
   - **Canlı geri bildirim & hareket (`ui/index.html`):** Kayan `#dock-indicator`, üst barda canlı sinyal ekolayzırı (`#header-live-pill`) ve tıklanabilir `X/5 API` sayacı (`#header-keys-pill`), fareyi takip eden noktalı tuval spotlight'ı, aktif render'da parlayan vizör köşeleri, 3 aşamalı render monitörü + 12 çubuklu ekolayzır (YouTube'da gerçek `%` ilerleme).
   - **Verimlilik & düzen:** Canlı spec özet şeritleri (`#photo-spec-strip`, `#vid-spec-strip`), prompt karakter sayaçları, `Ctrl+↵` / `Alt+1..6` / `Space` / `L` kısayolları, açılır-kapanır akordeonlar (Platform, Stil, Karakter Kilidi, Ses), video sürüm geçmişi şeridi (`#vid-history-bar`), Galeri video kartlarında güvenli (`cleanupGalleryHoverVideos`) hover canlı önizleme.
   - **Doğrulama:** **9 / 9** kontrol geçti (`py_compile`, drop köprüsü, `233` DOM ID, `32` `StudioAPI` metodu, **`327 / 327`** TR/EN i18n, `9 / 9` `TOUR_STEPS`).

---

## 7. Git Geçmişi (Öne Çıkan Son Commit'ler)

- `e57b5bd` — `feat: add 3 cloud video engines (15 total), Character Lock visual consistency, Pollinations video fallback fix, and interactive tutorial`
- `c7bb4df` — `feat: add 6 BYOK video engines (12 total), AI voiceover/ambient audio engine, and YouTube long-form multi-scene studio`
- `aba4664` — `feat: add video editing (v2v), video extension (extend), and handoff notebook`
- `c3edcc9` — `feat: add Video Studio module (MOD-02) with 2 free keyless AI engines, offline motion studio, Gemini Omni & Fal.ai`
- `a5d6ece` — `feat: add structured bilingual error cards with codes and clear explanations, stop burning quota on 3030`
- `f7440e1` — `feat: add Undo button, edit history filmstrip, hold-to-compare, and tighter regional mask preservation`
- `cea6458` — `feat: elevate tactile studio UI with color swatches, ratio icons, studio spotlight, quick prompts, and live toasts`
- `ea0b496` — `feat: add full TR/EN language switcher across UI, settings, and startup modal`
- `33c2431` — `chore: raise Cloudflare free daily limit from 10 to 30 images`
- `b0979d6` — `feat: add local photo upload and non-destructive exposure/color adjustments`
- `4cebcbb` — `feat: add social media platform presets (Instagram, YouTube, Phone, X) and creator styles`
- `c12a6f7` — *(GitHub'daki son senkron commit)* `docs: update README with Cloudflare FLUX.2 editing, styles, enhancer, and 1080p`
- *(Sonraki commit: 6 yeni BYOK video motoru + `audio_engine.py` + `youtube_studio.py` + güncel handoff notu)*

---

## 8. Doğrulama Durumu (2027-01-01 — Pro Upgrade Suite Sonrası)

- **Pro Upgrade Suite Eklendi (`.exe` paketleme ile `MOD-03`/`MOD-04` hariç):**
  - `usage_tracker.py` — Cloudflare günlük 10.000 Neurons UTC sayacı, üst bar `CF X/10K` göstergesi, Ayarlar kota/BYOK USD maliyet paneli ve `Sayacı Sıfırla`.
  - `projects_store.py` — YouTube & Timeline proje kaydet/aç/sil + yerleşik/favori `★ Şablon` prompt kütüphanesi (`./outputs/.projects/`, Galeri'den gizli).
  - `photo_tools.py` — `4×` varyasyon ızgarası, tek tık Arka Plan Silme (`not-lain`/`bria-1.4` AI RMBG + çevrimdışı RGBA akıllı kenar silici), `2×`/`4×` Studio & AI Enhance HD/4K yükseltme, Outpainting (Genişletme) ve Poz/Kompozisyon Kilidi kenar haritası.
  - `timeline_studio.py` — Çok kanallı FFmpeg video kurgu (`cut/fade/dissolve/wipeleft/wiperight/slideleft/smoothup/zoomin` `xfade`, kırpma, hız `0.5×–2×`, `#FF4F00` ses dalga formu, `V1/A1/A2` miks, zamanlı `T1` UTF-8 altyazılar).
  - `video_tools.py` — Yerel `1080p`/`2K`/`4K UHD` & `60fps` video yükseltme (`hqdn3d` + `lanczos` + `cas`) + AI Dudak Senkronu (`LatentSync` Space + yerel sesli portre yedeği).
  - `ui/pro_studio.js` + `ui/index.html` + ücretsiz HuggingFace token rehberi (`dyn.hfHint`) + `#welcome-modal` Ortak Havuz uyarısı.
- **Otomatik `unittest` (`tests/test_studio01.py`): `9 / 9 OK (23.064s)`** (`py_compile` 14 modül, usage tracker, projects/prompts + path traversal, offline RMBG/2× upscale/pose map, FFmpeg `dissolve` timeline + Türkçe altyazı + waveform PNG, 1080p video upscale, `LocalMediaServer` MP3 Range 206, Audio Studio `local_music` / `local_sfx` / `enhance_audio` / `edge_tts` hız+ton / kitaplık, TR/EN i18n parity + `index.html` / `pro_studio.js` / `audio_studio.js` `StudioAPI` çağrıları + tüm DOM ID'leri + JS parantez dengesi).

11. **2027-01-01 — Tam Kapsamlı Ses & Müzik Stüdyosu (`MOD-02B`) Tamamlandı:**
    - `media_server.py`: `.mp3`, `.wav`, `.ogg`, `.m4a`, `.aac`, `.flac` MIME türleri eklendi (Range `206` akış aktif).
    - `cloudflare-worker/worker.js`: `POST /tts` (`@cf/deepgram/aura-1`, 12 konuşmacı, parçalı base64) ve `POST /transcribe` (`@cf/openai/whisper-large-v3-turbo`, metin + VTT + segments) eklendi ve canlı `studio01-free-proxy` sürümüne yüklendi. Canlı smoke testi geçti (`14,263 byte` MP3 → `"Hello from Studio Zero One Audio Engine."` + `WEBVTT`).
    - `audio_engine.py`: 10 ücretsiz neural ses (2 TR + 4 Çok Dilli TR/EN + 4 EN), `rate`/`pitch` desteği, 6 ortam yatağı (`warm_piano_pad`, `cyber_synth` eklendi) ve `gpt-4o-mini-tts` (`tts-1` yedekli).
    - `audio_studio.py` + `ui/audio_studio.js` + `ui/index.html` + `ui/pro_studio.js`: 4 modlu sakin mat `#tab-audio` (`Seslendirme`, `Müzik`, `SFX / Foley`, `Temizle & Whisper`), `Alt+3` dock sekmesi, `#EA5A1C` dalga formu, `./outputs/audio/` kitaplığı ve tek tık `→ Video Müziği`, `→ Timeline A2`, `→ Dudak Senkron`, `→ Timeline Altyazı` aktarımları.
    - **FFmpeg Düzeltmesi:** `aevalsrc` içindeki `mod(...)`, `pow(...)` ve `gte(...)` virgülleri `\,` olarak kaçışlandı; tüm 6 ortam ve 8 SFX sentez testi geçti.

12. **2027-01-01 — Bağımsız Kurgu / Timeline Stüdyosu (`MOD-02T`) & Sürükle-Bırak Havuzu:**
    - `main.py`: Hızlı video-only `StudioAPI.list_videos()` köprü metodu eklendi (gerçek `duration`, `width`, `height`, `video_url`, `thumb_data_url`).
    - `ui/index.html`: `Kurgu / Timeline` modu `#vid-mode-group` içinden çıkarılıp Video panelinde ayrı `▦ Kurgu / Timeline Stüdyosunu Aç →` butonu (klip sayacı rozetiyle) ve alt dock'ta bağımsız **`Kurgu` (`Alt+3`)** sekmesi (`#tab-timeline`) olarak taşındı; Galeri lightbox'ına video için **`+ Kurgu`** butonu eklendi.
    - `ui/pro_studio.js`: Sol panelde sürüklenebilir **Üretilen Videolar Medya Havuzu** (`+` ekle / tıkla önizle / sürükle-bırak), V1 klip kartları arası sürükleyerek sıra değiştirme, bilgisayardan MP4/WEBM/MOV sürükle-bırak katmanı, bağımsız önizleme monitörü ve `render_timeline` ilerleme çubuğu eklendi.

13. **2027-01-01 — Kurgu (Timeline) Ses Düzenleme, Ses Hızı & Çoklu `A-TRACK` Ses Kanalları:**
    - `timeline_studio.py`: `AUDIO_EXTS` içine `.flac` eklendi; `render_timeline(..., audio_tracks=...)` ile 12 adede kadar bağımsız ses parçası (`atrim`, `atempo` `0.5×–2.0×`, `aloop`, `afade` giriş/çıkış, `volume`, `adelay=ms|ms` zaman konumu, `muted`), A1/A2 hız ayarları (`voice_speed`, `music_speed`) ve `-14 LUFS` `master_loudnorm` eklendi.
    - `main.py`: `StudioAPI.import_dropped_audio()` (≤25 MB, `.mp3/.wav/.m4a/.ogg/.aac/.flac`) ve `render_timeline(audio_tracks=...)` köprüsü eklendi.
    - `ui/index.html` + `ui/pro_studio.js`: Sol havuzda `Videolar | Sesler` sekmeleri (`list_audio_library` sürükle-bırak), V1 klip kartlarında ses% & `M` sessiz tuşu, `A1`/`A2` hız kaydırıcıları, `-14 LUFS` onay kutusu, `A-TRACK` ses şeridi (gerçek `playbackRate` hızlı önizleme, kırpma, konum, hız, ses, fade in/out, döngü, sessiz) ve bilgisayardan ses sürükle-bırak desteği eklendi. `setTimelineMusic` çift miksi önlemek için doğrudan `A-TRACK` listesine ekliyor.

14. **2027-01-01 — Prometheus Marka Geçişi & Gemini Video 429 Metin Düzeltmesi:**
    - `main.py`, `ui/index.html`, `ui/audio_studio.js`, `README.md`: Görünen uygulama adı, pencere başlığı, üst bar, açılış modalı ve ses rozetleri **`Prometheus`** olarak güncellendi. Kayıtlı API anahtarlarını, kullanıcı ayarlarını ve canlı proxy'yi korumak için Windows Keyring servis adı (`STUDIO-01`), `localStorage` anahtarları (`studio01_*`) ve Cloudflare Worker URL'si (`studio01-free-proxy`) değiştirilmedi.
    - `ui/index.html`: `explainError(rawMsg, errorCode, context)` güncellendi; Video sekmesinde Gemini `429` hatası artık *"görsel üretim kotası / Cloudflare"* yerine ***"video üretim kotası (Gemini Omni 1.2 Flash) / LTX-Video, LTX-2.3, Wan 2.2 veya Çevrimdışı Hareket Motoru"*** mesajını gösteriyor.

15. **2027-01-01 — Ses Stüdyosu Evrensel Hız, Süre, Şiddet, Dinamik & Fade Kontrolleri:**
    - `audio_engine.py`: `_openai_tts_fallback(..., speed=1.0)` eklendi (OpenAI `gpt-4o-mini-tts` & `tts-1` doğal `speed` desteği).
    - `audio_studio.py` + `main.py` + `ui/index.html` + `ui/audio_studio.js`: `_build_atempo_filters`, `_parse_pitch_hz`, `_shape_audio_output` ve `_shape_video_audio_inplace` eklendi. Tüm TTS motorlarında konuşma hızı (`0.50×–2.00×` + 5 preset), `-15Hz..+15Hz` ton ve `Oto / 1–120s` hedef süre sığdırma; Müzikte `3–180s` ve SFX'te `0.5–30s` özel süre (yerel SFX `4s/5s/12s` kırpmaları kaldırıldı, `ui_click` `apad`/`atrim` ile süreye oturtuldu); ortak `10–200%` (dB göstergeli + `alimiter`) ses şiddeti, `Yumuşak / Dengeli / Güçlü` dinamik ve `0.0–3.0s` giriş/çıkış yumuşatma eklendi.

16. **2027-01-01 — 4 Adımlı İnteraktif Cloudflare Kişisel Kota Kurulum Sihirbazı:**
    - `generators.py`: `extract_cloudflare_account_id()` (32 karakter hex / tam panel URL'si ayıklama) ve `verify_cloudflare_direct_credentials()` (token verify + `0-Neuron` `/ai/models/search?per_page=1` Workers AI izin kontrolü) eklendi; `test_provider_connection("cloudflare")` doğrudan modda bu fonksiyonu kullanıyor.
    - `main.py`: `_get_cloudflare_mode()` (`get_status()` içinde `cloudflare_mode` & `cloudflare_personal`), güvenilir HTTPS alan adı listeli `open_external_url()` ve `connect_cloudflare_wizard()` köprüleri eklendi.
    - `ui/cf_wizard.js` + `ui/index.html` + `ui/pro_studio.js`: 1–50 kullanıcı ortak havuz simülatörlü 4 adımlı `#cf-wizard-modal`, başlık altı kapatılabilir `#shared-pool-banner`, açılış `#welcome-modal` CTA, Ayarlar `#cf-wizard-settings-card` + Cloudflare kart linki, `CF ORTAK` / `CF KİŞİSEL` üst bar göstergesi ve fotoğraf `CF_NEURONS_LIMIT` / `HTTP_429` hata kartı butonu eklendi (`572 / 572` tekil DOM ID, **`12 / 12`** test geçti).
17. **2027-01-02 — Modüler 4'lü Geliştirme Paketi (Abonelik Hariç):**
    - **1. Tek Sahne Yeniden Üretimi (`youtube_session.py`, `ui/youtube_scenes.js`):** `./outputs/.projects/yt_sessions/<session_id>/` altında kalıcı versiyonlu sahne önbelleği (`s00_v1_final.mp4`, `manifest.json`), `youtube_studio.py` refaktörü (~150 satır küçüldü), `StudioAPI` (`get_youtube_session`, `rerender_youtube_scene`, `reassemble_youtube_session`), sahne kartı `v1/v2` + `▶` önizleme + `↻ Yenile`, **`⚡ Hızlı Birleştir`**, **`▦ Kurguya Gönder`** ve Timeline içinden tek sahne AI yenileme bağlantısı.
    - **2. Günlük 10 Fotoğraf Limiti (`cloudflare-worker/worker.js`, `wrangler.toml`, `usage_tracker.py`, `generators.py`, `photo_tools.py`, `ui/pro_studio.js`, `ui/cf_wizard.js`):** Canlı Worker `DAILY_LIMIT = "10"` (`compatibility_date = "2026-01-01"`, observability logs+traces) güncellendi (`/health` → `"daily_limit": 10, "limit_mode": "per_ip_images"`). Yerel sayaç ve `4×` batch tavanı eklendi, `CF_DAILY_LIMIT` hata kartı + üst bar `ÜCRETSİZ X/10` rozeti güncellendi (kişisel Cloudflare hesabı bağlıysa `~57/gün` 10.000 Neurons modu korunur).
    - **3. Açılış Kalite Uyarısı (`ui/index.html`):** `#welcome-modal` en üstüne belirgin `ÖNEMLİ` uyarısı (`notice.qualityTitle` / `notice.qualityBadge` / `notice.qualityDesc`, TR/EN) eklendi ve `WELCOME_KEY` `'studio01_welcome_dismissed_v2'` olarak güncellendi.
    - **4. Modüler CapCut Düzeyinde Kurgu & Ses Stüdyosu (`timeline_fx.py`, `timeline_studio.py`, `ui/timeline_capcut.css`, `ui/timeline_inspector.js`, `ui/timeline_capcut.js`):** 14 `xfade` geçiş, 9 renk filtresi, pozlama/kontrast/doygunluk/sıcaklık/keskinlik/blur/vinyet, zoom/pan/döndürme/çevirme, hız `0.25×–4.0×`, süre korumalı Pitch (`-12..+12` st), gürültü azaltma (`afftdn`), ses netleştirme (`acompressor`), 3 bant EQ, reverb (`room/hall/echo`), stereo pan, müzik ducking, 4 altyazı stili (`studio_bar/bold_outline/neon_accent/minimal`) + canlı önizleme, playhead cetveli, **`✂ Böl`**, **`⧉ Kopyala`**, **`♪ Sesi Ayır`**, **`↶/↷` Geri/İleri Al (`Ctrl+Z`/`Y`, `Space`, `Ctrl+B`)** ve zoom.
    - **Doğrulama:** `py_compile` (16 modül OK) · `tests/test_studio01.py` **`15 / 15 OK`** (107.8s). *GitHub'a henüz push edilmedi; abonelik planı (#5) uygulanmadı.*
    - **3D & Oyun Kaldırıldı:** `MOD-03 // 3D` (`#tab-3d`) ve `MOD-04 // OYUN` (`#tab-game`) placeholder sekmeleri, alt dock butonları, `.blueprint-grid` CSS ve ilgili i18n anahtarları kaldırıldı; dock 6 aktif sekme (`Fotoğraf`, `Video`, `Kurgu`, `Ses`, `Galeri`, `Ayarlar`, `Alt+1..6`) olarak güncellendi.
    - **Esnek Timeline Yerleşimi, Doğrudan Sürükle/Boyutlandır & Kesintisiz Bölünmüş Oynatma (`ui/timeline_layout.css`, `ui/timeline_layout.js`, `ui/timeline_direct.js`, `ui/timeline_capcut.js`):** Sürüklenebilir splitter'lar (`#tl-split-left`, `#tl-split-inspector`, `#tl-split-board`), panel konumlandırma (`Sol`/`Sağ`/`Üst`/`Alt`/`Yüzer`/`Gizle`) + köşeden boyutlandırılabilir yüzer pencereler, `⊞ Yerleşim` şablonları (`Varsayılan`, `Büyük Ekran`, `Geniş Kurgu`, `Odak Modu`, `localStorage` kalıcı). Orantılı `V1/T1/A+` kanal tuvali üzerinde gövde sürükleyerek taşıma/sıralama ve sol/sağ kenar tutamaçlarıyla süre kırpma/büyütme (manyetik snap + canlı tooltip + `Kartlar` detay toggle). Ayrıca **`✂ Böl`** sonrası aynı kaynaktan gelen bitişik kliplerde `<video src>` sıfırlamadan kesintisiz geçiş + sonraki farklı video için arka plan preload + decoder saatine kilitli playhead eklendi.
    - **Modüler Kurgu Klavye Kısayolları & Ses Silme Düzeltmeleri (`ui/timeline_shortcuts.js`, `audio_studio.py`, `ui/audio_studio.js`, `ui/pro_studio.js`, `ui/timeline_capcut.js`, `ui/timeline_inspector.js`, `ui/timeline_direct.js`):** Türkçe Q/US güvenli `ev.code` kısayol yöneticisi (`Space/K`, `J/L`, `←/→`, `Shift+←/→`, `[/]`, `↑/↓`, `Home/End`, `S/Ctrl+B`, `Del`, `I/O`, `Ctrl+D`, `E`, `M`, `C`, `Tab`, `+/-`, `Ctrl+0`, `1–4`, `F`, `H`, `Ctrl+Enter`, `?`, `Esc`) ve `⌨ Kısayollar` referans penceresi; Fotoğraf `Ctrl+Z` sızıntı düzeltmesi. Ses silmede Windows dosya kilidi retry döngüsü, `<audio>` handle bırakma + hata bildirimi, `renderTimelineAudioTracks()` boş liste erken dönüş (hayalet ses bloğu) düzeltmesi, Denetçi + doğrudan kanal üzerinde `×` silme butonları eklendi.
    - **Yeni Nesil Modüler Video Motorları (`video_providers.py`, `video_generators.py`, `generators.py`, `vault.py`, `usage_tracker.py`, `main.py`, `ui/index.html`):** Eski LTX-Video / LTX-2.3 girişleri yeni **`LTX-2.5 Audio`** (`Lightricks/LTX-2.5`), **`HunyuanVideo 1.5`** (`multimodalart/Hunyuan-Video-1-5`), **`MiniMax H3`** (`multimodalart/minimax-h3`, 2 kare geçişli) ve geliştirilmiş **`Wan 2.2 First-Last Frame`** (`multimodalart/wan-2-2-first-last-frame`) motorlarıyla yenilendi; Gradio v5 JSON `ZeroGPU quota exceeded` hataları temiz ayrıştırılıyor. Ayrıca tek `sk_` anahtarla çalışan **Pollinations.ai** ekonomik video ağ geçidi (`pol_wan22_fast` $0.01/sn, `pol_happywan`, `pol_ltx25_fast`, `pol_seedance_fast`, `pol_veo31_fast`) ve Ayarlar kartı (`/account/key` + Pollen bakiye kontrolü) eklendi.
    - **Ayrılmış Ses Canlı Mikseri, Fotoğraf Klipleri & Özel Boyutlandırma (`ui/timeline_audio_mix.js`, `ui/timeline_photos.js`, `timeline_fx.py`, `timeline_studio.py`, `main.py`, `ui/timeline_inspector.js`, `ui/timeline_capcut.js`, `ui/timeline_direct.js`, `ui/pro_studio.js`, `ui/audio_studio.js`, `ui/timeline_layout.css`):** `♪ Sesi Ayır` sonrası sessizlik sorunu `<video>`/`<audio>` canlı çoklu kanal mikseriyle (Timeline oynatma + yerel `<video>` play/pause senkronu, fade in/out, hız, sessiz kaynak atlama koruması) giderildi. Sol havuza **`Fotoğraflar`** sekmesi (`list_images`, aktif fotoğraf, yükle/sürükle-bırak), V1'de fotoğraf süre/Ken Burns (`zoom_in`, `zoom_out`, `pan_left`, `pan_right`), Fotoğraf Stüdyosu düzenleme köprüsü ve hem video hem fotoğraf için **Doldur/Sığdır/Özel boyut (`scale_x`/`scale_y` %10–300, oran kilidi, hızlı presetler, konum X/Y, opaklık ve çerçeve arka plan rengi)** canlı önizleme ve FFmpeg render desteği eklendi.
- **Git geçmişindeki son yerel commit:** `237b12e` (`feat: modular single-scene YouTube regeneration, 10/day Cloudflare free limit, startup quality notice, CapCut-grade timeline editor, and remove 3D/Game placeholders`). **Bu commit sonrasındaki tüm modüller yereldir; henüz GitHub'a push edilmedi.**
- **2027-01-02 — Güncel Yerel Değişiklikler (Push Edilmedi):**
    - **Bildirim & 10/gün Limit Metin Temizliği (`ui/index.html`, `generators.py`, `video_generators.py`):** Tüm eski `10.000 Neurons/gün` ortak havuz mesajları ve eski `LTX-Video / LTX-2.3` metinleri temizlendi. `explainError()` artık `CF_DAILY_LIMIT` (`10/10 LİMİT`), Cloudflare dışı video `429` (`VIDEO KOTA`), ortak havuz (`ORTAK KOTA` → kişisel 10.000 Neurons geçiş sihirbazı önerisi) ve kişisel Cloudflare (`KİŞİSEL KOTA` 10.000 Neurons/gün) durumlarını ayrı kartlarda gösteriyor; üst bar (`ÜCRETSİZ 0/10`, `0/6 API`), Ayarlar kota kartı, `video.emptyDesc`, `notice.vid*`, `tour.s6Body` ve backend hata metinleri güncellendi (`test_ui_contracts_and_i18n`, `test_cloudflare_daily_10_photo_limit`, `test_new_video_providers_and_pollinations_key` → **3 / 3 OK**).
    - **Kurgu Efekti & Geçiş Stüdyosu (`timeline_effects_catalog.py`, `timeline_fx.py`, `timeline_studio.py`, `ui/timeline_effects.js`, `ui/timeline_direct.js`, `ui/timeline_inspector.js`, `ui/timeline_capcut.js`, `ui/timeline_layout.css`, `ui/pro_studio.js`, `ui/timeline_photos.js`, `ui/index.html`):**
      - **34 FFmpeg `xfade` geçişi** (5 kategori: `basic`, `slide`, `wipe`, `camera`, `creative` — `Video ↔ Fotoğraf`, `Video ↔ Video`, `Fotoğraf ↔ Fotoğraf` tüm birleşimlerde çalışır, süre `0.15–2.0s`).
      - **16 FFmpeg görsel klip efekti** (4 kategori: `cinema`, `glitch`, `motion`, `stylize` — `letterbox`, `film_grain`, `sepia_old`, `dream_glow`, `soft_vignette`, `rgb_split`, `vhs_retro`, `pixel_art`, `camera_shake`, `flash_pulse`, `beat_pulse`, `breath_vignette`, `cyber_neon`, `sketch_edge`, `negative`, `thermal`). Fotoğraf kliplerinde Ken Burns (`zoom_in/out`, `pan_left/right`) sonrası uygulanarak tüm karelerde canlı animasyon sağlar.
      - Sol panelde **`Geçişler`** ve **`Efektler`** sekmeleri (`Tüm Aralara`, `Tümü`, `Sil`, yoğunluk/süre kaydırıcıları, sürükle-bırak).
      - Zaman çizelgesinde (`V1`) bitişik klip/fotoğraf aralarında tıklanabilir/sürüklenebilir **`.tl-joint-pill`** eklem rozetleri (tooltip'te `Video → Fotoğraf` türü + geçiş adı/süresi), efektli kliplerde **`FX`** rozeti, Denetçi'de **`Efekt`** sekmesi + **`Geçiş Efekti`** modu (`▶ Önizle`, `Tüm Aralara`), ve monitörde canlı **`#tl-trans-out`** + **`#tl-fx-overlay`** geçiş/efekt önizlemesi (`captureOutgoing()` dikiş karesi yakalama).
      - **Doğrulama (`tests/test_studio01.py`, toplam 18 test metodu):** `py_compile` (5 modül OK) + `test_ui_contracts_and_i18n` (12 JS dosyası + TR/EN eşitliği OK), `test_timeline_capcut_fx_and_dsp`, `test_timeline_photo_clips_custom_sizing_and_extracted_audio`, `test_timeline_effects_catalog_and_video_photo_transitions` (13 filtre + uçtan uca `Video[rgb_split] → circleopen → Fotoğraf[zoom_in+vhs_retro] → hblur → Video[letterbox]` render) → **`4 / 4 OK` (44.916s)**.
- **Canlı Cloudflare Worker (`studio01-free-proxy.yagizbek-ai.workers.dev/health`):** `daily_limit: 10`, `enhance_limit: null`, `daily_neurons_limit: 10000`, `limit_mode: "per_ip_images"`.

---

## 9. Yeni Sohbete Geçiş İçin Kopyala-Yapıştır Başlangıç Komutu

Yeni bir sohbet açtığında şu mesajı yapıştırman yeterli:

> `c:\Users\umity\OneDrive\Desktop\AI-Studio\docs\STUDIO-01_HANDOFF.md` dosyasını oku. Prometheus (STUDIO-01) projemize kaldığımız yerden devam edeceğiz. Önce bu dosyadaki tasarım kurallarını, mimariyi ve mevcut durumu özetle; ardından sıradaki isteğime geçelim. (GitHub'a yalnızca ben istediğimde push et.)

---

## 10. Önerilen Sıradaki Geliştirmeler (Backlog)

1. Yerel biriken tüm geliştirme dosyalarının (yeni video motorları, canlı ses mikseri, fotoğraf klipleri/özel boyutlandırma, bildirim temizliği ve Kurgu Efekti/Geçiş Stüdyosu) kullanıcı onayıyla **GitHub'a senkronize edilmesi**.
2. YouTube Studio için **SRT/VTT altyazı dışa aktarma** ve sahne başına farklı görsel motoru seçimi.
3. Kurgu geçiş ve efektleri için favori / özel ayar önayarı (preset) kaydetme ve klip kopyala-yapıştır (efekt dahil).
4. `timeline_audio_mix.js` / `timeline_effects.js` için canlı tarayıcı görsel testi (`main.py` açılışıyla kullanıcı kontrolü).
