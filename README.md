# STUDIO-01

Tamamen yerel ve güvenli çalışan, **BYOK (Kendi API Anahtarını Getir)** mantığında masaüstü AI Stüdyo uygulaması (MVP).  
Python + `pywebview` ile geliştirilmiştir.

## Özellikler

- **Fotoğraf Stüdyosu (Aktif)**: Prompt girişi (`Ctrl+Enter` desteği), en-boy oranı seçici (`1:1`, `16:9`, `9:16`), model seçici (varsayılan ücretsiz **Pollinations.ai**, anahtar eklendikçe **OpenAI DALL-E 3**, **Google Gemini Imagen 3**, **Fal.ai FLUX.1 Schnell**, **HuggingFace FLUX.1 Schnell**). Üretilen görseller otomatik olarak `./outputs/images/` klasörüne kaydedilir.
- **Galeri (Aktif)**: `./outputs/` altındaki tüm görselleri ızgara görünümünde listeler, tıklanınca büyük önizleme (lightbox) ve "Klasörde Aç" sunar.
- **Ayarlar & Yerel Kasa (Aktif)**: API anahtarlarını ekleme, silme ve bağlantı testi.
- **Video / 3D / Oyun**: Taslak "Modül Hazırlanıyor" ekranları.

## Güvenlik (BYOK)

- API anahtarları öncelikle işletim sisteminin şifreli kasasında (`keyring`) saklanır.
- Keyring kullanılamayan ortamlarda yerel `.vault_secret.json` yedeğine düşer (`.gitignore` tarafından hariç tutulur).
- Ham API anahtarları **asla** arayüze gönderilmez; UI yalnızca maskelenmiş gösterim (`sk-••••1234`) alır.

## Kurulum

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe main.py
```

## Dosya Yapısı

```text
├── main.py          # PyWebView penceresi ve JS köprüsü (StudioAPI)
├── vault.py         # Keyring + JSON fallback güvenli API anahtar kasası
├── generators.py    # Görsel üretim ve bağlantı testi servisleri
├── ui/
│   └── index.html   # Industrial Minimalist arayüz (Tailwind CDN + Vanilla JS)
├── requirements.txt
└── .gitignore
```
