# Ders 11: Denizde sürüklenme (Samandağ)

**Dosyalar:** `backend/app/coast.py`, `backend/app/weather.py` · **Bölge:** yalnız `samandag`

## Amaç
Akarsuda su tek yöne akar, denizde ise akıntı ve rüzgâr birlikte iter. Bu dersin sonunda "leeway" ve
"rastgele yürüyüş" kavramlarını kendi cümlenle anlatabilmelisin.

## Çalıştırma
Kıyı bölgesi ayrı yüklenir. Repo kökünde, Windows'ta `baslat.bat samandag`. Elle:

```bash
cd backend
set REGION=samandag
uvicorn app.main:app
```
(`set` satırı Windows Komut İstemi içindir. PowerShell'de `$env:REGION="samandag"`, Linux/Mac'te
`export REGION=samandag` yaz.)

Sonra Kayıp kişi → Suda → **Deniz / kıyı**. Antakya bölgesinde deniz olmadığı için bu düğme orada görünmez.

## 1. Deniz neresi? (`sea_mask`)
Yüksekliği ~0 olan, su ya da "veri yok" sınıfındaki, bölge kenarına değen ve ~9 km²'den büyük su kütlesi.
Böylece göl ve nehir deniz sanılmaz. Samandağ bölgesinin yaklaşık %62'si denizdir.

## 2. İki kuvvet
`hız = yüzey akıntısı + leeway`

**Leeway**, rüzgârın suyun üstünde kalan kısmı itmesidir. Suda kişi için rüzgâr hızının %0,5-1,5'i, ayrıca
rüzgâra dik yönde en çok %0,5'i. 4 m/s rüzgârda bu ~0,04 m/s eder; 0,15 m/s'lik bir akıntıdan küçüktür ama
kişiyi kıyıya mı açığa mı götüreceğini belirleyebilir.

**Yön tuzağı:** Akıntı yönü *gittiği* yöndür, rüzgâr yönü *geldiği* yöndür (meteoroloji geleneği). Kodda
rüzgâra 180° eklenmesinin sebebi budur. 225° rüzgâr güneybatıdan gelir, kuzeydoğuya iter.

## 3. Parçacıklar (`simulate_sea`)
1000 parçacık, 10 dakikalık adımlar. Her birinin kendi leeway oranı, akıntı hız hatası (±%30) ve yön
hatası (±20°) vardır. Üstüne her adımda küçük bir rastgele itme eklenir: deniz çalkantısını temsil eden
**rastgele yürüyüş**. Yayılma `√(2·K·t)` ile büyür; K = 10 m²/s için 24 saatte her yönde ~1,3 km.
Karaya değen parçacık "kıyıya vurmuş" sayılır ve durur.

## 4. Örnek: 36.07 K, 35.93 D; akıntı 0,15 m/s kuzeye

| Rüzgâr | 6 saatte kıyıya vuran | 24 saatte kıyıya vuran | 24 saatte medyan uzaklık |
|---|---|---|---|
| 4 m/s, güneybatıdan | %60 | %95 | 3,3 km |
| Yok | %35 | %82 | 4,3 km |
| 10 m/s, doğudan (açığa iten) | %3 | %26 | 13,8 km |

Aynı nokta, aynı akıntı: rüzgâr yönü aramayı kıyıdan açık denize taşıyor.

## Alıştırma
`backend/` klasöründe `deneme.py`:

```python
from pathlib import Path
from app.coast import SeaParams, simulate_sea, snap_to_sea, summarize_sea
from app.region import load_region

bolge = load_region(Path("../data/samandag"))
satir, sutun, _ = snap_to_sea(bolge, (35.93, 36.07))
for hiz, yon in ((4, 225), (0, 0), (10, 90)):
    p = SeaParams(current_ms=[0.15], current_dir=[0], wind_ms=[hiz], wind_dir=[yon])
    for r in summarize_sea(bolge, simulate_sea(bolge, (satir, sutun), p)):
        print(hiz, yon, r["hours"], "sa:", r["median_km"], "km, kıyıya vuran", r["beached"])
```

1. Tabloyu yeniden üret, sonra akıntıyı güneye (180) çevir.
2. `SeaParams`'a `floating=False` ekle (18 °C su). 72 saatte ne oluyor, neden?

## Jüri sorarsa
**"Leeway değerleri nereden?"**
Arama-kurtarmada kullanılan leeway deneylerinden (Allen ve Plourde 1999; Breivik vd. 2011) yola çıkan kaba bir
aralık. Tablodaki alt sınıfları (dik duran, sırtüstü yatan) ayırmadık.

**"Akıntı verisi kıyıda doğru mu?"**
Muhtemelen zayıf. Akıntıyı ve rüzgârı tek noktadan alıp bütün bölgede aynı sayıyoruz. Kıyıya çok yakın akıntı,
dalga kırılması ve gelgit yok. Kıyıya yakın son birkaç yüz metrede sonuca güvenmemek gerekir.

**"Denizde doğruladınız mı?"**
Hayır, deniz modülünü hiçbir gerçek vakayla sınamadık. Yalnız yapay bir kıyıda beklenen davranışı
gösterdiğini test ettik (`test_sea_drift_on_synthetic_coast`).

**"İskenderun'da çalışır mı?"**
Şu an hayır; bölge verisi hazırlanmadı. Yöntem aynı, yeni bir bölge dosyası ve veri indirmesi gerekir.

**"Sahil Güvenlik zaten benzer araçlar kullanmıyor mu?"**
Profesyonel denizde arama araçları daha gelişmiştir; onların yerini tutma iddiamız yok. Bizim katkımız kara,
nehir ve kıyıyı aynı açık kaynak araçta birleştirmek.

## Kendini test et
- Rüzgâr 270°'den esiyor. Kişi hangi yöne itilir? Samandağ'da bu kıyıya doğru mudur?
- Nehirde 1 boyut, denizde 2 boyut kullandık. Neden?

<details><summary>Cevaplar</summary>

- Batıdan gelir, doğuya iter. Samandağ kıyısı denizin doğusundadır, yani evet, kıyıya doğru.
- Nehirde yatak yönü belirler, tek bilinmeyen "ne kadar ileride". Denizde yatak yoktur, yön de bilinmez.
- Alıştırma 2: Hiçbir parçacık kıpırdamaz. 18 °C'de en erken yüzeye çıkış 60/18 = 3,3 gündür ve model batmış
  cesedi o ana kadar yerinde sayar. Dip akıntısını bilmediğimiz için yapılmış bir kabuldür, gerçek değildir.
</details>
