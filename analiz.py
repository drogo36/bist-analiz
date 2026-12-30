#!/usr/bin/env python3
"""BIST Pusula: fiyat ve haberden tek sayfalık uygulama üretir (rapor.html).
Emir göndermez. Yatırım tavsiyesi değildir."""
import json, re, subprocess, time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote

# Hisse eklemek için: "KOD": "Haberlerde aranacak ad",
HISSELER = {
    "AKBNK": "Akbank", "ARCLK": "Arçelik", "ASELS": "Aselsan", "BIMAS": "BİM Mağazalar",
    "DOHOL": "Doğan Holding", "EKGYO": "Emlak Konut", "ENKAI": "Enka İnşaat", "EREGL": "Erdemir",
    "FROTO": "Ford Otosan", "GARAN": "Garanti BBVA", "HALKB": "Halkbank", "ISCTR": "İş Bankası",
    "KCHOL": "Koç Holding", "KRDMD": "Kardemir", "MGROS": "Migros", "PETKM": "Petkim",
    "PGSUS": "Pegasus", "SAHOL": "Sabancı Holding", "SASA": "Sasa Polyester", "SISE": "Şişecam",
    "TAVHL": "TAV Havalimanları", "TCELL": "Turkcell", "THYAO": "Türk Hava Yolları",
    "TOASO": "Tofaş", "TTKOM": "Türk Telekom", "TUPRS": "Tüpraş", "ULKER": "Ülker",
    "VAKBN": "VakıfBank", "YKBNK": "Yapı Kredi",
}
UFUK = 10          # karne: kaç işlem günü sonrası ölçülür
GUCLU, ZAYIF = 70, 45
TR = timezone(timedelta(hours=3))
KLASOR = Path(__file__).resolve().parent
OLUMLU = ["rekor", "kâr art", "karını art", "yükseliş", "yükseldi", "anlaşma", "sözleşme",
          "sipariş", "temettü", "geri alım", "büyüme", "ihale kazan"]
OLUMSUZ = ["zarar", "düşüş", "düştü", "geriledi", "soruşturma", "ceza", "dava", "iflas",
           "grev", "yangın", "iptal", "kâr azal"]


def indir(url):
    for deneme in range(3):
        try:
            return subprocess.run(["curl", "-sfL", "--max-time", "30", "-A", "Mozilla/5.0", url],
                                  capture_output=True, check=True).stdout
        except subprocess.CalledProcessError:
            if deneme == 2:
                raise
            time.sleep(3 * (deneme + 1))


def fiyatlar(sembol):
    """[(gün, yüksek, düşük, kapanış, hacim)] - yalnızca bitmiş seanslar."""
    r = json.loads(indir(f"https://query1.finance.yahoo.com/v8/finance/chart/{sembol}.IS"
                         "?range=2y&interval=1d"))["chart"]["result"][0]
    q, simdi, sonuc = r["indicators"]["quote"][0], datetime.now(TR), []
    for t, y, d, k, h in zip(r["timestamp"], q["high"], q["low"], q["close"], q["volume"]):
        gun = datetime.fromtimestamp(t, TR).date()
        if k and not (gun == simdi.date() and (simdi.hour, simdi.minute) < (18, 30)):
            sonuc.append((gun.isoformat(), y or k, d or k, k, h or 0))
    return sonuc


def kucult(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def ton(baslik):
    b = kucult(baslik)
    var = lambda liste: any(re.search(r"(?<!\w)" + re.escape(k), b) for k in liste)
    return var(OLUMLU) - var(OLUMSUZ)


def haberler(kod, ad):
    sorgu = quote(f'"{ad}" OR {kod} hisse when:7d')
    kok = ET.fromstring(indir(f"https://news.google.com/rss/search?q={sorgu}&hl=tr&gl=TR&ceid=TR:tr"))
    liste = []
    for i in kok.iter("item"):
        baslik, link = i.findtext("title", ""), i.findtext("link", "")
        try:
            zaman = parsedate_to_datetime(i.findtext("pubDate", ""))
        except (TypeError, ValueError):
            continue
        if baslik and link.startswith("https://"):
            liste.append((zaman, baslik, link))
    liste.sort(key=lambda x: x[0], reverse=True)
    return [dict(t=z.astimezone(TR).strftime("%d.%m"), b=b, l=l, s=ton(b)) for z, b, l in liste[:6]]


def puan(k, endeks, i):
    """0-100 güç puanı; yalnızca i gününe kadar olan veriyi kullanır. endeks k ile hizalı."""
    ort = lambda n: sum(k[i - n + 1:i + 1]) / n
    goreli = lambda n: (k[i] / k[i - n]) - (endeks[i] / endeks[i - n])
    fark = [k[j] - k[j - 1] for j in range(i - 13, i + 1)]
    art, az = sum(f for f in fark if f > 0), -sum(f for f in fark if f < 0)
    rsi = 100 * art / (art + az) if art + az else 50
    maddeler = [
        (15, k[i] > ort(20), "20 günlük ortalamanın üstünde", "20 günlük ortalamanın altında"),
        (20, ort(20) > ort(50), "Kısa vadeli trend yukarı", "Kısa vadeli trend aşağı"),
        (20, k[i] > ort(100), "100 günlük ortalamanın üstünde", "100 günlük ortalamanın altında"),
        (20, goreli(21) > 0, "Son 1 ayda BIST 100'den güçlü", "Son 1 ayda BIST 100'den zayıf"),
        (15, goreli(63) > 0, "Son 3 ayda BIST 100'den güçlü", "Son 3 ayda BIST 100'den zayıf"),
        (10, 45 <= rsi <= 70, f"Momentum dengeli (RSI {rsi:.0f})",
         f"Aşırı yükselmiş (RSI {rsi:.0f})" if rsi > 70 else f"Momentum zayıf (RSI {rsi:.0f})"),
    ]
    return sum(a for a, ok, _, _ in maddeler if ok), [[bool(ok), e if ok else h] for _, ok, e, h in maddeler], rsi


def incele(kod, ad, endeks_harita):
    v = [x for x in fiyatlar(kod) if x[0] in endeks_harita]
    if len(v) < 130:
        raise ValueError("yetersiz veri")
    gun, k = [x[0] for x in v], [x[3] for x in v]
    e = [endeks_harita[g] for g in gun]
    i = len(k) - 1
    p, nedenler, rsi = puan(k, e, i)
    onceki = puan(k, e, i - 1)[0]
    atr = sum(max(v[j][1] - v[j][2], abs(v[j][1] - k[j - 1]), abs(v[j][2] - k[j - 1]))
              for j in range(i - 13, i + 1)) / 14
    ort_hacim = sum(x[4] for x in v[i - 20:i]) / 20
    hacim = v[i][4] / ort_hacim if ort_hacim else 0
    zirve = max(x[1] for x in v[-250:])
    degisim = (k[i] / k[i - 1] - 1) * 100
    uyari = []
    if hacim >= 2:
        uyari.append(f"Hacim normalin {hacim:.1f} katı")
    if abs(degisim) >= 5:
        uyari.append(f"Sert hareket: %{degisim:+.1f}")
    if rsi > 75:
        uyari.append("Aşırı yükselmiş, geri çekilme riski")
    if k[i] >= zirve * 0.97:
        uyari.append("1 yılın zirvesine çok yakın")
    # karne örnekleri: (puan, UFUK gün sonra BIST 100'e göre fark %)
    karne = [(puan(k, e, j)[0], ((k[j + UFUK] / k[j]) - (e[j + UFUK] / e[j])) * 100)
             for j in range(100, len(k) - UFUK)]
    try:
        h = haberler(kod, ad)
    except Exception:
        h = None
    return dict(kod=kod, ad=ad, gun=gun[i], fiyat=round(k[i], 2), gunluk=round(degisim, 2),
                ay=round((k[i] / k[i - 21] - 1) * 100, 1), puan=p, fark=p - onceki, onceki=onceki,
                nedenler=nedenler, uyari=uyari, stop=round(max(k[i] - 2 * atr, 0), 2),
                seri=[round(x, 2) for x in k[-90:]], haber=h,
                karne=ozet([x for x in karne if x[0] >= GUCLU])), karne


def ozet(ornek):
    if not ornek:
        return dict(n=0, oran=None, ort=None)
    f = [x[1] for x in ornek]
    return dict(n=len(f), oran=round(100 * sum(x > 0 for x in f) / len(f)), ort=round(sum(f) / len(f), 2))


def topla():
    endeks = fiyatlar("XU100")
    harita, ek = {x[0]: x[3] for x in endeks}, [x[3] for x in endeks]
    hisseler, ornekler, hatalar = [], [], []
    with ThreadPoolExecutor(4) as havuz:
        isler = {kod: havuz.submit(incele, kod, ad, harita) for kod, ad in HISSELER.items()}
        for kod, i in isler.items():
            try:
                h, o = i.result()
                hisseler.append(h)
                ornekler += o
            except Exception as hata:
                hatalar.append(kod)
                print(f"{kod} alınamadı: {type(hata).__name__}")
    if not hisseler:
        raise SystemExit("Hiç hisse verisi alınamadı.")
    hisseler.sort(key=lambda x: (-x["puan"], -x["ay"]))
    ort50 = sum(ek[-50:]) / 50
    ustunde = sum(x["seri"][-1] > sum(x["seri"][-50:]) / 50 for x in hisseler)
    return dict(
        zaman=datetime.now(TR).strftime("%d.%m.%Y %H:%M"), ufuk=UFUK, guclu=GUCLU, zayif=ZAYIF,
        endeks=dict(deger=round(ek[-1]), gunluk=round((ek[-1] / ek[-2] - 1) * 100, 2),
                    yukari=ek[-1] > ort50, genislik=round(100 * ustunde / len(hisseler))),
        karne=dict(guclu=ozet([x for x in ornekler if x[0] >= GUCLU]),
                   zayif=ozet([x for x in ornekler if x[0] < ZAYIF]), hepsi=ozet(ornekler)),
        hisseler=hisseler, hatalar=hatalar)


def main():
    veri = topla()
    sablon = (KLASOR / "sablon.html").read_text(encoding="utf-8")
    gomulu = json.dumps(veri, ensure_ascii=False).replace("<", "\\u003c")
    (KLASOR / "rapor.html").write_text(sablon.replace("/*VERI*/null", gomulu), encoding="utf-8")
    haberli = sum(bool(x["haber"]) for x in veri["hisseler"])
    print(f"Hisse: {len(veri['hisseler'])}, haberi gelen: {haberli}, alınamayan: {veri['hatalar']}")
    print("Endeks:", veri["endeks"])
    print("Karne:", veri["karne"])
    print("İlk 5:", [(x["kod"], x["puan"]) for x in veri["hisseler"][:5]])


if __name__ == "__main__":
    main()
