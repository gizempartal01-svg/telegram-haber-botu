#!/usr/bin/env python3
"""
Telegram Haber Botu - Denizcilik, Lojistik ve Ekonomi Haberleri
RSS kaynaklarından haber çeker ve Telegram kanalına gönderir.
"""

import os
import json
import feedparser
import requests
from datetime import datetime
from pathlib import Path

# RSS Kaynakları (Denizcilik, Lojistik, Ekonomi odaklı)
RSS_SOURCES = [
    {
        "name": "Deniz Haber Ajansı",
        "url": "https://www.denizhaberajansi.com/rss.xml",
        "category": "Denizcilik"
    },
    {
        "name": "gCaptain",
        "url": "https://gcaptain.com/feed/",
        "category": "Denizcilik / Lojistik"
    },
    {
        "name": "Splash 247",
        "url": "https://splash247.com/feed/",
        "category": "Denizcilik / Lojistik / Ekonomi"
    }
]

# Dosya yolları
SENT_NEWS_FILE = Path("sent_news.json")
MAX_SENT_NEWS = 500  # Saklanacak maksimum haber linki sayısı

# Telegram ayarları
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


def load_sent_news():
    """Daha önce gönderilmiş haber linklerini yükle."""
    if SENT_NEWS_FILE.exists():
        try:
            with open(SENT_NEWS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("links", []))
        except (json.JSONDecodeError, KeyError):
            return set()
    return set()


def save_sent_news(sent_links):
    """Gönderilmiş haber linklerini kaydet."""
    # En son eklenenleri tut (MAX_SENT_NEWS sayısı kadar)
    links_list = list(sent_links)[-MAX_SENT_NEWS:]
    data = {
        "links": links_list,
        "last_updated": datetime.now().isoformat(),
        "total_count": len(links_list)
    }
    with open(SENT_NEWS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fetch_rss_feed(source):
    """RSS kaynağından haberleri çek."""
    try:
        feed = feedparser.parse(source["url"])
        if feed.bozo and feed.bozo_exception:
            print(f"⚠️  {source['name']} RSS parse uyarısı: {feed.bozo_exception}")

        entries = []
        for entry in feed.entries[:10]:  # Son 10 haberi al
            link = entry.get("link", "").strip()
            title = entry.get("title", "").strip()
            summary = entry.get("summary", entry.get("description", "")).strip()

            if link and title:
                entries.append({
                    "source_name": source["name"],
                    "source_category": source["category"],
                    "title": title,
                    "link": link,
                    "summary": summary,
                    "published": entry.get("published", "")
                })
        return entries
    except Exception as e:
        print(f"❌ {source['name']} RSS çekilemedi: {e}")
        return []


def clean_html(text):
    """HTML etiketlerini temizle."""
    import re
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def truncate_summary(summary, max_length=200):
    """Özeti kısalt."""
    summary = clean_html(summary)
    if len(summary) <= max_length:
        return summary
    return summary[:max_length].rsplit(" ", 1)[0] + "..."


def format_message(news_item):
    """Haberi Telegram formatında hazırla."""
    title = news_item["title"]
    summary = truncate_summary(news_item["summary"])
    link = news_item["link"]
    source = news_item["source_name"]
    category = news_item["source_category"]

    message = (
        f"📰 <b>{title}</b>\n\n"
        f"📝 {summary}\n\n"
        f"🔗 <a href=\"{link}\">Kaynak: {source}</a>\n"
        f"🏷 Kategori: {category}"
    )
    return message


def send_to_telegram(message):
    """Mesajı Telegram'a gönder."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("❌ TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID ortam değişkenleri ayarlanmamış!")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }

    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            return True
        else:
            print(f"❌ Telegram API hatası: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Telegram gönderim hatası: {e}")
        return False


def main():
    print(f"🤖 Haber botu başlatıldı - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Çevre değişkenlerini kontrol et
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("⚠️  UYARI: TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID ayarlanmamış!")
        print("   Yerel test için .env dosyası oluşturun veya ortam değişkenlerini ayarlayın.")

    # Daha önce gönderilenleri yükle
    sent_links = load_sent_news()
    print(f"📚 Kayıtlı haber sayısı: {len(sent_links)}")

    new_count = 0

    # Her RSS kaynağını tara
    for source in RSS_SOURCES:
        print(f"\n🔍 {source['name']} kontrol ediliyor...")
        entries = fetch_rss_feed(source)

        for entry in entries:
            link = entry["link"]

            # Zaten gönderilmiş mi kontrol et
            if link in sent_links:
                continue

            # Yeni haber - Telegram'a gönder
            message = format_message(entry)
            if send_to_telegram(message):
                sent_links.add(link)
                new_count += 1
                print(f"✅ Gönderildi: {entry['title'][:60]}...")
            else:
                print(f"❌ Gönderilemedi: {entry['title'][:60]}...")

    # Güncellenmiş listeyi kaydet
    if new_count > 0:
        save_sent_news(sent_links)
        print(f"\n💾 {new_count} yeni haber eklendi, sent_news.json güncellendi.")
    else:
        print("\n📭 Yeni haber bulunamadı.")

    print(f"\n✨ İşlem tamamlandı - Toplam {new_count} yeni haber gönderildi.")


if __name__ == "__main__":
    main()