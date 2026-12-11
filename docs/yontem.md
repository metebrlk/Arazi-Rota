# Yöntem

Bu belge rota ve analiz hesaplarının nasıl yapıldığını ve bilinen sınırlamaları anlatır.
TÜBİTAK 2242 raporunun "Yöntem" bölümüne temel olacak şekilde yazılmıştır.

## 1. Veri hazırlama

| Katman | Kaynak | Özgün çözünürlük | İşlem |
|---|---|---|---|
| Yükseklik | Copernicus DEM GLO-30 | ~30 m (1 yay saniyesi) | UTM 37N'ye çift doğrusal yeniden örnekleme |
| Arazi örtüsü | ESA WorldCover 2021 v200 | 10 m | 30 m ızgaraya en sık sınıf (mode) ile |
| Yol / patika | OpenStreetMap (Overpass) | vektör | 3 sınıfa ayrılıp `all_touched` ile rasterleştirme |

Üç katman aynı ızgaraya hizalanır (Antakya: 927 x 915 piksel, ~834 km²).

## 2. Yürüme süresi modeli

Her piksel bir düğüm, her düğüm 16 komşusuna (8 komşu + 8 "at hamlesi") yönlü kenarla bağlıdır.
At hamleleri, 8 yönlü ızgaralardaki merdiven etkisini azaltır ve rotayı 26.6° / 63.4° doğrultularında da
düz gidebilir hale getirir. At hamlesinin arada kestiği iki piksel de geçilebilir olmalıdır
(ince bir dereyi atlamasın diye) ve zemin katsayısına dahil edilir.

Kenar süresi:

```
t = d / (v_tobler(g) · k_zemin · k_ekip)
```

- `d`: iki piksel merkezi arasındaki yatay mesafe (30, 42.4 veya 67.1 m)
- `g = Δz / d`: hareket yönündeki eğim (iniş negatif)
- `v_tobler`: Tobler (1993) yürüyüş fonksiyonu, km/s

| Model | Hız fonksiyonu | Zemin |
|---|---|---|
| Klasik Tobler (yönsüz) | `6 · exp(-3.5 · (|g| + 0.05))` | Sadece su geçilemez |
| Arazi modeli (yönlü) | `6 · exp(-3.5 · |g + 0.05|)` | Arazi örtüsü + yol + enkaz |

Yönlü modelde en yüksek hız ~%5 inişte (6 km/s), düzde ~5 km/s'dir. Yani A'dan B'ye süre,
B'den A'ya süreden farklıdır.

**Zemin katsayısı** (`k_zemin`), iki uç pikselin ortalaması:

| WorldCover sınıfı | Katsayı | Not |
|---|---|---|
| Orman (10) | 0.55 | |
| Çalılık (20) | 0.65 | Hatay'da yoğun maki |
| Çayır (30) | 0.90 | |
| Tarım (40) | 0.80 | |
| Yapılaşmış (50) | *enkaz katsayısı* (varsayılan 0.50) | Deprem sonrası enkaz, ayarlanabilir |
| Çıplak (60) | 0.85 | |
| Su (80) | 0 | Geçilemez, köprü (yol) varsa geçilir |
| Sulak alan (90) | 0.30 | |

Yol sınıfları arazi örtüsünün yerine geçer: araç yolu 1.00, toprak yol 0.95, patika 0.90.
Yapılaşmış alandaki yollar enkazdan etkilenir: `min(yol katsayısı, 1.4 · enkaz katsayısı)`.

Katsayılar literatürdeki arazi yürüyüşü çalışmalarından esinlenen **başlangıç değerleridir**,
bu bölge için kalibre edilmemiştir. Araştırma deneyinin amacı da tam olarak bunları sınamaktır.

**Geçilemezlik:** Hareket yönündeki eğim azami eğimi (varsayılan 40°) aşan kenarlar ve su pikselleri.

## 3. En kısa yol

Graf scipy'nin `csgraph.dijkstra` fonksiyonuyla çözülür (C uygulaması). Antakya'da ~850 bin düğüm ve
~13.5 milyon kenar var. Graf kurulumu ~0.6 s, tek kaynaklı tam arama ~0.3 s sürer. Aynı parametrelerle
yapılan istekler için graf bellekte tutulur (son 3 parametre seti).

Ara noktalı rotada her bacak ayrı hesaplanıp birleştirilir.

## 4. Ulaşılabilirlik (arama alanı)

Dijkstra, süre sınırıyla (`limit`) tek kaynaktan çalıştırılır. "Bu noktaya" seçeneğinde grafın
transpozu kullanılır, böylece süre "oradan buraya" yönünde ölçülür. Eş-süre çizgileri
`skimage.measure.find_contours` ile çıkarılır.

Kullanım senaryosu: kayıp kişinin son görüldüğü noktadan geçen süreye göre olası arama alanı.
Not: Bu, kişinin *en hızlı* yürüyüşle ulaşabileceği üst sınırdır. Gerçek kayıp kişi davranışı
(ör. Koester'in Lost Person Behavior istatistikleri) bu sürümde modellenmemiştir.

## 5. Görüş alanı

Gözlemciden, yarıçap karesinin kenarındaki her piksele bir ışın çizilir (R2 yaklaşımı). Işın boyunca
şimdiye kadarki en büyük dikey açı tutulur. Bir pikselin `zemin + hedef yüksekliği` açısı bu değere
eşit ya da büyükse piksel görünür. Dünya eğriliği ve kırılma: `düşüş = d² / (2R) · (1 - 0.13)`.

## 6. Araştırma deneyi

**Soru:** Arazi örtüsü ve yön bilgisi eklenmiş model, insanların gerçekte kullandığı patikaları
klasik Tobler modelinden daha iyi tahmin ediyor mu?

**Yöntem:** OSM'deki 0.8-6 km uzunluğundaki patika ve toprak yollardan rastgele örnek alınır.
Her patikanın iki ucu arasında, modellere OSM yollarını **göstermeden** (`use_paths=False`) rota
hesaplanır. Rotanın patikaya 60 m'den yakın kısmının yüzdesi (örtüşme), ortalama sapma ve uzunluk
oranı ölçülür. Modeller aynı patikalar üzerinde eşleştirilmiş Wilcoxon işaretli sıralar testiyle
karşılaştırılır.

Kıyas tabanı olarak iki uç arasındaki düz çizgi de aynı ölçütlerle değerlendirilir. Patikalar ortalama
eğimlerine göre üç banda ayrılır. Sadece tamamen bölge içinde kalan patikalar kullanılır.

**İlk sonuç (Antakya, 300 patika, seed 42):** Ayrıntı `results/antakya/summary.md`.

- İki model de düz çizgiden açıkça iyi: medyan örtüşme %80-81, düz çizgide %67. Fark dik arazide
  en büyük (%84-85 ve %67). Yani eğim bilgisi gerçek güzergahları açıklıyor.
- Arazi modeli klasik Tobler'den **anlamlı olarak iyi değil** (Wilcoxon p = 0.52). Sadece düz
  arazide (<5°, n = 40) biraz önde (%78 ve %73).
- %30 eğim sınırı sonucu değiştirmedi. Tobler fonksiyonu 30° üstü yamaçları zaten çok yavaş
  saydığından en iyi rotalar oralardan geçmiyor.
- Örneklemin %90'ı toprak yol (`track`). Bunlar çoğunlukla tarla ve orman yolu olduğu için
  arazi örtüsü katsayılarını sınamak açısından zayıf bir örneklem. Bölgede yaya patikası (`path`,
  `footway`) sayısı az (~160).

**Sonraki adım:** Katsayıları verinin yarısında kalibre edip diğer yarısında sınamak (eğitim/test
ayrımı), yönlü modelin asıl farkı olan iniş/çıkış asimetrisini ayrıca ölçmek.

## 7. Bilinen sınırlamalar

1. **GLO-30 bir yüzey modelidir (DSM).** Bina ve ağaç tepelerini içerir. Kentte binalar "tepe",
   ormanda ağaçlar yükseklik farkı olarak görünür, bu da eğimi şişirebilir.
2. **WorldCover 2021, depremden öncesidir.** Yıkılan binalar, açılan çadır kentler ve yeni yollar
   yansımaz. Enkaz katsayısı tüm yapılaşmış alana eşit uygulanır, hasar haritası kullanılmaz.
3. **30 m çözünürlük** dar patikaları, istinat duvarlarını ve küçük dereleri kaçırabilir.
4. **Tobler fonksiyonu** patikada yürüyen sağlıklı yetişkinler için türetilmiştir. Yük, gece ve
   yorgunluk tek bir hız katsayısıyla temsil edilir.
5. **Zemin katsayıları kalibre edilmemiştir** (bkz. bölüm 2).
6. Su sınıfı dışında nehir derinliği, akıntı ve sel durumu modellenmez.

## Kaynaklar

- Tobler, W. (1993). *Three presentations on geographical analysis and modeling.* NCGIA Technical Report 93-1.
- Copernicus DEM, ESA. https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model
- Zanaga, D. ve diğ. (2022). *ESA WorldCover 10 m 2021 v200.* https://doi.org/10.5281/zenodo.7254221
- Koester, R. J. (2008). *Lost Person Behavior.* dbS Productions.
