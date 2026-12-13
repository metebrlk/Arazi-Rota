# Ders 2: Raster veri

## Amaç
Projenin "dünyayı" nasıl gördüğünü anlamak: üç hizalı ızgara.

## Raster nedir?
Bir görüntü gibi satır x sütun sayı tablosu, ama her pikselin dünyadaki yeri bilinir (affine dönüşüm
+ koordinat sistemi). Projede üç raster var, hepsi 30 m piksel ve aynı ızgarada:

| Dosya | İçerik | Kaynak |
|---|---|---|
| `dem.tif` | Yükseklik (m) | Copernicus DEM GLO-30 |
| `landcover.tif` | Arazi sınıfı (10 orman, 50 yapı, 80 su...) | ESA WorldCover 2021 |
| `paths.tif` | 0 yok, 1 araç yolu, 2 toprak yol, 3 patika | OpenStreetMap |

"Aynı ızgara" demek: `dem[r, c]`, `landcover[r, c]`, `paths[r, c]` aynı 30x30 m kareyi anlatır.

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

## Kendini test et
- Arazi örtüsünü neden "bilinear" ile örneklemiyoruz?
- 30 m piksel, 3 m genişliğindeki bir patikayı nasıl temsil eder? Sorunu ne?
