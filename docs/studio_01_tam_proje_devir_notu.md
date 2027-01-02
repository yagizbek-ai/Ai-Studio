# STUDIO-01 — Tam Proje Devir Notu (Handoff Notebook)

> Bu dosya, proje bağlamı dolduğunda yeni bir sohbette **kaldığın yerden birebir aynı detayla** devam edebilmek için hazırlanmış harici teknik hafızadır. **Hiçbir API anahtarı, token veya gizli veri içermez.**

- **Son Güncelleme:** 2027-01-02 (Türkiye saati ~17:58 — Ücretsiz Kişisel Hesap Bağlama Merkezi, Bağlamsal Hatırlatıcılar & 3 Adımlı HF Kurulum Sihirbazı eklendi)
- **Çalışma Klasörü:** `c:\Users\umity\OneDrive\Desktop\AI-Studio`
- **İşletim Sistemi / Kabuk:** Windows · PowerShell 5.1 (`ExecutionPolicy` `.ps1` betiklerini engeller)
- **Toplam Kaynak Kod:** **37.975 fiziksel satır** (44 modüler kaynak dosya; `tests/` ve dokümanlar hariç)

---

## 1. Ürün Vizyonu ve Tasarım Kuralları (KESİNLİKLE KORUNACAK)

- **Uygulama Adı:** `Prometheus (STUDIO-01 — Yerel AI Stüdyo)`
- **Felsefe:**
  1. Uygulamayı indiren son kullanıcı **hiç API anahtarı girmeden** ücretsiz olarak fotoğraf ve video üretip düzenleyerek başlayabilmelidir.
  2. İsteyen kullanıcı **Ayarlar (BYOK)** sekmesinden kendi API anahtarını ekleyerek profesyonel bulut modellerini ve sınırsız kullanımı açar.
- **Modülerlik & Kapsam Kuralları:**
  - Kodlar küçük, odaklı modüllere bölünür (tek dosyada binlerce satır biriktirilmez).
  - Ücretsiz / Pro ücretli abonelik modeli uygulanmaz.
  - Kullanıcı açıkça istemedikçe **GitHub'a push edilmez**.
- **Estetik ("Calm Tactile Modern Studio — Göz Dostu Doğal Arayüz", `theme_tokens.css` / `theme_typography.css` / `theme_components.css`):**
  - Klişe lacivert / mor-mavi neon gradyan / sert saf siyah & keskin `0px` ızgara **YOK**.
  - Arka plan: Yumuşak koyu arduvaz `#13151A` (yükseltilmiş yüzey `#171A21`)
  - Paneller / kartlar: `#1C2029` / `#242936`
  - Kenarlıklar: İnce şeffaf `1px solid rgba(255, 255, 255, 0.085)` (`#2B3140`), yuvarlatılmış modern köşeler (`8px–16px`, yumuşak gölge)
  - Ana metin: `#EEF1F7`, İkincil metin: `#9AA5B8`
  - Vurgu rengi: Sıcak mercan-turuncu `#F06A38`
  - Tipografi: **`Inter`** (ana arayüz & okunabilir `10.5px–13.5px` doğal cümle düzeni; `uppercase` / aşırı `letter-spacing` kaldırıldı) + **`Plus Jakarta Sans`** (başlıklar & marka) + **`JetBrains Mono`** (yalnızca zaman kodu, cetvel, sayaç, kısayol tuşları ve kod blokları)
  - Yerleşim:
    - Üstte **48px durum çubuğu** (sol: `PROMETHEUS` · `BYOK // YEREL`; sağ: canlı ekolayzır, `ÜCRETSİZ X/10`, `X/6 API`, `TR | EN` dil anahtarı, `? Rehber`, `? Bilgi`, `KEYRING`, yeşil nokta + `Yerel Kasa Aktif`).
    - Alt ortada yuvarlatılmış yüzen **Floating Dock**: **6 aktif sekme** (`Fotoğraf`, `Video`, `Kurgu`, `Ses`, `Galeri`, `Ayarlar`, `Alt+1..6`; `3D` ve `Oyun` kaldırıldı).
    - Aktif üretim sekmeleri **%30 sol kontrol paneli / %70 sağ sakin tuval**.

---

## 2. Dosya Haritası ve Satır Sayıları

| Dosya | Fiziksel Satır | Boş Hariç | Görev |
| --- | ---: | ---: | --- |
| [main.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/main.py) | 107 | — | İnce PyWebView giriş noktası ve `StudioAPI` birleştiricisi (`open_external_url`, `shutdown` → `process_manager.cancel_all()`) |
| `api_bridge/` | 1.333 | — | 6 alan bazlı mixin: `media_io.py`, `photo_api.py`, `video_api.py`, `timeline_api.py`, `audio_api.py`, `settings_api.py` (`__init__.py` dahil) |
| [process_manager.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/process_manager.py) | 300 | — | Merkezi `ProcessManager` (`run_managed`, `popen_managed`), anında iptal (`JobCancelledError`), kapanışta yetim `ffmpeg.exe` + geçici dosya temizliği |
| [timeline_subtitles.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_subtitles.py) | — | — | ASS (`libass`) altyazı motoru: **8 şablon**, **6 animasyon** (`none`, `fade`, `pop`, `karaoke`, `slide_up`, `word_pop`), Türkçe UTF-8, DirectWrite hızlı render, PNG fallback |
| [timeline_autocaption.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_autocaption.py) | — | — | `MOD-02T` zaman çizelgesine hizalı V1/A+ ses çıkarımı + Cloudflare Whisper otomatik altyazı & şablonlu satır bölme |
| [ui/timeline_captions.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_captions.js) | — | — | 2 sekmeli ASS Altyazı Denetçisi (şablon kartları, 6 animasyon, font/renk/kontur/gölge/hizalama, Tümüne Uygula), canlı animasyon önizlemesi & `#tl-autocaption-modal` |
| [hf_registry.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/hf_registry.py) | 331 | — | Merkezi 19 HF ZeroGPU/Space kayıt haritası (env override, fallback, `HF_TOKEN_REQUIRED` / `HF_ZEROGPU_LIMIT` / `HF_SCHEMA_CHANGED` / `HTTP_503` sınıflandırması) |
| [vault.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/vault.py) | 179 | 153 | `keyring` şifreli API kasası (`.vault_secret.json` yedeğiyle), **6 sağlayıcı** (`gemini`, `openai`, `kling`, `cloudflare`, `huggingface`, `pollinations`), maskeli dönüş (`sk-••••1234`) |
| [generators.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/generators.py) | — | — | `MOD-01` **7 fotoğraf motoru** (ücretsiz Cloudflare FLUX.1/2 & Pollinations + doğrudan `gemini-nano-banana-3`, `gemini-nano-banana-2.1`, `gpt-image-2.6-sunburst`, `gpt-image-2.6-flare`, `hf_flux`), maskeleme, pozlama/renk, sağlayıcı bağlantı testleri |
| [video_generators.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/video_generators.py) | 2.599 | — | `MOD-02` video üretim (`t2v`, `i2v`, `v2v`, `extend`, `youtube`), 4 HF ZeroGPU AI + çevrimdışı Hareket Motoru + Pollinations + resmi BYOK; `_hf_headers` (`Authorization` + `X-HF-Authorization`), `HF_TOKEN_REQUIRED` ayrıştırması |
| [characters.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/characters.py) | 277 | 232 | `./outputs/.characters/` altında kalıcı Karakter Kilidi kasası (`save_character`, `list_characters`, `delete_character`, `build_consistency_prompt`, Galeri dışı) |
| [audio_engine.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/audio_engine.py) | 362 | 318 | Ücretsiz nöral seslendirme (`edge-tts`, 10 ses), OpenAI TTS yedeği, 6 prosedürel FFmpeg ortam sesi, müzik yükleme ve AAC `192k` miks/mux |
| [audio_studio.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/audio_studio.py) | 1.879 | — | `MOD-02B` Ses & Müzik Stüdyosu backend'i (Edge TTS, Cloudflare Aura-1/Whisper, 6 HF ses/müzik/foley motoru, OpenAI/Gemini BYOK, hız/ton/süre/şiddet/fade) |
| [hf_quota.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/hf_quota.py) | 155 | — | Canlı Hugging Face ZeroGPU kota (`zero-gpu/quota`) & hesap türü (`whoami-v2`) sorgulayıcısı (20sn önbellekli) |
| [hf_audio_providers.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/hf_audio_providers.py) | 197 | — | Modüler yeni nesil HF ses/müzik bağlayıcıları (`Chatterbox Multilingual TR+22 dil`, `Qwen3-TTS`, `ACE-Music V1 Flash`) |
| [youtube_studio.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/youtube_studio.py) | 820 | 747 | Uzun YouTube video stüdyosu (`30sn–5dk`): storyboard planlayıcı, sahne zinciri (`prev_last_frame`) + ortak seed + karakter tutarlılığı, Türkçe UTF-8 altyazı, senkron TTS, `ffmpeg concat` |
| [media_server.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/media_server.py) | 209 | 183 | Sadece `127.0.0.1` üzerinde rastgele token korumalı, HTTP `Range` (`206 Partial Content`) destekli MP4/görsel/ses yayın sunucusu |
| [ui/index.html](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/index.html) | 6.863 | — | Çevrimdışı yerel `tailwind.min.css` (30.2 KB, CDN kaldırıldı) + Vanilla JS arayüz, A/B çift-deck monitör (`#tl-deck-0`/`#tl-deck-1`), `V2+` kanal (`#tl-direct-v2`), canlı HF kota/banner/kartları ve modüler tema bağlantıları |
| [ui/i18n.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/i18n.js) | 1.614 | — | Ayrıştırılmış TR/EN `I18N` sözlüğü ve 21 statik katalog sabiti (`window.STUDIO01_I18N`) |
| [ui/errors.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/errors.js) | 434 | — | Ayrıştırılmış `explainError` / `renderErrorInto` hata kartı motoru (`HF_SCHEMA_CHANGED` dahil) |
| [ui/studio_bus.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/studio_bus.js) | 106 | — | Hafif pub/sub olay veri yolu (`window.StudioBus`: `tab:changed`, `lang:changed`, `status:updated`, `keys:updated`, `gallery:loaded`, `timeline:selection`, `timeline:changed`) |
| [ui/tailwind.min.css](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/tailwind.min.css) | — | — | Tailwind v3.4.17 ile yerel derlenmiş statik CSS (`scripts/build_tailwind.py`, `tailwind.config.js`, `ui/tailwind.input.css`) |
| [ui/audio_studio.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/audio_studio.js) | 1.050 | — | `MOD-02B` Ses Stüdyosu arayüz denetleyicisi (TTS/Müzik/SFX/Temizle, `Chatterbox TR` dil seçici, `Qwen3` 9 ses + tarz, `ACE-Music` şarkı sözü alanı) |
| [ui/hf_quota_ui.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/hf_quota_ui.js) | — | — | Üst bar canlı `#header-hf-pill`, Ayarlar `#usage-hf-block` & `#hf-free-settings-card`, kapatılabilir `#hf-free-banner` ve 3 adımlı HF sihirbaz bağlantısı |
| [ui/account_nudge.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/account_nudge.js) | — | — | Ayarlar `#free-setup-hub` (`0/2 → 2/2`), Fotoğraf `#photo-cf-nudge-card` (`≥7/10`), Video `#video-hf-nudge-card` (`hf_*` motorlarında), 3 adımlı `#hf-wizard-modal` |
| [timeline_effects_catalog.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_effects_catalog.py) | 373 | — | `MOD-02T` **34 FFmpeg `xfade` geçişi** (5 kategori) + **16 görsel klip efekti** (4 kategori) ve güvenli doğrusal filtre üreticisi |
| [timeline_fx.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_fx.py) | 474 | — | Renk/poz/dönüşüm/opaklık, klip efekt bağlayıcı (`include_effects`), ses DSP zinciri (Pitch, EQ, denoise, reverb, pan) ve UTF-8 altyazı çizici |
| [timeline_overlays.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_overlays.py) | 250 | — | `MOD-02T` çok kanallı `V2+ / PiP` FFmpeg RGBA alpha-korumalı video/fotoğraf bindirme kompozitörü (12 katmana kadar) ve bindirme ses miksi |
| [timeline_studio.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/timeline_studio.py) | 839 | — | Çok kanallı FFmpeg video/fotoğraf kurgu motoru (Ken Burns + efekt sıralaması, `xfade` `0.15–2.0s`, `V2+` PiP entegrasyonu, `A-TRACK` sessiz koruma, `-14 LUFS`, ducking) |
| [video_providers.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/video_providers.py) | 429 | — | Yeni nesil ücretsiz HF ZeroGPU (`LTX-2.5 Audio` `896×512`/`512×896`/`640×640`, `HunyuanVideo 1.5`, `MiniMax H3`, `Wan 2.2 First-Last Frame`) + Pollinations.ai video ağ geçidi |
| [ui/timeline_compositor.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_compositor.js) | 608 | — | CapCut tipi A/B çift-deck kesintisiz GPU geçiş önizleme motoru, arka plan pre-cue ve canlı ses crossfade |
| [ui/timeline_overlays.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_overlays.js) | 510 | — | `V2+` bindirme durumu (`proState.tlOverlays`), `#tl-overlay-stage` üzerinde fareyle sürükleme ve köşeden boyutlandırma, senkron ses, böl/kopyala/sil |
| [ui/timeline_effects.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_effects.js) | 716 | — | Sol panel `Geçişler`/`Efektler` kütüphanesi, sürükle-bırak ve `#tl-fx-overlay` canlı önizlemesi |
| [ui/timeline_direct.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_direct.js) | 880 | — | Orantılı `V2+ / V1 / T1 / A+` çok satırlı (`packTrackRows`) kanal tuvali, `.tl-joint-pill`, `FX` rozetleri, sürükle-bırak ve kenardan kırpma |
| [ui/timeline_inspector.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_inspector.js) | 1.430 | — | Video/fotoğraf/bindirme(`V2+`)/altyazı/ses/geçiş Denetçisi + canlı monitör önizleme |
| [ui/timeline_capcut.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_capcut.js) | 1.045 | — | 60fps ana saat, Undo/Redo/Split/Dup/Del, `V2+` proje kayıt/açma, bölünmüş ses fade sıfırlama ve compositor koordinasyonu |
| [ui/timeline_audio_mix.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_audio_mix.js) | 201 | — | Çoklu ses kanalı canlı mikseri (offscreen `2×2` ön-ısıtma, `wantPlay` + `loadedmetadata`/`canplay` ile bölünmüş ses kesintisiz devam) |
| [ui/timeline_layout.css](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_layout.css) | 747 | — | Splitter/floating paneller, kısayol modalı, geçiş/efekt kartları, `.tl-joint-pill` ve `#tl-fx-overlay` stilleri |
| [ui/timeline_studio_ui.css](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/timeline_studio_ui.css) | 574 | — | Kurgu stüdyo konsolu, `container-type: size` monitör, 5 renkli medya sekmesi, akordeonlar, yapışkan render footer ve `V2+` katman stilleri |
| [ui/theme_tokens.css](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/theme_tokens.css) | 135 | — | Tüm uygulama yumuşak koyu arduvaz renk/yüzey/köşe/gölge tokenları, sakin tuval arka planı ve ince kaydırma çubukları |
| [ui/theme_typography.css](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/theme_typography.css) | 172 | — | `Inter` + `Plus Jakarta Sans` doğal tipografi, `7px–10px` küçük yazı büyütme ve `html body` özgüllük kuralları |
| [ui/theme_components.css](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/ui/theme_components.css) | 871 | — | 6 sekme, üst bar, HF banner/kota barı, alt dock, Kurgu konsolu (`40px` cetvel/kanal hizası) ve tüm modallar için yuvarlatılmış modern bileşen stilleri |
| [cloudflare-worker/worker.js](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/cloudflare-worker/worker.js) | 341 | 312 | Canlı Cloudflare Worker kaynak kodu (`/health`, `/generate`, `/edit`, `/enhance`, `/tts`, `/transcribe`; `DAILY_LIMIT=10`) |
| [README.md](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/README.md) | 48 | 39 | Proje özeti ve kurulum kılavuzu |
| `requirements.txt` | 6 | 6 | `pywebview>=5.0`, `requests>=2.31.0`, `keyring>=25.0.0`, `Pillow>=10.0.0`, `imageio-ffmpeg>=0.5.1`, `edge-tts>=7.0.0` |
| `.gitignore` | — | — | `outputs/`, `venv/`, `.venv/`, `__pycache__/`, `*.env`, `.env*`, `*secret*.json`, `*.key`, `.DS_Store`, `Thumbs.db` |

```mermaid
flowchart LR
  UI["ui/index.html (PyWebView)"] <--> API["main.py (StudioAPI)"]
  API --> V["vault.py (OS Keyring, 6 Provider)"]
  API --> IMG["generators.py (MOD-01 Fotoğraf)"]
  API --> VID["video_generators.py (MOD-02 Video)"]
  API --> YT["youtube_studio.py (30s–5dk Storyboard)"]
  API --> AUD["audio_engine.py (TTS / Ortam / Müzik)"]
  API --> MS["media_server.py (127.0.0.1 Range MP4)"]
  IMG --> CF["Cloudflare Worker (FLUX.1 / FLUX.2 / Llama 3.3)"]
  IMG --> POL["Pollinations.ai"]
  YT --> VID
  YT --> AUD
  VID --> AUD
  VID --> ZG["HF ZeroGPU (LTX-2.5 / Hunyuan 1.5 / MiniMax H3 / Wan 2.2)"]
  VID --> FF["Yerel imageio-ffmpeg + Pillow"]
  VID --> PRO["BYOK: Gemini / OpenAI / Kling / Pollinations"]
```

---

## 3. Tamamlanan Özellikler

### A. `MOD-01 // FOTOĞRAF` (Tamamen Aktif)
- **Modeller:**
  - *Ücretsiz & Anahtarsız #1:* **Cloudflare Workers AI** (`FLUX.1 Schnell` `/generate` + `FLUX.2 Klein 4B` `/edit`, filigransız, ortak havuzda IP başı günlük 10 görsel; kişisel Cloudflare hesabıyla günlük 10.000 Neurons ~55–170 görsel/gün).
  - *Ücretsiz & Anahtarsız #2:* **Pollinations.ai** (`model=flux`, ağ başına 45 sn'de 1 görsel limiti, canlı geri sayım sayacı `BEKLE (44s)`).
  - *BYOK:* **Google Gemini** (`gemini-nano-banana-3`, `gemini-nano-banana-2.1`), **OpenAI** (`gpt-image-2.6-sunburst`, `gpt-image-2.6-flare`), **HuggingFace** (`FLUX.1-schnell`).
- **Yetenekler:**
  - Otomatik **TR → EN** prompt çevirisi (`translate.googleapis.com`, açılıp kapatılabilir).
  - Tek tıkla **`✦ Güçlendir`** (Cloudflare Llama 3.3 70B `/enhance` + yerel fallback).
  - **10 hazır stil**, **8 platform formatı**, **4 çözünürlük katmanı** (`512`, `768`, `1024`, `1080p`).
  - **Yerel fotoğraf yükleme**, **Bölgesel Fırça Düzenleme**, **Pozlama & Renk**, `4×` varyasyon ızgarası, Arka Plan Silme (RMBG), `2×/4×` HD/4K yükseltme, Outpainting ve Poz Kilidi.
  - **Düzenleme Geçmişi & Geri Alma:** `↶ Geri Al` (`Ctrl+Z` / `Ctrl+Y`), sürüm film şeridi, `Basılı Tut: Önce` karşılaştırma ve **`→ Video`** aktarımı.

### B. `MOD-02 // VIDEO` (Tamamen Aktif — Asıl Odak Modülü)
- **5 Üretim Modu:** `t2v`, `i2v`, `v2v`, `extend` ve `youtube` (`30sn–5 dk` storyboard + sahne zinciri + tek sahne yeniden üretimi).
- **Motorlar:**
  - *Ücretsiz HF ZeroGPU AI:* **LTX-2.5 Audio** (`896×512`/`512×896`/`640×640`), **HunyuanVideo 1.5**, **MiniMax H3**, **Wan 2.2 First-Last Frame**.
  - *Ücretsiz · Çevrimdışı · Sınırsız:* **Sinematik Hareket Motoru** (`imageio-ffmpeg` + Pillow `BILINEAR` affine warp, 24fps H.264 `yuv420p` `+faststart`, maks 30sn tek klip).
  - *BYOK Doğrudan Resmi & Ekonomik Bulut Motorları:* **Google Gemini Omni 1.2 Flash**, **OpenAI Sora 2 Pro / Sora 2**, **Kling v3 / v2.6**, **Pollinations.ai** (`pol_wan22_fast`, `pol_happywan`, `pol_ltx25_fast`, `pol_seedance_fast`, `pol_veo31_fast`).
- **Karakter Kilidi & Görsel Tutarlılık ([characters.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/characters.py)):** `./outputs/.characters/` içinde kalıcı portre + görsel tanım + sabit seed; YouTube modunda **`Sahne Zinciri`** son kareyi bir sonraki sahneye taşır.
- **Ses & Müzik Motoru ([audio_engine.py](file:///c:/Users/umity/OneDrive/Desktop/AI-Studio/audio_engine.py)):** 10 ücretsiz nöral ses (`edge-tts`), OpenAI TTS yedeği, 6 prosedürel FFmpeg ortam sesi, özel MP3 yükleme, AAC `192k` miks/mux.
- **Altyapı:** `LocalMediaServer` (`media_server.py`) ile token korumalı HTTP `Range` (`206`) akışı; `.thumbs` önbellekleme; Windows `WinError 32` kilit önlemi.

### C. Galeri, Ayarlar, Hata Kartları ve Çoklu Dil
- **Galeri:** `Tümü / Fotoğraflar / Videolar` filtreleri, güvenli hover önizleme, ortak lightbox (`Düzenle`, `Uzat +`, `+ Kurgu`, `→ Video`).
- **Ayarlar:** **6 sağlayıcı** kasası (`cloudflare`, `gemini`, `openai`, `kling`, `huggingface`, `pollinations` — Ekle / Test / Sil), canlı HF kota & Cloudflare kota kartları, arayüz dili (`TR / EN`).
- **Hata Kartları:** 3 parçalı anlaşılır Türkçe/İngilizce kartlar (`CF_DAILY_LIMIT`, `CF_3030`, `KEYFRAME_LIMIT`, `BALANCE_EXHAUSTED`, `HF_TOKEN_REQUIRED`, `HF_ZEROGPU_LIMIT`, `HTTP_429`, `HTTP_401/403` vb.).
- **İnteraktif Rehber (`? REHBER` / `? TOUR`) & Açılış Kartı:** 9 adımlı spotlight turu ve kalite/kota bilgilendirme kartı.
- **TR / EN:** Tam anahtar eşitliği (`localStorage` `studio01_lang`).

---

## 4. Canlı Bulut Kaynakları (Gizli Anahtar İçermez)

- **GitHub Deposu:** `https://github.com/yagizbek-ai/Ai-Studio` *(hesap: `yagizbek-ai`)*
  - **Önemli:** GitHub `main` HEAD en son **`c1f7ffe5b14e5ddb71b9f867472d2823c75111de`** (yerel `051c52c`) ile eşitlendi. Sonraki tüm yerel değişiklikler (`28` dosya: `18` değiştirilen + `10` yeni modüler dosya) henüz push edilmedi; kullanıcı açıkça istemedikçe GitHub'a push edilmez.
- **Taşınabilirlik Denetimi (2027-01-02):** Kod tabanında kullanıcı bilgisayarına özel sabit yol veya gömülü gizli anahtar yoktur; kullanılan 6 harici paket `requirements.txt` ile birebir eşleşir.
- **Cloudflare Account ID:** `c3c57087216712c0ccdcfd35f0563084`
- **Canlı Cloudflare Worker Proxy:** `https://studio01-free-proxy.yagizbek-ai.workers.dev`
  - Binding: `AI`, `DAILY_LIMIT="10"`, `limit_mode="per_ip_images"`, `ENHANCE_LIMIT="0"`, `DAILY_NEURONS_LIMIT="10000"`.
  - Uçlar: `GET /health`, `POST /generate`, `POST /edit`, `POST /enhance`, `POST /tts`, `POST /transcribe`.
- **HuggingFace ZeroGPU Spaces (Güncel 4 Ücretsiz AI Video Motoru):**
  - LTX-2.5 Audio: `https://lightricks-ltx-2-5.hf.space` (`min 512px`; `896×512`, `512×896`, `640×640`)
  - HunyuanVideo 1.5: `https://multimodalart-hunyuan-video-1-5.hf.space`
  - MiniMax H3: `https://multimodalart-minimax-h3.hf.space`
  - Wan 2.2 First-Last Frame: `https://multimodalart-wan-2-2-first-last-frame.hf.space`
  - **Canlı Kota API Ucu:** `GET https://huggingface.co/api/spaces/zero-gpu/quota` + `GET https://huggingface.co/api/whoami-v2`.
- **Donanım Notu:** Kullanıcının ekran kartı `NVIDIA GeForce GT 740 (4 GB VRAM)` olduğu için büyük yerel difüzyon modelleri çalıştırılamaz; bulut API + hafif CPU `ffmpeg` hareket motoru doğru mimaridir.
- **Kayıtlı Anahtar Durumu:** Yerel Windows `keyring` kasasında kullanıcının ücretsiz Hugging Face Read token'ı kayıtlıdır (`300 sn/gün`, `8 hak/gün`; diğer 5 sağlayıcı boş). *Ham anahtar hiçbir yerde yazılı değildir.*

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

1. **ZeroGPU `event: error` / `data: null` & `HF_TOKEN_REQUIRED`:** Anonim/CGNAT IP engeli `HF_TOKEN_REQUIRED`, kota aşımı `HF_ZEROGPU_LIMIT` olarak ayrıştırıldı; `_hf_headers` içine `X-HF-Authorization` eklendi.
2. **Cloudflare `FLUX.2 Klein 4B` Hata `3030`:** Worker `422` + `CF_3030` döner, kotadan düşmez.
3. **Pollinations Türkçe prompt hatası & HTTP `402`:** Otomatik TR→EN çeviri eklendi; `402` canlı sayaçla gösteriliyor.
4. **Windows CMD penceresi parlaması:** Tüm `ffmpeg` `subprocess` çağrılarında `creationflags=subprocess.CREATE_NO_WINDOW` kullanılıyor.
5. **Windows `WinError 32` (silinen MP4 kilitli):** JS'de `resetVideoElement(el)` (`pause(); removeAttribute('src'); load();`) ve `media_server.py`'de `with open(...)` + `Connection: close` ile çözüldü.
6. **Aracı servislerin kaldırılması:** `fal`, `replicate`, `runway` tamamen temizlendi; doğrudan resmi modellere (`gemini-nano-banana-3`, `gpt-image-2.6-*`, `gemini-omni-1.2-flash`, `sora-2-pro`, `kling-v3`) geçildi.
7. **A/B Çift-Deck & Bölünmüş Ses:** `#tl-deck-0`/`#tl-deck-1` ile sıfır yeniden yükleme geçiş önizlemesi ve offscreen `2×2` ön-ısıtma + `wantPlay` ile kesintisiz bölünmüş ses oynatımı sağlandı.

---

## 7. Doğrulama Durumu (2027-01-02)

- **GitHub'a eşitlenen son commit:** yerel `051c52c` → GitHub `main` HEAD **`c1f7ffe5b14e5ddb71b9f867472d2823c75111de`**.
- **`c1f7ffe` Sonrası Yerel Değişiklikler (28 Dosya — 18 Değiştirilen + 10 Yeni Modüler — Henüz Push Edilmedi):**
  1. CapCut Tipi A/B Çift-Deck Akıcı GPU Geçiş Motoru & Bölünmüş Ses Düzeltmesi.
  2. Kurgu (`MOD-02T`) Arayüz Hizalama & Stüdyo Konsol Yenilemesi.
  3. Çok Kanallı `V2+ / PiP` Video & Fotoğraf Üst Üste Bindirme (`timeline_overlays.py`, `ui/timeline_overlays.js`).
  4. Tüm Uygulama Göz Dostu Doğal Arayüz & Tipografi Yenilemesi (`theme_tokens.css`, `theme_typography.css`, `theme_components.css`).
  5. Ücretsiz Video Motorları Canlı Teşhis, LTX-2.5 Çözünürlük (`>=512`) & ZeroGPU Token Düzeltmesi.
  6. Canlı Hugging Face Kota Takibi (`hf_quota.py`, `ui/hf_quota_ui.js`), Ücretsiz Hesap Bildirimleri & Yeni Nesil HF Ses/Müzik Modelleri (`hf_audio_providers.py`: `Chatterbox Multilingual TR`, `Qwen3-TTS`, `ACE-Music V1 Flash`).
- **Otomatik Testler (`tests/test_studio01.py`, 20 test metodu):** `py_compile`, `test_hf_quota_and_audio_providers`, `test_ui_contracts_and_i18n`, `test_new_video_providers_and_pollinations_key`, `test_timeline_v2_photo_and_video_overlays` → **`OK`**.

---

## 8. Yeni Sohbete Geçiş İçin Kopyala-Yapıştır Başlangıç Komutu

Yeni bir sohbet açtığında şu mesajı yapıştırman yeterli:

> `c:\Users\umity\OneDrive\Desktop\AI-Studio\docs\STUDIO-01_HANDOFF.md` dosyasını oku. Prometheus (STUDIO-01) projemize kaldığımız yerden devam edeceğiz. Önce bu dosyadaki tasarım kurallarını, mimariyi ve mevcut durumu özetle; ardından Bölüm 9'daki **Asıl Öncelikli Mimari İyileştirme Planı**ndan kaldığımız yerden devam edelim. (GitHub'a yalnızca ben istediğimde push et.)

---

## 9. Önerilen Sıradaki Geliştirmeler (Yapılacaklar / Backlog)

### ASIL ÖNCELİK (0. Aşama — TAMAMLANDI · 2027-01-02)
> *Tüm 6 mimari iyileştirme maddesi uygulandı, `tests/test_studio01.py` (24 test) ile doğrulandı.*

1. **[TAMAM] Çekirdek Dosyaların Modülerleştirilmesi:** `ui/index.html` (`8.804 → 6.863`) içinden `ui/i18n.js` ve `ui/errors.js` ayrıldı; `main.py` (`1.438 → 107`) içindeki `StudioAPI` 6 alan bazlı mixin modülüne (`api_bridge/`) bölündü.
2. **[TAMAM] Çevrimdışı Masaüstü Uyumluluğu:** Tailwind CDN kaldırıldı; `scripts/build_tailwind.py` ile yerel `ui/tailwind.min.css` (30.2 KB) üretildi ve bağlandı.
3. **[TAMAM] Merkezi `ProcessManager` & Süreç İptali:** `process_manager.py` eklendi; tüm FFmpeg alt süreçleri `run_managed` / `popen_managed` üzerinden izleniyor (`cancel_active_jobs` / `get_active_jobs` / pencere kapanışında otomatik temizlik). `video_generators.py` pipe `ResourceWarning` giderildi.
4. **[TAMAM] Önizleme–Render Eşleşmesi & ASS (`libass`) Altyapısı:** `timeline_subtitles.py` eklendi (`fade`, `pop`, `karaoke`, `slide_up`, Türkçe UTF-8, DirectWrite ile hızlı render, PNG fallback); `timeline_inspector.js` canlı önizleme font ölçeği render oranına eşitlendi.
5. **[TAMAM] Vanilla JS State & DOM Disiplini:** `ui/studio_bus.js` eklendi; sekme, dil, anahtar, durum, galeri ve kurgu seçim olayları pub/sub üzerinden bağlandı (sekme değişince Kurgu oynatımı otomatik durur).
6. **[TAMAM] Ücretsiz Bulut Katmanı Dayanıklılığı:** `hf_registry.py` ile 19 HF Space URL/parametre kaydı merkezileştirildi; `HF_TOKEN_REQUIRED`, `HF_ZEROGPU_LIMIT`, `HF_SCHEMA_CHANGED` ve `HTTP_503` hata sınıflandırması devreye alındı.

---

### SONRAKİ ÖNCELİK (Kurgu 3'lü Paket — TAMAMLANDI · 2027-01-02)
1. **[TAMAM] Kurgu (`MOD-02T`) — Detaylı Altyazı Efektleri, Şablonları & Özelleştirme:** `timeline_subtitles.py` + `ui/timeline_captions.js` (8 ASS şablonu, 6 animasyon `none`/`fade`/`pop`/`karaoke`/`slide_up`/`word_pop`, 7 font, kalın/italik/BÜYÜK HARF, metin/vurgu/kutu/kontur renkleri, kontur/gölge/opaklık/hizalama, "Tüm Altyazılara Uygula", canlı playhead önizlemesi).
2. **[TAMAM] Kurgu (`MOD-02T`) — Sesten Otomatik Altyazıya Çevirme (Auto-Captioning):** `timeline_autocaption.py` + `#tl-autocaption-modal` (`auto`/`v1`/`audio_tracks`/`mix`, dil/kelime sayısı/şablon seçimi, geçici MP3 otomatik temizlik).
3. **[TAMAM] Kurgu (`MOD-02T`) — Fotoğraflarda Tek Tıkla Kaliteli Arka Plan Silme (RMBG):** `V1` ve `V2+` fotoğraf denetçilerinde tek tık RMBG + "Orijinal Fotoğrafa Dön"; `V1`'de seçili arka plan rengine kompozitleme, `V2+`'da gölgesiz şeffaf RGBA bindirme.

### DİĞER BACKLOG / DAĞITIM
1. `c1f7ffe` sonrasında yerelde biriken **28 dosyanın** (ve tamamlanan mimari iyileştirmelerin) kullanıcı onayıyla **GitHub'a senkronize edilmesi**.
2. Son kullanıcı dağıtımı için tek tık kurulum (`baslat.bat`) veya `.exe` paketleme.
3. Opsiyonel BYOK: Pollinations.ai kataloğundaki `seedance-2.5/2.6-flash` (sesli) ve `seedream-5.0-flash` modellerinin eklenmesi.
4. YouTube Studio için **SRT/VTT altyazı dışa aktarma** ve sahne başına farklı görsel motoru seçimi.
5. Kurgu geçiş ve efektleri için favori / özel ayar önayarı (preset) kaydetme ve klip kopyala-yapıştır (efekt dahil).