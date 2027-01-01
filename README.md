# STUDIO-01

Tamamen yerel ve güvenli çalışan, **anahtarsız ücretsiz başlangıç + BYOK (Kendi API Anahtarını Getir)** mantığında masaüstü AI Stüdyo uygulaması.  
Python + `pywebview` ile geliştirilmiştir.

## Özellikler

- **Fotoğraf Stüdyosu (Aktif)**:
  - **İki Anahtarsız Ücretsiz Seçenek:**
    - **Cloudflare Workers AI** (`FLUX.1 Schnell` sıfırdan üretim + `FLUX.2 Klein 4B` fotoğraf düzenleme, **filigransız**, IP başına günde **10 görsel** limiti).
    - **Pollinations.ai** (`Flux`, yedek ücretsiz, ağ başına 45 saniyede 1 görsel limiti).
  - **BYOK (Sınırsız & Gelişmiş):** **Google Gemini** (`3.1 Flash Image / Nano Banana 2`), **OpenAI** (`DALL-E 3` / `gpt-image-1`), **Fal.ai** (`FLUX.1 Schnell` / `FLUX Dev img2img`), **HuggingFace** (`FLUX.1 Schnell`) ve kendi **Cloudflare** hesabınız.
  - **Hazır Stil Kütüphanesi:** Ham, Sinematik, Ürün Stüdyo, 3D Render, Mimari, Analog Film, İllüstrasyon, Siyah-Beyaz.
  - **AI Prompt Güçlendirici (`✦ Güçlendir`):** Ücretsiz `Llama 3.3 70B` ile kısa promptları tek tıkla zenginleştirir (görsel kotasından düşmez).
  - **Otomatik TR → EN Çeviri:** Türkçe promptları otomatik algılayıp İngilizceye çevirerek gönderir (kapatılabilir).
  - **Çözünürlük Seçici:** `512 / 768 / 1024 / 1080p` (`1920×1080`, `1080×1920`, `1920×1920` Lanczos ölçekleme).
  - **Görsel & Bölgesel Düzenleme (`Bölge Seç`):** Mevcut bir görseli seçip fırçayla istediğiniz alanı boyayarak yalnızca o bölgeyi değiştirebilirsiniz.
  - **Güvenli Silme & Açılış Bilgisi:** 2 tıklamalı onaylı silme ve ücretsiz limitleri açıklayan açılış `DİKKAT` bilgi kartı (`? BİLGİ` ile tekrar açılabilir).
- **Galeri (Aktif):** `./outputs/` altındaki tüm görselleri ızgara görünümünde listeler; büyük önizleme (lightbox), düzenleme, silme ve **Klasörde Aç** sunar.
- **Ayarlar & Yerel Kasa (Aktif):** API anahtarlarını ekleme, maskelenmiş gösterim (`sk-••••1234`), silme ve bağlantı testi.
- **Video / 3D / Oyun:** Yol haritası taslak ekranları.

## Güvenlik (BYOK)

- API anahtarları öncelikle işletim sisteminin şifreli kasasında (`keyring`) saklanır.
- Keyring kullanılamayan ortamlarda yerel `.vault_secret.json` yedeğine düşer (`.gitignore` tarafından hariç tutulur).
- Ham API anahtarları **asla** arayüze gönderilmez; UI yalnızca maskelenmiş gösterim alır.

## Kurulum

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe main.py
```

## Dosya Yapısı

```text
├── main.py                # PyWebView penceresi ve JS köprüsü (StudioAPI)
├── vault.py               # Keyring + JSON fallback güvenli API anahtar kasası
├── generators.py          # Üretim, düzenleme, maskeleme, 1080p ve çeviri servisleri
├── ui/
│   └── index.html         # Industrial Minimalist arayüz (Tailwind CDN + Vanilla JS)
├── cloudflare-worker/     # Kendi ücretsiz Cloudflare Workers AI proxy'si (worker.js)
├── requirements.txt
└── .gitignore
```
