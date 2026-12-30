#!/usr/bin/env python3
"""BIST analiz raporu: fiyat + haber. Emir göndermez, karar senindir. Yatırım tavsiyesi değildir."""
import html, json, os, re, subprocess, webbrowser
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

# Takip ettiğin hisseler: kod ve haberlerde aranacak ad
HISSELER = {"THYAO": "Türk Hava Yolları", "ASELS": "Aselsan", "BIMAS": "BİM Mağazalar",
            "KCHOL": "Koç Holding", "TUPRS": "Tüpraş", "EREGL": "Erdemir",
            "AKBNK": "Akbank", "SISE": "Şişecam", "TCELL": "Turkcell", "FROTO": "Ford Otosan"}
OLUMLU = ["rekor", "kâr art", "karını art", "yükseliş", "yükseldi", "anlaşma", "sözleşme imza",
          "yeni sipariş", "temettü", "geri alım", "hedef fiyat yükselt", "büyüme", "ihale kazan"]
OLUMSUZ = ["zarar", "düşüş", "düştü", "geriledi", "soruşturma", "ceza", "dava", "iflas",
           "hedef fiyat düşür", "grev", "yangın", "iptal", "kâr azal"]
TR = timezone(timedelta(hours=3))
KLASOR = Path(os.path.dirname(os.path.abspath(__file__)))


def indir(url):
    return subprocess.run(["curl", "-sfL", "--max-time", "30", "-A", "Mozilla/5.0", url],
                          capture_output=True, check=True).stdout


def fiyatlar(kod):
    r = json.loads(indir(f"https://query1.finance.yahoo.com/v8/finance/chart/{kod}.IS"
                         "?range=2y&interval=1d"))["chart"]["result"][0]
    simdi, sonuc = datetime.now(TR), []
    for t, k in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        gun = datetime.fromtimestamp(t, TR).date()
        if k and not (gun == simdi.date() and (simdi.hour, simdi.minute) < (18, 30)):
            sonuc.append((gun, k))
    return sonuc


def haberler(kod, ad):
    sorgu = quote(f'"{ad}" OR {kod} hisse when:7d')
    kok = ET.fromstring(indir(f"https://news.google.com/rss/search?q={sorgu}&hl=tr&gl=TR&ceid=TR:tr"))
    liste = []
    for i in kok.iter("item"):
        baslik, link = i.findtext("title", ""), i.findtext("link", "")
        if baslik and link.startswith("https://"):
            liste.append((i.findtext("pubDate", ""), baslik, link))
    from email.utils import parsedate_to_datetime
    liste.sort(key=lambda x: parsedate_to_datetime(x[0]) if x[0] else datetime.min.replace(tzinfo=timezone.utc),
               reverse=True)
    return liste[:8]


def kucult(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def haber_puani(baslik):
    b = kucult(baslik)
    var = lambda liste: any(re.search(r"(?<!\w)" + re.escape(k), b) for k in liste)
    return var(OLUMLU) - var(OLUMSUZ)


def rsi(k, n=14):
    fark = [b - a for a, b in zip(k[-n - 1:], k[-n:])]
    art, az = sum(f for f in fark if f > 0), -sum(f for f in fark if f < 0)
    return 100 * art / (art + az) if art + az else 50


def teknik(k):
    """-3 ile +3 arası puan."""
    o20, o50 = sum(k[-20:]) / 20, sum(k[-50:]) / 50
    isaret = lambda x: 1 if x > 0 else -1
    return isaret(k[-1] - o20) + isaret(o20 - o50) + isaret(k[-1] - k[-21])


def gecmis_isabet(k):
    """Teknik puan olumluyken 5 gün sonra yükselme oranı ve herhangi bir günün oranı."""
    olumlu, hepsi = [], []
    for i in range(50, len(k) - 5):
        yukseldi = k[i + 5] > k[i]
        hepsi.append(yukseldi)
        if teknik(k[:i + 1]) >= 2:
            olumlu.append(yukseldi)
    oran = lambda x: round(100 * sum(x) / len(x)) if x else None
    return oran(olumlu), oran(hepsi), len(olumlu)


def analiz(kod, ad):
    veri = fiyatlar(kod)
    k = [x for _, x in veri]
    if len(k) < 60:
        raise ValueError("yetersiz fiyat verisi")
    try:
        h = haberler(kod, ad)
    except Exception:
        h = None
    puan = teknik(k)
    haber = sum(haber_puani(b) for _, b, _ in h) if h else 0
    toplam = puan + max(-2, min(2, haber))
    gorunum = "Olumlu" if toplam >= 2 else "Olumsuz" if toplam <= -2 else "Kararsız"
    return dict(kod=kod, ad=ad, gun=veri[-1][0], fiyat=k[-1], hafta=(k[-1] / k[-6] - 1) * 100,
                ay=(k[-1] / k[-22] - 1) * 100, rsi=rsi(k), teknik=puan, haber=haber,
                gorunum=gorunum, toplam=toplam, haberler=h, isabet=gecmis_isabet(k))


def isabet_yazisi(x):
    olumlu, genel, n = x["isabet"]
    if olumlu is None or n < 20:
        return "Geçmiş isabet için yeterli örnek yok."
    ek = "Sinyal anlamlı bir üstünlük göstermemiş." if olumlu - genel < 5 else "Geçmişte normalden sık yükselmiş."
    return (f"Teknik puan güçlüyken 5 gün sonra yükselme: %{olumlu} ({n} gün). "
            f"Herhangi bir günde: %{genel}. {ek}")


def rapor(sonuclar, hatalar):
    renk = {"Olumlu": "#137333", "Olumsuz": "#b3261e", "Kararsız": "#6b6b6b"}
    e = html.escape
    p = ['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
         "<title>BIST Analiz</title><style>body{font:16px/1.6 -apple-system,sans-serif;max-width:760px;"
         "margin:40px auto;padding:0 16px;background:#f6f6f4;color:#1d1d1d}section{background:#fff;"
         "border-radius:12px;padding:24px;margin:24px 0}h2{margin:0}li{margin:8px 0}</style>",
         f"<h1>BIST Analiz</h1><p>{datetime.now(TR):%d.%m.%Y %H:%M}. Bu bir tahmin aracıdır, "
         "garanti vermez. Haber puanı yalnızca başlıktaki kelimelere bakar; haberi okumadan güvenme.</p>"]
    if hatalar:
        p.append(f"<p><b>Alınamayan hisseler:</b> {e(', '.join(hatalar))}</p>")
    for x in sonuclar:
        p.append(f'<section><h2>{x["kod"]} · <span style="color:{renk[x["gorunum"]]}">{x["gorunum"]}</span></h2>'
                 f'<p>{e(x["ad"])} · {x["fiyat"]:.2f} TL ({x["gun"]:%d.%m.%Y} kapanışı)<br>'
                 f'1 hafta: %{x["hafta"]:+.1f} · 1 ay: %{x["ay"]:+.1f} · RSI: {x["rsi"]:.0f}<br>'
                 f'Teknik puan: {x["teknik"]:+d} / 3 · Haber puanı: {x["haber"]:+d}</p>'
                 f"<p><small>{e(isabet_yazisi(x))}</small></p><ul>")
        if x["haberler"] is None:
            p.append("<li><b>Haberler indirilemedi</b>; görünüm yalnızca fiyata dayanıyor.</li>")
        elif not x["haberler"]:
            p.append("<li>Son 7 günde haber bulunamadı.</li>")
        for _, baslik, link in x["haberler"] or []:
            p.append(f'<li><a href="{e(link)}">{e(baslik)}</a></li>')
        p.append("</ul></section>")
    return "".join(p)


def main():
    sonuclar, hatalar = [], []
    for kod, ad in HISSELER.items():
        print(f"{kod} inceleniyor...")
        try:
            sonuclar.append(analiz(kod, ad))
        except Exception as hata:
            hatalar.append(kod)
            print(f"  alınamadı: {type(hata).__name__}")
    if not sonuclar:
        raise SystemExit("Hiç veri alınamadı. İnterneti kontrol et.")
    sonuclar.sort(key=lambda x: x["toplam"], reverse=True)
    yol = KLASOR / "rapor.html"
    yol.write_text(rapor(sonuclar, hatalar), encoding="utf-8")
    print(f"\nRapor hazır: {yol}")
    webbrowser.open(yol.as_uri())


if __name__ == "__main__":
    main()
