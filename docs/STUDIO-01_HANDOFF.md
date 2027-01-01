# STUDIO-01 — Tam Proje Devir Notu (Handoff Notebook)

> Bu dosya, proje bağlamı dolduğunda yeni bir sohbette **kaldığın yerden birebir aynı detayla** devam edebilmek için hazırlanmış harici teknik hafızadır. **Hiçbir API anahtarı, token veya gizli veri içermez.**

- **Son Güncelleme:** 2027-01-01 (Türkiye saati ~18:15)
- **Çalışma Klasörü:** `c:\Users\umity\OneDrive\Desktop\Gamee` *(Windows açık klasör kilidi nedeniyle `AI Studio` olarak yeniden adlandırılamadı; klasör adı `Gamee` olarak kaldı.)*
- **İşletim Sistemi / Kabuk:** Windows · PowerShell 5.1 (`ExecutionPolicy` `.ps1` betiklerini engeller)
- **Toplam Kaynak Kod:** **12.760 fiziksel satır** (boş satırlar hariç **11.768 satır**; bu handoff dosyası hariç)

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
    - Alt ortada yüzen **Floating Dock**: `Fotoğraf`, `Video`, `3D`, `Oyun`, `Galeri`, `Ayarlar`.
    - Aktif üretim sekmeleri **%30 sol kontrol paneli / %70 sağ noktalı (dot-grid) tuval**.

---

## 2. Dosya Haritası ve Satır Sayıları

| Dosya | Fiziksel Satır | Boş Hariç | Görev |
| --- | ---: | ---: | --- |
| [main.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/main.py) | 621 | 545 | PyWebView giriş noktası ve `StudioAPI` JS köprüsü (karakter kasası, ses/müzik yükleme, YouTube storyboard/render/ilerleme dahil) |
| [vault.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/vault.py) | 179 | 153 | `keyring` şifreli API kasası (`.vault_secret.json` yedeğiyle), **8 sağlayıcı** (`kling` dahil), maskeli dönüş (`sk-••••1234`) |
| [generators.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/generators.py) | 1.651 | 1.505 | `MOD-01` fotoğraf üretim, düzenleme, maskeleme, pozlama/renk, stil/platform presetleri, çeviri, enhancer, saf stdlib Kling JWT (`build_kling_auth_token`), **8 sağlayıcı bağlantı testi** |
| [video_generators.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/video_generators.py) | 2.662 | 2.470 | `MOD-02` video üretim (`t2v`, `i2v`, `v2v`, `extend`, `youtube`), **16 motor** (3 anahtarsız AI + çevrimdışı Hareket Motoru + 12 BYOK, `kling_direct` dahil), Karakter Kilidi & sabit seed, `KEYFRAME_LIMIT` koruması, FFmpeg yardımcıları |
| [characters.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/characters.py) | 277 | 232 | `./outputs/.characters/` altında kalıcı Karakter Kilidi kasası (`save_character`, `list_characters`, `delete_character`, `build_consistency_prompt`, Galeri dışı) |
| [audio_engine.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/audio_engine.py) | 362 | 318 | Ücretsiz nöral seslendirme (`edge-tts`, 5 ses), OpenAI `tts-1` yedeği, 4 prosedürel FFmpeg ortam sesi, müzik yükleme ve AAC `192k` miks/mux |
| [youtube_studio.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/youtube_studio.py) | 820 | 747 | Uzun YouTube video stüdyosu (`30sn–5dk`): storyboard planlayıcı, sahne zinciri (`prev_last_frame`) + ortak seed + karakter tutarlılığı, Türkçe UTF-8 altyazı, senkron TTS, `ffmpeg concat` |
| [media_server.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/media_server.py) | 209 | 183 | Sadece `127.0.0.1` üzerinde rastgele token korumalı, HTTP `Range` (`206 Partial Content`) destekli MP4/görsel yayın sunucusu |
| [ui/index.html](file:///c:/Users/umity/OneDrive/Desktop/Gamee/ui/index.html) | 5.590 | 5.264 | Tailwind CSS CDN + Vanilla JS tek dosya arayüz, **295 / 295 TR/EN i18n anahtarı**, Karakter Kilidi modal/paneli, doğrudan Kling AI ayarı ve **9 adımlı interaktif rehber** (`? REHBER`) |
| [cloudflare-worker/worker.js](file:///c:/Users/umity/OneDrive/Desktop/Gamee/cloudflare-worker/worker.js) | 341 | 312 | Canlı Cloudflare Worker kaynak kodu (`/health`, `/generate`, `/edit`, `/enhance`) |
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
  - *Ücretsiz & Anahtarsız #1:* **Cloudflare Workers AI** (`FLUX.1 Schnell` `/generate` + `FLUX.2 Klein 4B` `/edit`, filigransız, günlük 30 görsel limiti). Ayrıca Ayarlar'dan kendi `ACCOUNT_ID:API_TOKEN` veya Proxy URL'si girilebilir.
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
  5. **`youtube` — YouTube / Uzun Video (`30sn–5 dk`)** ([youtube_studio.py](file:///c:/Users/umity/OneDrive/Desktop/Gamee/youtube_studio.py)):
     - Hedef süre (`30s / 1m / 2m / 3m / 5m`), `✦ Sahnelere Böl` (çok satırlı senaryo ayrıştırma → Gemini `gemini-2.5-flash` → OpenAI `gpt-4o-mini` → yerleşik TR/EN çok sahneli şablon).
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
- **TR / EN:** **295 / 295** tam anahtar eşitliği (`localStorage` `studio01_lang`).

### D. Yol Haritası (Taslak Sekmeler)
- `MOD-03 // 3D` — Henüz taslak (`Modül Hazırlanıyor`).
- `MOD-04 // OYUN` — Henüz taslak (`Modül Hazırlanıyor`).

---

## 4. Canlı Bulut Kaynakları (Gizli Anahtar İçermez)

- **GitHub Deposu:** `https://github.com/yagizbek-ai/Ai-Studio` *(hesap: `yagizbek-ai`)*
  - **Önemli:** GitHub en son `c12a6f7` commit'ine kadar eşitlendi; sonraki tüm yerel commit'ler (`4cebcbb` ve sonrası) **yalnızca yerelde** duruyor. Kullanıcı açıkça istemedikçe GitHub'a push edilmez.
- **Cloudflare Account ID:** `c3c57087216712c0ccdcfd35f0563084`
- **Canlı Cloudflare Worker Proxy:** `https://studio01-free-proxy.yagizbek-ai.workers.dev`
  - Binding: `AI`, `DAILY_LIMIT="30"` (hata `3030` veya başarısız üretimlerde kota düşmez!)
  - Uçlar: `GET /health`, `POST /generate`, `POST /edit`, `POST /enhance` (`@cf/meta/llama-3.3-70b-instruct-fp8-fast`)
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
- **GitHub Push Notu:** Düz `git push` Windows Credential Manager penceresinde takılır. Push istenirse GitHub eklentisinin `gh.cmd` REST API'sini kullan (`& "C:\Users\umity\.gemini\config\plugins\github\skills\github\scripts\gh.cmd" api -X PUT repos/yagizbek-ai/Ai-Studio/contents/...`); `gh auth setup-git` çalıştırma.

---

## 6. Çözülmüş Kritik Hatalar & Püf Noktalar

1. **ZeroGPU `event: error` / `data: null`:** Anonim IP arka arkaya birkaç video üretince ZeroGPU kota doldurur ve `data: null` döner → `video_generators.py` artık bunu `RateLimitError(..., code="HF_ZEROGPU_LIMIT")` olarak sınıflandırıp UI'da açıklayıcı `ZEROGPU` kartı gösterir.
2. **Cloudflare `FLUX.2 Klein 4B` Hata `3030`:** Güvenlik filtresi portrelerde/kısa promptlarda yanlış pozitif verebilir → Worker `422` + `CF_3030` döner, kotadan düşmez, arayüz anlaşılır mesaj gösterir.
3. **Pollinations Türkçe prompt hatası & HTTP `402`:** `"araba"` → `"Arab"` olarak algılanıyordu → otomatik TR→EN çeviri eklendi; `402` (45 sn limit) canlı sayaçla gösteriliyor.
4. **Gemini `imagen-3.0-generate-002` `404`:** Kaldırılan model yerine `gemini-3.1-flash-image` / `gemini-3.1-flash-lite-image` (`generateContent`) kullanılıyor.
5. **Windows CMD penceresi parlaması:** Tüm `ffmpeg` `subprocess` çağrılarında `creationflags=subprocess.CREATE_NO_WINDOW` kullanılıyor.
6. **Windows `WinError 32` (silinen MP4 kilitli):** JS'de `resetVideoElement(el)` ile `pause(); removeAttribute('src'); load();` çağrısı ve `media_server.py`'de `with open(...)` + `Connection: close` ile çözüldü.
7. **Cloudflare `/enhance` HTTP `502`:** `gemma-4-26b-a4b-it` yerine `@cf/meta/llama-3.3-70b-instruct-fp8-fast` ile çözüldü.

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

## 8. Doğrulama Durumu (2027-01-01)

- `py_compile` (8 Python modülü: `main`, `vault`, `generators`, `media_server`, `video_generators`, `audio_engine`, `youtube_studio`, `characters`) — **BAŞARILI**
- **Çevrimdışı / Mock Doğrulama (0 canlı API kotası tüketildi):**
  - `CATALOG_AND_VAULT_OK: providers=8 models=16`
  - `KLING_JWT_AND_SINGLE_KEY_OK`, `MOCK_KLING_DIRECT_T2V_I2V_OK`, `MOCK_KLING_BALANCE_OK`, `MOCK_KLING_CONN_TEST_OK`
  - `VIDEO_MODEL_COUNT_OK: 15`, `MOCK_HF_LTX23_OK`, `MOCK_REPLICATE_WAN_FAST_OK`, `MOCK_FAL_LTX_FAST_OK`
  - `KEYFRAME_LIMIT_AND_CHAR_FALLBACK_OK`
  - `CHARACTERS_ROUNDTRIP_AND_GALLERY_ISOLATION_OK`, `CHARACTER_FROM_LOCAL_VIDEO_OK`
  - `YOUTUBE_CONTINUITY_WIRING_OK` (ortak seed + `s00_last.jpg` / `s01_last.jpg` sahne zinciri)
  - `MISSING_DOM_IDS: []`, `TR_ONLY: []`, `EN_ONLY: []`, `MISSING_DATA_I18N: []`, **`I18N_KEY_COUNT: 295 / 295`**, **`TOUR_STEPS_OK: 9`**
  - `main.py` açılış duman testi: **BAŞARILI** (`PID 16372`)
- *(Önceki canlı testler korunuyor: `EDGE_TTS_LIVE_OK`, `YOUTUBE_3SCENE_OK`, `hf_ltx_free` 9,9 sn, `LocalMediaServer` `200`/`206`/`403`)*

---

## 9. Yeni Sohbete Geçiş İçin Kopyala-Yapıştır Başlangıç Komutu

Yeni bir sohbet açtığında şu mesajı yapıştırman yeterli:

> `c:\Users\umity\OneDrive\Desktop\Gamee\docs\STUDIO-01_HANDOFF.md` dosyasını oku. STUDIO-01 projemize kaldığımız yerden devam edeceğiz. Önce bu dosyadaki tasarım kurallarını, mimariyi ve mevcut durumu özetle; ardından sıradaki isteğime geçelim. (GitHub'a yalnızca ben istediğimde push et.)

---

## 10. Önerilen Sıradaki Geliştirmeler (Backlog)

1. ZeroGPU kotası dolduğunda **otomatik yedek Space geçişi** (`r3gm/wan2-2-fp8da-aoti-preview` / `dream2589632147/Dream-wan2-2-fp8da-aoti-preview-2`) + hata kartında tek tık **"Çevrimdışı Motoru Seç"** tuşu.
2. YouTube Studio için **AI görsel önbelleği / sahne başına farklı görsel motoru**, **tek sahne yeniden üretme (rerender)** ve **SRT altyazı dışa aktarma**.
3. Video geçmişi / **Düzenleme öncesi-sonrası kıyaslama** (Fotoğraf sekmesindeki `history-bar` mantığı).
4. Güncel tüm commit'lerin (`4cebcbb` → son commit) **GitHub'a senkronize edilmesi** (onay verilirse).
5. `MOD-03 // 3D` (tek görselden veya metinden GLB/OBJ) ve `MOD-04 // OYUN` (sprite sheet, tilemap, UI asset) sekmelerinin geliştirilmesi.
