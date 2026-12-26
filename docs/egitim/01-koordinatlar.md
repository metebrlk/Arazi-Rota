# Ders 1: Koordinatlar

## Amaç
Aynı noktanın neden dört farklı şekilde yazıldığını ve projede hangisinin nerede kullanıldığını anlamak.

## Dört gösterim
| Gösterim | Örnek | Nerede |
|---|---|---|
| Ondalık derece (WGS84) | 36.2025, 36.1606 | Web haritaları, GPS, API |
| DMS | 36°12'09"N 36°09'38"E | Eski haritalar, telsiz |
| UTM (metre) | 37N 244716E 4010147N | Hesaplar (mesafe, eğim) |
| MGRS | 37S BA 44715 10146 | Askerî ve arama-kurtarma ekipleri |

**Neden UTM ile hesap yapıyoruz?** Derece metre değildir: 1° boylam ekvatorda ~111 km, Antakya'da
~90 km. Eğim ve mesafe hesabı için her pikselin kenarı metre cinsinden sabit olmalı. Bu yüzden
`prepare_region.py` bütün rasterleri UTM 37N'ye (EPSG:32637) çevirir.

**MGRS nedir?** UTM'in kısaltılmış hali: `37S` dilim + kuşak, `BA` 100 km'lik kare, sonra 5+5 rakam
doğu ve kuzey (metre). Telsizde "Bravo Alfa, dört dört yedi bir beş..." diye okunur, ondalık dereceden
hata yapmaya daha az açıktır.

## Kodda
- `region.py` → `lonlat_to_rowcol`: (boylam, enlem) → UTM (pyproj) → piksel (affine dönüşümün tersi).
  `~self.transform @ (x, y)`: `transform` piksel → harita, `~transform` ters yönü verir.
- `coords.py` → `parse`: serbest metni sırayla ondalık derece, DMS, MGRS olarak tanımaya çalışır
  (düzenli ifadeler). Türkçe yön harfleri (K/G/D/B) de kabul edilir.
- `app.js` → `fmtMgrs`: tarayıcıda MGRS'yi `mgrs` kütüphanesiyle hesaplar (sunucuya sormadan, hızlı).

## Dikkat: sıra karmaşası
GeoJSON ve MapLibre **[boylam, enlem]** kullanır; insanlar ve GPS cihazları genelde
**enlem, boylam** yazar. Projedeki pek çok hatanın kaynağı budur. `always_xy=True` pyproj'a
"x = boylam" dediğimiz yerdir.

## Alıştırma
1. `pytest tests/test_coords.py -q` çalıştır. Sonra `parse` fonksiyonuna "36.2025N 36.1606E" biçimini
   ekleyip bir test yaz.
2. Arayüzde koordinat kutusuna kendi okulunun koordinatını gir (bölge dışında kalacak, ne oluyor?).

## Jüri sorarsa
**"Neden MGRS desteklediniz?"**
Sahada koordinat telsizle söylenir. MGRS'de ondalık nokta ve eksi işareti yoktur, hepsi metre cinsindendir;
yanlış anlaşılma ihtimali daha düşüktür.

**"Projeksiyon hatası sonucu etkiler mi?"**
UTM'de ölçek hatası dilim içinde binde bir mertebesinin altındadır. 30 m piksel ve hız varsayımlarının yanında
önemsiz kalır.

## Kendini test et
- Eğim hesabını derece cinsinden koordinatlarla yapsaydık ne yanlış olurdu?
- MGRS'deki 5 rakamlı kısım kaç metre hassasiyet verir?

<details><summary>Cevaplar</summary>

- Bir derece boylam ile bir derece enlem farklı uzunluktadır; ayrıca yükseklik metre, yatay mesafe derece olurdu.
  Eğim anlamsız çıkardı.
- 5 rakam 1 metre, 4 rakam 10 metre, 3 rakam 100 metre.
</details>
