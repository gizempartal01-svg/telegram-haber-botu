# Telegram Haber Botu 📰🚢

Denizcilik, lojistik ve ekonomi alanlarındaki son haberleri RSS kaynaklarından çeken ve Telegram kanalınıza gönderen Python botu.

## Özellikler

- 🚢 **RSS Kaynakları:** Deniz Haber Ajansı, gCaptain ve Splash247
- 📋 **Tekrarsız gönderim:** Gönderilen haberler `sent_news.json` dosyasında saklanır, aynı haber tekrar atılmaz
- 💬 **Şık mesaj formatı:** Başlık, kısa özet, kaynak linki ve kategori
- ⏰ **Otomatik çalışma:** GitHub Actions sayesinde bilgisayarınız kapalıyken de her 2 saatte bir çalışır
- 🔄 **Kalıcı kayıt:** CI her çalıştıktan sonra `sent_news.json`'ı repoya geri kaydeder

## Kurulum (Yerel Test)

1. Bağımlılıkları yükleyin:

   ```bash
   pip install -r requirements.txt
   ```

2. `.env.example` dosyasını `.env` olarak kopyalayın ve token/chat ID bilgilerinizi girin.

3. Botu çalıştırın:

   ```bash
   python bot.py
   ```

## GitHub Actions Kurulumu (Sürekli Çalıştırma)

1. Bu projeyi bir GitHub reposuna yükleyin.
2. GitHub reposunda **Settings → Secrets and variables → Actions** bölümüne gidin ve şu iki secret'ı ekleyin:
   - `TELEGRAM_BOT_TOKEN` — [@BotFather](https://t.me/BotFather)'dan aldığınız bot token'ı
   - `TELEGRAM_CHAT_ID` — Kanalınızın ID'si (örn. `@kanaladiniz` veya `-1001234567890`)
3. Botun kanala mesaj gönderebilmesi için botunuzu kanala **yönetici olarak** ekleyin.
4. `.github/workflows/haber_botu.yml` workflow'u otomatik olarak her 2 saatte bir çalışacaktır. İsterseniz repo sayfasındaki **Actions** sekmesinden manuel de tetikleyebilirsiniz (workflow_dispatch).

## Dosya Yapısı

```
├── bot.py                      # Ana bot kodu
├── requirements.txt            # Python bağımlılıkları
├── sent_news.json              # Gönderilmiş haber linkleri (bot oluşturur)
├── .env.example                # Ortam değişkenleri şablonu
├── .gitignore
└── .github/workflows/haber_botu.yml   # GitHub Actions zamanlayıcı
```

## Notlar

- Bot her kaynaktan son 10 haberi kontrol eder; `sent_news.json` en fazla 500 link saklar.
- RSS kaynaklarını `bot.py` içindeki `RSS_SOURCES` listesinden değiştirebilirsiniz.
- GitHub Actions'ın zamanlanmış görevleri yoğunluk nedeniyle birkaç dakika gecikebilir; bu normaldir.
