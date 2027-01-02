#!/usr/bin/env python3
"""BIST Pusula: fiyat ve haberden tek sayfalık uygulama üretir (rapor.html).
Emir göndermez. Yatırım tavsiyesi değildir."""
import json, re, subprocess, time
from bisect import bisect_right
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote

# Eklemek için ilgili gruba "Yahoo sembolü": "Ad" yaz.
BIST = {
    "AKBNK": "Akbank", "ARCLK": "Arçelik", "ASELS": "Aselsan", "BIMAS": "BİM Mağazalar",
    "DOHOL": "Doğan Holding", "EKGYO": "Emlak Konut", "ENKAI": "Enka İnşaat", "EREGL": "Erdemir",
    "FROTO": "Ford Otosan", "GARAN": "Garanti BBVA", "HALKB": "Halkbank", "ISCTR": "İş Bankası",
    "KCHOL": "Koç Holding", "KRDMD": "Kardemir", "MGROS": "Migros", "PETKM": "Petkim",
    "PGSUS": "Pegasus", "SAHOL": "Sabancı Holding", "SASA": "Sasa Polyester", "SISE": "Şişecam",
    "TAVHL": "TAV Havalimanları", "TCELL": "Turkcell", "THYAO": "Türk Hava Yolları",
    "TOASO": "Tofaş", "TTKOM": "Türk Telekom", "TUPRS": "Tüpraş", "ULKER": "Ülker",
    "VAKBN": "VakıfBank", "YKBNK": "Yapı Kredi",
    "AEFES": "Anadolu Efes",
    "AGHOL": "AG Anadolu Grubu",
    "AKSA": "Aksa Akrilik",
    "AKSEN": "Aksa Enerji",
    "ALARK": "Alarko Holding",
    "ASTOR": "Astor Enerji",
    "BRSAN": "Borusan Boru",
    "BRYAT": "Borusan Yatırım",
    "CCOLA": "Coca-Cola İçecek",
    "CIMSA": "Çimsa",
    "DOAS": "Doğuş Otomotiv",
    "ECILC": "Eczacıbaşı İlaç",
    "EGEEN": "Ege Endüstri",
    "ENJSA": "Enerjisa",
    "GESAN": "Girişim Elektrik",
    "GUBRF": "Gübretaş",
    "HEKTS": "Hektaş",
    "ISMEN": "İş Yatırım",
    "KONTR": "Kontrolmatik",
    "MAVI": "Mavi Giyim",
    "MIATK": "Mia Teknoloji",
    "ODAS": "Odaş Elektrik",
    "OTKAR": "Otokar",
    "OYAKC": "Oyak Çimento",
    "SMRTG": "Smart Güneş",
    "SOKM": "Şok Marketler",
    "TKFEN": "Tekfen Holding",
    "TSKB": "TSKB",
    "TTRAK": "Türk Traktör",
    "VESTL": "Vestel",
    "VESBE": "Vestel Beyaz Eşya",
    "ZOREN": "Zorlu Enerji",
    "AKFGY": "Akfen GYO",
    "ISGYO": "İş GYO",
    "LOGO": "Logo Yazılım",
    "TRGYO": "Torunlar GYO",
    "SKBNK": "Şekerbank",
    "ALBRK": "Albaraka Türk",
    "CLEBI": "Çelebi Hava Servisi",
    "DOCO": "DO & CO",
    "KCAER": "Kocaer Çelik",
    "CWENE": "CW Enerji",
    "YEOTK": "Yeo Teknoloji",
    "EUPWR": "Europower Enerji",
    "REEDR": "Reeder Teknoloji",
    "TABGD": "TAB Gıda",
    "AGROT": "Agrotech",
    "OBAMS": "Oba Makarna",
}
GRUPLAR = {
    "BIST": {k + ".IS": v for k, v in BIST.items()},
    "ABD": {"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "Nvidia", "GOOGL": "Alphabet", "AMZN": "Amazon",
            "META": "Meta", "TSLA": "Tesla", "AVGO": "Broadcom", "AMD": "AMD", "NFLX": "Netflix",
            "INTC": "Intel", "ORCL": "Oracle", "CRM": "Salesforce", "ADBE": "Adobe", "JPM": "JPMorgan",
            "BAC": "Bank of America", "V": "Visa", "MA": "Mastercard", "BRK-B": "Berkshire Hathaway",
            "XOM": "ExxonMobil", "CVX": "Chevron", "JNJ": "Johnson & Johnson", "PFE": "Pfizer",
            "LLY": "Eli Lilly", "KO": "Coca-Cola", "PEP": "PepsiCo", "MCD": "McDonald's",
            "WMT": "Walmart", "COST": "Costco", "DIS": "Disney", "BA": "Boeing"},
    "Avrupa": {"ASML.AS": "ASML", "SAP.DE": "SAP", "SIE.DE": "Siemens", "VOW3.DE": "Volkswagen",
               "BMW.DE": "BMW", "MC.PA": "LVMH", "AIR.PA": "Airbus", "TTE.PA": "TotalEnergies",
               "NESN.SW": "Nestle", "NOVO-B.CO": "Novo Nordisk", "SHEL.L": "Shell", "AZN.L": "AstraZeneca"},
    "Asya": {"TSM": "TSMC", "7203.T": "Toyota", "6758.T": "Sony", "005930.KS": "Samsung",
             "0700.HK": "Tencent", "9988.HK": "Alibaba"},
    "Endeks": {"XU100.IS": "BIST 100", "^GSPC": "S&P 500", "^IXIC": "Nasdaq", "^DJI": "Dow Jones",
               "^GDAXI": "DAX", "^FTSE": "FTSE 100", "^FCHI": "CAC 40", "^STOXX50E": "Euro Stoxx 50",
               "^N225": "Nikkei 225", "^HSI": "Hang Seng"},
    "Emtia": {"GC=F": "Ons altın", "SI=F": "Gümüş", "BZ=F": "Brent petrol", "CL=F": "WTI petrol",
              "NG=F": "Doğal gaz", "HG=F": "Bakır", "ZW=F": "Buğday"},
    "Döviz": {"TRY=X": "Dolar/TL", "EURTRY=X": "Euro/TL", "GBPTRY=X": "Sterlin/TL", "EURUSD=X": "Euro/Dolar"},
    "Kripto": {"BTC-USD": "Bitcoin", "ETH-USD": "Ethereum", "SOL-USD": "Solana", "BNB-USD": "BNB",
               "XRP-USD": "XRP", "ADA-USD": "Cardano", "AVAX-USD": "Avalanche", "DOGE-USD": "Dogecoin",
               "DOT-USD": "Polkadot", "LINK-USD": "Chainlink", "TRX-USD": "Tron", "LTC-USD": "Litecoin",
               "BCH-USD": "Bitcoin Cash", "XLM-USD": "Stellar", "ATOM-USD": "Cosmos", "NEAR-USD": "Near",
               "SHIB-USD": "Shiba Inu", "ETC-USD": "Ethereum Classic", "FIL-USD": "Filecoin"},
}
# Haberi önceden indirilen çekirdek liste (hepsine haber indirmek kaynağı zorlar)
HABERLI = {sembol for liste in GRUPLAR.values() for sembol in liste}
_genis = json.loads((Path(__file__).resolve().parent / "liste.json").read_text(encoding="utf-8"))
for _kod, _ad in _genis["BIST"].items():
    GRUPLAR["BIST"].setdefault(_kod + ".IS", _ad)
for _kod, _ad in _genis["ABD"].items():
    GRUPLAR["ABD"].setdefault(_kod, _ad)
KIYAS = {"BIST": ("XU100.IS", "BIST 100"), "ABD": ("^GSPC", "S&P 500")}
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
    """(para birimi, [(gün, yüksek, düşük, kapanış, hacim, açılış)]) - yalnızca bitmiş seanslar."""
    r = json.loads(indir(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(sembol)}"
                         "?range=2y&interval=1d"))["chart"]["result"][0]
    m, q = r["meta"], r["indicators"]["quote"][0]
    fark = timedelta(seconds=m.get("gmtoffset", 0))
    yerel = lambda t: (datetime.fromtimestamp(t, timezone.utc) + fark).date()
    simdi = time.time()
    bitis = m.get("currentTradingPeriod", {}).get("regular", {}).get("end", 0)
    sonuc = {}
    for t, y, d, k, h, a in zip(r["timestamp"], q["high"], q["low"], q["close"], q["volume"], q["open"]):
        gun = yerel(t)
        if k and not (gun == yerel(simdi) and simdi < bitis):
            a = a or k
            sonuc[gun.isoformat()] = (gun.isoformat(), max(y or k, a, k), min(d or k, a, k), k, h or 0, a)
    return m.get("currency", ""), [sonuc[g] for g in sorted(sonuc)]


def getiriler(gunler, k):
    """Takvime göre % getiriler. Yeterli geçmiş yoksa None."""
    son = datetime.fromisoformat(gunler[-1]).date()

    def bazdan(hedef):
        h = hedef.isoformat()
        i = bisect_right(gunler, h) - 1
        if i < 0:  # geçmiş hedef günden en fazla 7 gün sonra başlıyorsa ilk fiyat
            if (datetime.fromisoformat(gunler[0]).date() - hedef).days > 7:
                return None
            i = 0
        elif (hedef - datetime.fromisoformat(gunler[i]).date()).days > 10:  # arada veri boşluğu
            return None
        return round((k[-1] / k[i] - 1) * 100, 2)

    return {"g": round((k[-1] / k[-2] - 1) * 100, 2), "h": bazdan(son - timedelta(days=7)),
            "a": bazdan(son - timedelta(days=30)), "u": bazdan(son - timedelta(days=91)),
            "yb": bazdan(son.replace(month=1, day=1) - timedelta(days=1)),
            "y": bazdan(son - timedelta(days=365))}


def tefas(yol, govde):
    cevap = subprocess.run(
        ["curl", "-s", "--max-time", "120", "-w", "\n%{http_code}", "-H", "Content-Type: application/json",
         "-H", "Accept: application/json", "--data", json.dumps(govde),
         "https://www.tefas.gov.tr/api/funds/" + yol], capture_output=True, text=True, check=True).stdout
    metin, durum = cevap.rsplit("\n", 1)
    if durum != "200" or not metin.lstrip().startswith(("{", "[")):
        raise OSError(f"TEFAS HTTP {durum}: {metin[:120]!r}")
    return json.loads(metin)


def kayitlar(x, anahtar):
    """Yanıtın içinde verilen alanı taşıyan sözlükleri bulur."""
    if isinstance(x, dict):
        if x.get(anahtar) not in (None, ""):
            yield x
        for v in x.values():
            yield from kayitlar(v, anahtar)
    elif isinstance(x, list):
        for v in x:
            yield from kayitlar(v, anahtar)


def tarih(x):
    x = str(x)
    if x.isdigit() and len(x) >= 10:
        return datetime.fromtimestamp(int(x[:10]), TR).date().isoformat()
    for bicim, n in (("%Y-%m-%d", 10), ("%d.%m.%Y", 10), ("%Y%m%d", 8)):
        try:
            return datetime.strptime(x[:n], bicim).date().isoformat()
        except ValueError:
            pass
    raise ValueError("tarih okunamadı: " + x)


def fon_penceresi(tip, bit, gun):
    """[bit-gun, bit] aralığındaki tüm fonların fiyatları (tek istek)."""
    govde = dict(fonTipi=tip, fonKodu=None, aramaMetni=None, fonTurKod=None, fonGrubu=None, sfonTurKod=None,
                 fonTurAciklama=None, kurucuKod=None, basTarih=(bit - timedelta(days=gun)).strftime("%Y%m%d"),
                 bitTarih=bit.strftime("%Y%m%d"), basSira=1, bitSira=100000, dil="TR", sFonTurKod="",
                 fonKod="", fonGrup="", fonUnvanTip="")
    for deneme in range(3):
        try:
            return list(kayitlar(tefas("fonGnlBlgSiraliGetir", govde), "fiyat"))
        except Exception as hata:
            son = hata
            time.sleep(15)
    print(f"TEFAS {tip} {bit} alınamadı: {str(son)[-200:]}")
    return []


def fonlar_yedekli():
    """TEFAS yanıt vermezse son başarılı fon listesi kullanılır; site fonsuz yayınlanmaz."""
    dosya = KLASOR / "onbellek" / "fonlar.json"
    fonlar, hatalar = fonlari_topla()
    eski = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else []
    for tur in ("Yatırım fonu", "Emeklilik fonu"):
        if tur in hatalar and (yedek := [f for f in eski if f["tur"] == tur]):
            fonlar += yedek
            hatalar.remove(tur)
            print(f"{tur}: TEFAS alınamadı, son başarılı veri kullanıldı")
    if fonlar:
        dosya.parent.mkdir(exist_ok=True)
        dosya.write_text(json.dumps(fonlar, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return fonlar, hatalar


def fonlari_topla():
    bugun = datetime.now(TR).date()
    # son 30 gün günlük; öncesi aylık noktalar ve getiri hesabı için gereken günler
    pencereler = [(bugun, 29), (bugun - timedelta(days=91), 7), (bugun.replace(month=1, day=1) - timedelta(days=1), 7),
                  (bugun - timedelta(days=365), 7)] + [(bugun - timedelta(days=30 * n), 7) for n in range(1, 12)]
    fonlar, hatalar = [], []
    for tip, tur in (("YAT", "Yatırım fonu"), ("EMK", "Emeklilik fonu")):
        seri, adlar = {}, {}
        for n, (bit, gun) in enumerate(pencereler):
            satirlar = fon_penceresi(tip, bit, gun)
            if not satirlar and n == 0:
                hatalar.append(tur)
                break
            if n:  # aylık noktalarda yalnız pencerenin son fiyatı tutulur
                son = {}
                for r in sorted(satirlar, key=lambda r: tarih(r["tarih"])):
                    son[r["fonKodu"]] = r
                satirlar = son.values()
            for r in satirlar:
                fiyat = float(r["fiyat"])
                if fiyat > 0:
                    seri.setdefault(r["fonKodu"], {})[tarih(r["tarih"])] = fiyat
                    adlar.setdefault(r["fonKodu"], r.get("fonUnvan") or r["fonKodu"])
            time.sleep(3)
        for kod, noktalar in seri.items():
            gun = sorted(noktalar)
            if len(gun) < 2 or (bugun - datetime.fromisoformat(gun[-1]).date()).days > 10:
                continue
            k = [noktalar[g] for g in gun]
            fonlar.append(dict(kod=kod, ad=adlar[kod], tur=tur, fon=True, grup="Fon", birim="TRY", gun=gun[-1],
                               fiyat=k[-1], get=getiriler(gun, k), destek=[], direnc=[], uyari=[],
                               mum=[[g, noktalar[g], noktalar[g], noktalar[g], noktalar[g], 0] for g in gun]))
    return fonlar, hatalar


# ABD Merkez Bankası'nın (St. Louis Fed) açık veri servisi FRED; anahtar istemez.
EKONOMI = [("DFF", "Fed faizi (%)", False), ("DGS10", "ABD 10 yıllık tahvil (%)", False),
           ("T10Y2Y", "ABD 10-2 yıl faiz farkı", False), ("CPIAUCSL", "ABD yıllık enflasyon (%)", True),
           ("UNRATE", "ABD işsizlik (%)", False), ("VIXCLS", "Korku endeksi (VIX)", False),
           ("ECBDFR", "Avrupa MB mevduat faizi (%)", False), ("DTWEXBGS", "Dolar endeksi (geniş)", False)]


def acik_veri(url):
    return subprocess.run(["curl", "-sSfL", "--max-time", "30", url],
                          capture_output=True, text=True, check=True).stdout


def ekonomi():
    sonuc = []
    baslangic = (datetime.now(TR) - timedelta(days=365 * 3)).date().isoformat()
    for kimlik, ad, yillik in EKONOMI:
        try:
            metin = acik_veri(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={kimlik}&cosd={baslangic}")
            seri = {}
            for satir in metin.splitlines()[1:]:
                g, _, d = satir.partition(",")
                if d.strip() not in ("", "."):
                    seri[g] = float(d)
            if yillik:  # endeksten yıllık değişim
                seri = {g: (d / seri[str(int(g[:4]) - 1) + g[4:]] - 1) * 100
                        for g, d in seri.items() if str(int(g[:4]) - 1) + g[4:] in seri}
            gun = sorted(seri)
            yil_once = str(int(gun[-1][:4]) - 1) + gun[-1][4:]
            sonuc.append(dict(ad=ad, gun=gun[-1], deger=round(seri[gun[-1]], 2),
                              once=round(seri[gun[max(0, bisect_right(gun, yil_once) - 1)]], 2)))
        except Exception as hata:
            print(f"Ekonomi {kimlik} alınamadı: {getattr(hata, 'stderr', None) or type(hata).__name__}")
    return sonuc


def kucult(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def ton(baslik):
    b = kucult(baslik)
    var = lambda liste: any(re.search(r"(?<!\w)" + re.escape(k), b) for k in liste)
    return var(OLUMLU) - var(OLUMSUZ)


def haberler(kod, ad, grup):
    ek = {"BIST": f'OR {kod} hisse', "Döviz": "kur", "Emtia": "fiyat", "Kripto": "kripto",
          "Endeks": "endeks"}.get(grup, "hisse")
    sorgu = quote(f'"{ad}" {ek} when:7d')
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


def puan(k, endeks, i, kiyas="BIST 100"):
    """0-100 güç puanı; yalnızca i gününe kadar olan veriyi kullanır. endeks k ile hizalı."""
    ort = lambda n: sum(k[i - n + 1:i + 1]) / n
    goreli = lambda n: (k[i] / k[i - n]) - (endeks[i] / endeks[i - n] if endeks else 1)
    def guc(n, sure):
        if endeks:
            return (goreli(n) > 0, f"Son {sure} {kiyas} endeksinden güçlü", f"Son {sure} {kiyas} endeksinden zayıf")
        return (goreli(n) > 0, f"Son {sure} fiyat yükselmiş", f"Son {sure} fiyat düşmüş")
    fark = [k[j] - k[j - 1] for j in range(i - 13, i + 1)]
    art, az = sum(f for f in fark if f > 0), -sum(f for f in fark if f < 0)
    rsi = 100 * art / (art + az) if art + az else 50
    maddeler = [
        (15, k[i] > ort(20), "20 günlük ortalamanın üstünde", "20 günlük ortalamanın altında"),
        (20, ort(20) > ort(50), "Kısa vadeli trend yukarı", "Kısa vadeli trend aşağı"),
        (20, k[i] > ort(100), "100 günlük ortalamanın üstünde", "100 günlük ortalamanın altında"),
        (20, *guc(21, "1 ayda")),
        (15, *guc(63, "3 ayda")),
        (10, 45 <= rsi <= 70, f"Momentum dengeli (RSI {rsi:.0f})",
         f"Aşırı yükselmiş (RSI {rsi:.0f})" if rsi > 70 else f"Momentum zayıf (RSI {rsi:.0f})"),
    ]
    return sum(a for a, ok, _, _ in maddeler if ok), [[bool(ok), e if ok else h] for _, ok, e, h in maddeler], rsi


def seviyeler(v, atr):
    """Son 1 yılın dönüş noktalarını kümeler: (destekler, dirençler) = [fiyat, temas]."""
    v = v[-250:]
    fiyat, donus = v[-1][3], []
    for i in range(5, len(v) - 5):
        pencere = v[i - 5:i + 6]
        if v[i][1] == max(x[1] for x in pencere):
            donus.append(v[i][1])
        if v[i][2] == min(x[2] for x in pencere):
            donus.append(v[i][2])
    kumeler = []
    for x in sorted(donus):
        if kumeler and x - kumeler[-1][0] <= atr * 0.8:
            kumeler[-1].append(x)
        else:
            kumeler.append([x])
    sev = [[float(f"{sum(c) / len(c):.6g}"), len(c)] for c in kumeler if len(c) >= 2]
    return (sorted([s for s in sev if s[0] < fiyat], reverse=True)[:3],
            sorted([s for s in sev if s[0] > fiyat])[:3])


def bollinger(k):
    """(alt, üst, genişlik): 20 gün, 2 standart sapma."""
    orta = sum(k[-20:]) / 20
    sapma = (sum((x - orta) ** 2 for x in k[-20:]) / 20) ** 0.5
    return orta - 2 * sapma, orta + 2 * sapma, 4 * sapma / orta if orta else 0


def sinyal(p, rsi, fiyat, ust_bant):
    """AL: trend güçlü ve fiyat aşırı gitmemiş. SAT: trend zayıf. Aksi halde BEKLE."""
    if p < ZAYIF:
        return "SAT"
    if p >= GUCLU and rsi <= 70 and fiyat <= ust_bant:
        return "AL"
    return "BEKLE"


def incele(sembol, ad, grup, endeks_harita, kiyas):
    kod = sembol[:-3] if sembol.endswith(".IS") else sembol
    birim, v = fiyatlar(sembol)
    if endeks_harita:
        v = [x for x in v if x[0] in endeks_harita]
    if len(v) < 25:
        raise ValueError("yetersiz veri")
    if len(v) < 130:  # yeni kote: fiyat ve getiri var, sinyal yok
        gun, k = [x[0] for x in v], [x[3] for x in v]
        return dict(kod=kod, ad=ad, grup=grup, birim=birim, gun=gun[-1], fiyat=k[-1], puan=None, onceki=None,
                    fark=0, sinyal="BEKLE", neden="Yeni: sinyal için geçmiş yetersiz", stop=None, hedef=None,
                    ay=0, uyari=[], get=getiriler(gun, k), nedenler=[], destek=[], direnc=[], haber=None,
                    ust50=False, karne=ozet([]),
                    mum=[[x[0], x[5], x[1], x[2], x[3], int(x[4])] for x in v]), []
    gun, k = [x[0] for x in v], [x[3] for x in v]
    e = [endeks_harita[g] for g in gun] if endeks_harita else None
    i = len(k) - 1
    p, nedenler, rsi = puan(k, e, i, kiyas)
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
    destek, direnc = seviyeler(v, atr)
    alt, ust, genislik = bollinger(k)
    if k[i] > ust:
        uyari.append("Bollinger üst bandının üstünde")
    elif k[i] < alt:
        uyari.append("Bollinger alt bandının altında")
    gecmis = sorted(bollinger(k[:j + 1])[2] for j in range(i - 119, i + 1))
    if genislik <= gecmis[11]:
        uyari.append("Bollinger sıkışması: sert hareket gelebilir, yönü belli değil")
    if destek and k[i] - destek[0][0] <= atr * 0.5:
        uyari.append("Desteğe çok yakın")
    if direnc and direnc[0][0] - k[i] <= atr * 0.5:
        uyari.append("Dirence çok yakın")
    sny = sinyal(p, rsi, k[i], ust)
    if sny == "AL":
        neden = "Trend güçlü, fiyat henüz aşırı gitmemiş"
    elif sny == "SAT":
        neden = next((m for ok, m in nedenler if not ok), "Trend zayıf")
    elif p >= GUCLU:
        neden = "Güçlü ama fazla yükselmiş, geri çekilme beklenebilir"
    else:
        neden = "Yön net değil"
    # karne örnekleri: (o günkü sinyal, UFUK gün sonraki kıyasa göre fark %)
    karne = []
    for j in range(100, len(k) - UFUK):
        pj, _, rj = puan(k, e, j)
        fark = ((k[j + UFUK] / k[j]) - (e[j + UFUK] / e[j] if e else 1)) * 100
        karne.append((sinyal(pj, rj, k[j], bollinger(k[j - 19:j + 1])[1]), fark))
    try:
        h = haberler(kod, ad, grup) if sembol in HABERLI else []
    except Exception:
        h = None
    r = lambda x: float(f"{x:.6g}")
    return dict(kod=kod, ad=ad, grup=grup, birim=birim, destek=destek, direnc=direnc, gun=gun[i], fiyat=r(k[i]), gunluk=round(degisim, 2),
                ay=round((k[i] / k[i - 21] - 1) * 100, 1), puan=p, fark=p - onceki, onceki=onceki,
                nedenler=nedenler, sinyal=sny, neden=neden, hedef=direnc[0][0] if direnc else None, uyari=uyari, get=getiriler(gun, k), stop=r(max(k[i] - 2 * atr, 0)),
                mum=[[x[0], r(x[5]), r(x[1]), r(x[2]), r(x[3]), int(x[4])] for x in v[-260:]],
                ust50=k[i] > sum(k[-50:]) / 50, haber=h,
                karne=ozet([x for x in karne if x[0] == "AL"]),
                demo=gecmis_sinyal(v, k, e) if grup == "BIST" else None), karne


DEMO_GUN = 260          # demo hesabın geriye gidebildiği işlem günü
LIKIT = 20_000_000      # demo yalnızca günlük ortalama işlemi bunun (TL) üstünde olanı alır


def gecmis_sinyal(v, k, e):
    """Demo için gün gün sinyal: {tarih: (açılış, kapanış, A/S/B, puan)}; yalnızca o güne kadarki veriyle."""
    sonuc = {}
    for j in range(max(100, len(k) - DEMO_GUN), len(k)):
        p, _, rsi = puan(k, e, j)
        s = sinyal(p, rsi, k[j], bollinger(k[j - 19:j + 1])[1])[0]
        if s == "A" and sum(x[3] * x[4] for x in v[j - 19:j + 1]) / 20 < LIKIT:
            s = "B"
        sonuc[v[j][0]] = (float(f"{v[j][5] or k[j]:.6g}"), float(f"{k[j]:.6g}"), s, p)
    return sonuc


def demo_dosyasi(gunluk, endeks):
    """Gün gün sinyalleri ortak takvime (BIST 100 günleri) dizer."""
    takvim = [x[0] for x in endeks][-DEMO_GUN:]
    h = {}
    for kod, g in gunluk.items():
        satir = [g.get(t) for t in takvim]
        s = "".join(x[2] if x else "-" for x in satir)
        if "A" not in s:  # hiç alınamayacak hisse dosyayı büyütmesin
            continue
        h[kod] = dict(o=[x and x[0] for x in satir], c=[x and x[1] for x in satir], s=s,
                      p={n: x[3] for n, x in enumerate(satir) if x and x[2] == "A"})
    return dict(gun=takvim, endeks=[x[3] for x in endeks][-DEMO_GUN:], h=h)


def ozet(ornek):
    if not ornek:
        return dict(n=0, oran=None, ort=None)
    f = [x[1] for x in ornek]
    return dict(n=len(f), oran=round(100 * sum(x > 0 for x in f) / len(f)), ort=round(sum(f) / len(f), 2))


# Piyasa haber akışı: başlık -> Google Haberler araması
AKIS = {"Borsa İstanbul": "Borsa İstanbul BIST 100", "Dünya borsaları": "Wall Street borsa küresel piyasalar",
        "Ekonomi": "Merkez Bankası faiz enflasyon ekonomi", "Altın ve döviz": "altın fiyatı dolar kuru",
        "Kripto": "Bitcoin kripto para", "Fonlar ve halka arz": "\"yatırım fonu\" OR \"halka arz\" OR TEFAS"}


def akis():
    sonuc = {}
    for baslik, sorgu in AKIS.items():
        try:
            adres = f"https://news.google.com/rss/search?q={quote(sorgu + ' when:2d')}&hl=tr&gl=TR&ceid=TR:tr"
            liste = []
            for i in ET.fromstring(indir(adres)).iter("item"):
                b, l = i.findtext("title", ""), i.findtext("link", "")
                try:
                    z = parsedate_to_datetime(i.findtext("pubDate", ""))
                except (TypeError, ValueError):
                    continue
                if b and l.startswith("https://"):
                    liste.append((z, b, l))
            liste.sort(key=lambda x: x[0], reverse=True)
            sonuc[baslik] = [dict(t=z.astimezone(TR).strftime("%d.%m %H:%M"), b=b, l=l, s=ton(b))
                             for z, b, l in liste[:25]]
        except Exception as hata:
            print(f"Haber akışı {baslik} alınamadı: {type(hata).__name__}")
    return sonuc


def topla():
    endeksler = {grup: fiyatlar(sembol)[1] for grup, (sembol, _) in KIYAS.items()}
    hisseler, hatalar, ornekler = [], [], {g: [] for g in GRUPLAR}
    with ThreadPoolExecutor(6) as havuz:
        isler = []
        for grup, liste in GRUPLAR.items():
            harita = {x[0]: x[3] for x in endeksler.get(grup, [])}
            for sembol, ad in liste.items():
                isler.append((sembol, grup, havuz.submit(
                    incele, sembol, ad, grup, harita, KIYAS.get(grup, ("", ""))[1])))
        for sembol, grup, i in isler:
            try:
                h, o = i.result()
                hisseler.append(h)
                ornekler[grup] += o
            except Exception as hata:
                hatalar.append(sembol)
                print(f"{sembol} alınamadı: {type(hata).__name__}")
    if not hisseler:
        raise SystemExit("Hiç veri alınamadı.")
    hisseler.sort(key=lambda x: (-(x["puan"] or 0), -x["ay"]))
    karne = {g: dict(al=ozet([x for x in o if x[0] == "AL"]), sat=ozet([x for x in o if x[0] == "SAT"]),
                     hepsi=ozet(o), kiyas=KIYAS.get(g, ("", ""))[1])
             for g, o in ornekler.items() if o and g != "Endeks"}
    demo = demo_dosyasi({h["kod"]: g for h in hisseler if (g := h.pop("demo", None))}, endeksler.get("BIST", []))
    fonlar, fon_hata = fonlar_yedekli()
    return dict(demo=demo, fonlar=fonlar, fon_hata=fon_hata, zaman=datetime.now(TR).strftime("%d.%m.%Y %H:%M"), ufuk=UFUK, guclu=GUCLU, zayif=ZAYIF,
                gruplar=list(GRUPLAR), karne=karne, hisseler=hisseler, hatalar=hatalar)


def main():
    veri = topla()
    sablon = (KLASOR / "sablon.html").read_text(encoding="utf-8")
    veri["ekonomi"] = ekonomi()
    veri["akis"] = akis()
    print("Akış:", {k: len(v) for k, v in veri["akis"].items()})
    ayrinti = KLASOR / "d"
    ayrinti.mkdir(exist_ok=True)
    demo = veri.pop("demo")
    (ayrinti / "demo.json").write_text(json.dumps(demo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Demo: {len(demo['h'])} hisse, {len(demo['gun'])} gün, {(ayrinti / 'demo.json').stat().st_size // 1024} KB")
    haberli = sum(bool(x.get("haber")) for x in veri["hisseler"])
    # ağır alanlar ayrı dosyalara: ana sayfa hızlı açılsın
    for n, x in enumerate(veri["hisseler"] + veri["fonlar"]):
        agir = {a: x.pop(a) for a in ("mum", "haber", "nedenler", "destek", "direnc", "karne") if a in x}
        (ayrinti / f"{n}.json").write_text(json.dumps(agir, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        x["d"] = n
    gomulu = json.dumps(veri, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    (KLASOR / "rapor.html").write_text(sablon.replace("/*VERI*/null", gomulu), encoding="utf-8")
    print(f"Ekonomi: {len(veri['ekonomi'])}/{len(EKONOMI)}")
    print(f"Araç: {len(veri['hisseler'])}, haberi gelen: {haberli}, alınamayan: {veri['hatalar']}")
    print(f"Fon: {len(veri['fonlar'])}, alınamayan: {veri['fon_hata']}")
    print("Fon örnek:", [(f["kod"], f["ad"][:40], f["gun"], f["get"], len(f["d"] and "x")) for f in veri["fonlar"][:0]] or [(f["kod"], f["get"]) for f in veri["fonlar"][:3]])
    print("Boyut KB:", (KLASOR / "rapor.html").stat().st_size // 1024)
    print("Karne al/sat/hepsi:", {g: tuple((k[x]["oran"], k[x]["ort"]) for x in ("al", "sat", "hepsi")) for g, k in veri["karne"].items()})
    print("Sinyaller:", {x: sum(h["sinyal"] == x for h in veri["hisseler"]) for x in ("AL", "BEKLE", "SAT")})


if __name__ == "__main__":
    main()
