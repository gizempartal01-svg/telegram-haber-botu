import os
import re
import sys
import json
import time
import html
import calendar
import feedparser
from urllib.parse import quote
import requests

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")

# Sırayla denenir: ilki çalışmazsa sonrakine geçilir
MODELLER = [
    "z-ai/glm-5.3:free",
    "~z-ai/glm-latest:free",
    "openrouter/free",
]

def google_haber(sorgu, dil, ulke):
    """Google Haberler aramasını (son 1 gün) RSS adresine çevirir."""
    return (f"https://news.google.com/rss/search?q={quote(sorgu + ' when:1d')}"
            f"&hl={dil}&gl={ulke}&ceid={ulke}:{dil}")


RSS_FEEDS = {
    "Deniz Kazaları (TR)": google_haber(
        '"gemi kazası" OR "deniz kazası" OR "gemi battı" OR "karaya oturdu" OR "gemide yangın"',
        "tr", "TR"),
    "Deniz Kazaları (Global)": google_haber(
        '"ship collision" OR "vessel sinks" OR "ship fire" OR "ran aground" OR "capsized vessel"',
        "en", "US"),
    "Ticari Denizcilik (TR)": "https://www.denizhaber.net/rss",
    "Ticari Denizcilik (Global)": "https://splash247.com/feed/",
    "Liman & Lojistik": "https://www.porttechnology.org/feed/",
    "Yatçılık (Yachting)": "https://superyachttimes.com/news.rss",
    "Denizcilik Ekonomisi": "https://seatrade-maritime.com/rss.xml",
    "Denizcilik Hukuku (Maritime Law)": "https://gcaptain.com/feed/",
}

HUKUK_KATEGORISI = "Denizcilik Hukuku (Maritime Law)"
HUKUK_KELIMELERI = [
    "law", "legal", "imo", "unclos", "court", "sanction", "arbitration",
    "regulation", "convention", "liability", "arrest", "claim", "dispute",
    "hukuk", "sözleşme", "yaptırım", "tahkim", "mahkeme",
]
# Tam kelime eşleşmesi (İngilizce ekler: s, ed): "law" artık "lawn" ile eşleşmez
HUKUK_DESENI = re.compile(
    r"\b(" + "|".join(HUKUK_KELIMELERI) + r")(s|ed)?\b", re.IGNORECASE
)

SENT_FILE = "sent_news.json"
HABER_SAYISI = 3  # her çalışmada kategori başına en fazla gönderim
EN_ESKI_SAAT = 48  # bundan eski haberler gönderilmez


def load_sent():
    try:
        with open(SENT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_sent(sent_list):
    with open(SENT_FILE, "w", encoding="utf-8") as f:
        json.dump(sent_list[-800:], f, ensure_ascii=False, indent=2)


def temizle(metin):
    """RSS özetindeki HTML etiketlerini ve fazla boşlukları siler."""
    metin = re.sub(r"<[^>]+>", " ", metin)
    return " ".join(html.unescape(metin).split())


def haberleri_getir(feed_url):
    res = requests.get(feed_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    res.raise_for_status()
    entries = feedparser.parse(res.content).entries
    sinir = time.time() - EN_ESKI_SAAT * 3600
    yeniler = []
    for e in entries:
        tarih = e.get("published_parsed") or e.get("updated_parsed")
        zaman = calendar.timegm(tarih) if tarih else time.time()
        if zaman >= sinir:
            yeniler.append((zaman, e))
    # En yeni haber en önce
    yeniler.sort(key=lambda x: x[0], reverse=True)
    return [e for _, e in yeniler]


def ozetle_ve_cevir(kategori, title, summary):
    yedek = (title, summary[:350])
    if not OPENROUTER_API_KEY:
        print("Uyarı: OPENROUTER_API_KEY yok, haber çevrilmeden gönderilecek.")
        return yedek

    prompt = (
        "Sen uzman bir denizcilik, liman işletmeciliği ve deniz hukuku editörüsün. "
        f"Kategori: {kategori}. Aşağıdaki haberi Türkçeye çevir ve profesyonel şekilde özetle. "
        "Sadece aşağıdaki formatı kullan, başka hiçbir giriş veya açıklama yazma:\n"
        "BASLIK: <Türkçe net ve dikkat çekici başlık>\n"
        "OZET: <En fazla 3 cümlelik, sektör terimlerine uygun akıcı Türkçe özet>\n\n"
        f"Haber Başlığı: {title}\n"
        f"Haber Özeti: {summary[:1500]}"
    )

    for model in MODELLER:
        try:
            res = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                },
                timeout=60,
            )
            if res.status_code != 200:
                print(f"OpenRouter hatası ({model}): {res.status_code} {res.text[:200]}")
                continue

            text = res.json()["choices"][0]["message"]["content"] or ""
            # Model **BASLIK:** yazsa veya özet alt satıra geçse de yakalanır
            text = text.replace("*", "")
            eslesme = re.search(
                r"BA[SŞ]LIK\s*:\s*(.+?)\s*[OÖ]ZET\s*:\s*(.+)", text, re.DOTALL
            )
            if eslesme:
                return eslesme.group(1).strip(), eslesme.group(2).strip()
            print(f"Beklenmeyen cevap formatı ({model})")
        except Exception as e:
            print(f"Çeviri hatası ({model}): {e}")

    return yedek


def send_telegram(kategori, baslik, ozet, link):
    """Mesaj gerçekten gittiyse True döner."""
    mesaj = (
        f"⚓ <b>[{html.escape(kategori)}]</b>\n\n"
        f"📰 <b>{html.escape(baslik)}</b>\n\n"
        f"📝 {html.escape(ozet)}\n\n"
        f"🔗 <a href=\"{html.escape(link)}\">Haberin Kaynağına Git</a>"
    )
    try:
        res = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": mesaj, "parse_mode": "HTML"},
            timeout=20,
        )
        if res.status_code == 200:
            return True
        print(f"Telegram hatası: {res.status_code} {res.text[:200]}")
    except Exception as e:
        # Hata metninde token görünmesin diye sadece hata tipi yazılır
        print(f"Telegram bağlantı hatası: {type(e).__name__}")
    return False


def main():
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        sys.exit("TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tanımlı değil.")

    sent = load_sent()
    yeni_gonderilen = 0

    for kategori, feed_url in RSS_FEEDS.items():
        try:
            entries = haberleri_getir(feed_url)
        except Exception as e:
            print(f"RSS okuma hatası ({kategori}): {e}")
            continue
        print(f"{kategori}: {len(entries)} haber bulundu")

        # Önce filtrele, sonra ilk 3'ü al
        if kategori == HUKUK_KATEGORISI:
            entries = [
                e for e in entries
                if HUKUK_DESENI.search(temizle(e.get("title", "") + " " + e.get("summary", "")))
            ]

        # Daha önce gönderilenleri çıkar, sonra sınırı uygula
        entries = [e for e in entries if e.get("link") not in sent]

        for entry in entries[:HABER_SAYISI]:
            link = entry.get("link", "")
            if not link or link in sent:
                continue

            title = temizle(entry.get("title", ""))
            summary = temizle(entry.get("summary", ""))

            tr_baslik, tr_ozet = ozetle_ve_cevir(kategori, title, summary)
            if send_telegram(kategori, tr_baslik, tr_ozet, link):
                sent.append(link)
                save_sent(sent)
                yeni_gonderilen += 1
            time.sleep(4)

    save_sent(sent)
    print(f"Toplam {yeni_gonderilen} yeni haber gönderildi.")


if __name__ == "__main__":
    main()
