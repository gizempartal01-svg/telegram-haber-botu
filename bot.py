import os
import json
import time
import feedparser
import requests

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")

def build_url(*parts):
    clean = [p.replace("https://", "").replace("http://", "").strip("/") for p in parts if p != ""]
    suffix = "/" if parts and parts[-1] == "" else ""
    return "https:" + "//" + "/".join(clean) + suffix

RSS_FEEDS = {
    "Ticari Denizcilik (TR)": build_url("www.denizhaber.net", "rss"),
    "Ticari Denizcilik (Global)": build_url("splash247.com", "feed", ""),
    "Liman & Lojistik": build_url("www.porttechnology.org", "feed", ""),
    "Yatçılık (Yachting)": build_url("superyachttimes.com", "news.rss"),
    "Denizcilik Ekonomisi": build_url("seatrade-maritime.com", "rss.xml"),
    "Denizcilik Hukuku (Maritime Law)": build_url("gcaptain.com", "feed", "")
}

HUKUK_KELIMELERI = [
    "law", "legal", "imo", "unclos", "court", "sanction", "arbitration",
    "regulation", "maritime law", "convention", "liability", "arrest",
    "claim", "dispute", "hukuk", "sözleşme", "yaptırım", "tahkim", "mahkeme"
]

SENT_FILE = "sent_news.json"

def load_sent():
    if os.path.exists(SENT_FILE):
        with open(SENT_FILE, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
                if isinstance(data, list):
                    return data
                if isinstance(data, dict):
                    return list(data.keys())
            except Exception:
                return []
    return []

def save_sent(sent_list):
    with open(SENT_FILE, "w", encoding="utf-8") as f:
        json.dump(sent_list[-800:], f, ensure_ascii=False, indent=2)

def ozetle_ve_cevir(kategori, title, summary):
    if not OPENROUTER_API_KEY:
        return title, summary[:350]

    prompt = (
        f"Sen uzman bir denizcilik, liman işletmeciliği ve deniz hukuku editörüsün. "
        f"Kategori: {kategori}. Aşağıdaki haberi Türkçeye çevir ve profesyonel şekilde özetle. "
        f"Sadece aşağıdaki formatı kullan, başka hiçbir giriş veya açıklama yazma:\n"
        f"BASLIK: <Türkçe net ve dikkat çekici başlık>\n"
        f"OZET: <En fazla 3 cümlelik, sektör terimlerine uygun akıcı Türkçe özet>\n\n"
        f"Haber Başlığı: {title}\n"
        f"Haber Özeti: {summary[:1500]}"
    )

    api_url = build_url("openrouter.ai", "api", "v1", "chat", "completions")
    try:
        res = requests.post(
            api_url,
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "z-ai/glm-5.3:free",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3
            },
            timeout=35
        )
        data = res.json()
        text = data["choices"][0]["message"]["content"].strip()
        tr_baslik = title
        tr_ozet = text
        for line in text.splitlines():
            if line.startswith("BASLIK:"):
                tr_baslik = line.replace("BASLIK:", "").strip()
            elif line.startswith("OZET:"):
                tr_ozet = line.replace("OZET:", "").strip()
        return tr_baslik, tr_ozet
    except Exception:
        return title, summary[:350]

def send_telegram(kategori, baslik, ozet, link):
    mesaj = (
        f"⚓ <b>[{kategori}]</b>\n\n"
        f"📰 <b>{baslik}</b>\n\n"
        f"📝 {ozet}\n\n"
        f"🔗 <a href='{link}'>Haberin Kaynağına Git</a>"
    )
    tg_url = build_url("api.telegram.org", f"bot{TELEGRAM_BOT_TOKEN}", "sendMessage")
    try:
        requests.post(
            tg_url,
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": mesaj,
                "parse_mode": "HTML",
                "disable_web_page_preview": False
            },
            timeout=20
        )
    except Exception as e:
        print(f"Telegram hatası: {e}")

def main():
    sent = load_sent()
    yeni_gonderilen = 0

    for kategori, feed_url in RSS_FEEDS.items():
        try:
            feed = feedparser.parse(feed_url)
        except Exception as e:
            print(f"RSS okuma hatası ({kategori}): {e}")
            continue

        for entry in feed.entries[:3]:
            link = entry.get("link", "")
            if not link or link in sent:
                continue

            title = entry.get("title", "")
            summary = entry.get("summary", entry.get("description", ""))

            if kategori == "Denizcilik Hukuku (Maritime Law)":
                metin = (title + " " + summary).lower()
                if not any(k in metin for k in HUKUK_KELIMELERI):
                    continue

            tr_baslik, tr_ozet = ozetle_ve_cevir(kategori, title, summary)
            send_telegram(kategori, tr_baslik, tr_ozet, link)
            sent.append(link)
            yeni_gonderilen += 1
            time.sleep(4)

    save_sent(sent)
    print(f"Toplam {yeni_gonderilen} yeni haber özetlenip kanala gönderildi.")

if __name__ == "__main__":
    main()
