# Ders 2: Raster veri

## Amaç
Projenin "dünyayı" nasıl gördüğünü anlamak: üç hizalı ızgara ve onların üstüne eklenen vektör veriler.

## Raster nedir?
Bir görüntü gibi satır x sütun sayı tablosu, ama her pikselin dünyadaki yeri bilinir (affine dönüşüm
+ koordinat sistemi). Projede üç raster var, hepsi 30 m piksel ve aynı ızgarada:

| Dosya | İçerik | Kaynak |
|---|---|---|
| `dem.tif` | Yükseklik (m) | Copernicus DEM GLO-30 |
| `landcover.tif` | Arazi sınıfı (10 orman, 50 yapı, 80 su...) | ESA WorldCover 2021 |
| `paths.tif` | 0 yok, 1 araç yolu, 2 toprak yol, 3 patika | OpenStreetMap |

"Aynı ızgara" demek: `dem[r, c]`, `landcover[r, c]`, `paths[r, c]` aynı 30x30 m kareyi anlatır.

**Sonradan eklenen vektör veriler** (nokta ve çizgi, GeoJSON). Sunucu bunları çalışırken aynı ızgaraya yazar:

| Dosya | İçerik | Kullanan |
|---|---|---|
| `osm_ways.geojson` | Yollar, `highway` etiketiyle | `vehicle.py` (7 yol türü, Ders 9) |
| `osm_water.geojson` | Akarsu, köprü, baraj, çağlayan | `water.py` (Ders 10) |
| `damage_emsr648.geojson` | Şubat 2023 hasarı, yalnız Antakya | `vehicle.py` (Ders 12) |

Üç bölge hazır: `antakya` (927 x 915), `amanos` (930 x 1210), `samandag` (1430 x 1526, denizle birlikte).

## prepare_region.py ne yapıyor?
1. **COG okuma:** Copernicus ve WorldCover dosyaları bulutta "Cloud Optimized GeoTIFF". rasterio
   `/vsicurl/` ile dosyanın sadece ihtiyaç duyulan parçasını indirir (bütün paftayı değil).
2. **Yeniden örnekleme (`reproject`):** Derece ızgarasından UTM ızgarasına taşırken yeni piksel
   değeri komşulardan hesaplanır:
   - Yükseklik için **bilinear** (sürekli değer, ortalama mantıklı),
   - Arazi sınıfı için **mode** (en sık sınıf). Sınıfların ortalaması anlamsızdır: orman (10) ile
     yapının (50) ortalaması 30 = çayır olurdu!
3. **Rasterleştirme:** OSM yolları çizgidir; `rasterize(..., all_touched=True)` çizginin dokunduğu her
   pikseli işaretler.

## Önemli sınırlama: DSM
GLO-30 bir **yüzey** modelidir: bina ve ağaç tepeleri dahil. Kentte binalar küçük tepeler gibi
görünür. Raporda bunu sınırlama olarak yazdık (`docs/yontem.md`).

## Alıştırma
1. Python'da: `import rasterio; d = rasterio.open("data/antakya/dem.tif"); print(d.crs, d.res, d.shape)`.
2. `landcover.tif` içindeki sınıfların yüzdesini `numpy.unique(..., return_counts=True)` ile bul.
3. `regions/` altına kendi şehrin için küçük bir bölge yaz ve `prepare_region.py --no-osm` ile hazırla.

## Jüri sorarsa
**"Neden 30 metre? Daha ayrıntılısı yok mu?"**
Ücretsiz ve açık küresel yükseklik verisi bu çözünürlükte. 10 m'ye inmek düğüm sayısını 9 katına çıkarır ve
bölge için açık bir 10 m yükseklik verisi kullanmadık. Bedeli: istinat duvarı ve dar geçit gibi engeller görünmez.

**"Veri ne kadar güncel?"**
Arazi örtüsü 2021, yani depremden önce. Yükseklik verisi daha da eski. Hasar verisi Şubat 2023. Güncel olan
tek şey internetten çekilen hava ve debi.

## Kendini test et
- Arazi örtüsünü neden "bilinear" ile örneklemiyoruz?
- 30 m piksel, 3 m genişliğindeki bir patikayı nasıl temsil eder? Sorunu ne?

<details><summary>Cevaplar</summary>

- Sınıf kodları sayı gibi görünür ama isimdir; ortalaması alınamaz.
- Patika bütün pikseli "patika" yapar, yani 10 kat geniş görünür. Yanındaki uçurum ya da duvar kaybolur.
- Alıştırma 2 (Antakya): yaklaşık %48 orman, %19 tarım, %16 çayır, %8 yapılaşmış, %7 çalılık.
</details>
