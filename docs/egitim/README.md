# Arazi Rota: kısa eğitimler

Bu eğitimler projenin kodunu baştan sona anlayıp jüride ya da iş görüşmesinde anlatabilmen için
yazıldı. Her biri 20-40 dakikalık. Sırayla git: her ders bir öncekinin üzerine kurulu.

| # | Ders | Konu | Ana dosyalar |
|---|---|---|---|
| 0 | [Başlangıç](00-baslangic.md) | Çalıştırma, proje haritası, bir isteğin yolculuğu | `main.py`, `app.js` |
| 1 | [Koordinatlar](01-koordinatlar.md) | WGS84, UTM, MGRS, DMS | `coords.py`, `region.py` |
| 2 | [Raster veri](02-raster-veri.md) | DEM, arazi örtüsü, yeniden örnekleme | `prepare_region.py`, `region.py` |
| 3 | [Maliyet ve graf](03-maliyet-ve-graf.md) | Tobler, 16 komşulu graf, Dijkstra | `costmodel.py`, `graph.py` |
| 4 | [Rota](04-rota.md) | Ara noktalar, istatistikler, model kıyası | `routing.py` |
| 5 | [Alan analizleri](05-alan-analizleri.md) | Ulaşılabilirlik, görüş alanı | `analysis.py` |
| 6 | [Saha özellikleri](06-saha-ozellikleri.md) | Olasılık haritası, gözcü yerleşimi, iniş alanı, GPS izi | `lpb.py`, `coverage.py`, `hlz.py`, `track.py` |
| 7 | [Arayüz](07-arayuz.md) | MapLibre, durum yönetimi, olaylar | `app.js`, `features.js` |
| 8 | [Araştırma ve istatistik](08-arastirma.md) | Deney tasarımı, eğitim/test, Wilcoxon, bootstrap | `evaluate_models.py`, `calibrate.py`, `evaluate_speed.py` |
| 9 | [Araç ve karışık rota](09-arac.md) | Araç grafı, iki katlı graf, park yeri | `vehicle.py` |
| 10 | [Akarsuda sürüklenme](10-su.md) | Akış ağı, Manning, Monte Carlo, takılma, debi | `water.py`, `weather.py` |
| 11 | [Denizde sürüklenme](11-kiyi.md) | Akıntı, leeway, rastgele yürüyüş (Samandağ) | `coast.py` |
| 12 | [Deprem hasar katmanı](12-hasar.md) | EMSR648, kapalı yol, "veri yok" ile "hasar yok" | `vehicle.py`, `costmodel.py` |
| 13 | [Gerçek vakalarla sınama](13-gercek-vaka.md) | İki Asi vakası, neyi kanıtlar, neyi kanıtlamaz | `validate_water_cases.py` |
| 14 | [Jüri hazırlığı](14-juri.md) | Genel sorular, sunum akışı, son kontrol | — |

**Nasıl çalışılır:** Her dersi okurken ilgili dosyayı yanında aç. "Alıştırma" kısmını mutlaka yap:
kodu değiştirip sonucu görmek, okumaktan çok daha kalıcı. Her dersin sonunda "Jüri sorarsa" bölümü
ve kapalı duran cevaplar var: önce kendin cevapla, sonra aç. Cevaplayamıyorsan dersi bir kez daha oku.

**Vaktin azsa:** 0, 3, 8, 9, 13 ve 14. Jürinin asıl soracağı yerler bunlar.
