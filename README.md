# Arazi Rota

Afet sonrası arama-kurtarma ekipleri için **arazi farkında yaya rota ve alan analizi aracı**.
Yol ağına bağlı kalmadan arazinin eğimine, yönüne, örtüsüne ve (deprem sonrası) yapılaşmış
alanlardaki enkaza göre en hızlı yürüme rotasını hesaplar. Bir noktadan belirli sürede
ulaşılabilecek alanı ve bir gözlem noktasından görülebilen alanı çıkarır. Bulut servisine
bağımlı değildir: Docker ile tek bilgisayarda, internet olmadan da çalışır.

Pilot bölge: **Hatay, Antakya ve Defne çevresi** (6 Şubat 2023 depremleri), 30 m çözünürlük.

## Özellikler

**Rota**
- Ara noktalı rota (sürükle-bırak, sağ tıkla silme, Shift+tık ile en uygun yere ara nokta ekleme)
- İki maliyet modeli: *Arazi modeli* (yönlü Tobler + arazi örtüsü + OSM yol/patika + enkaz cezası)
  ve *Klasik Tobler* (sadece eğim). İkisi aynı anda çizilip karşılaştırılabilir.
- Ekip profilleri: normal, yüklü, gece, sedyeyle taşıma (hız katsayısı)
- Azami eğim sınırı, enkaz katsayısı, yol kullanımı ayarlanabilir
- Mesafe, süre, tırmanış/iniş, en dik nokta, arazi örtüsü ve zemin dağılımı
- Etkileşimli yükseklik profili (grafikte gezinince haritada konum gösterilir)
- GPX (izleme + ara noktalar) ve GeoJSON dışa aktarma, rotayı bağlantı olarak paylaşma

**Arama alanı (ulaşılabilirlik)**
- *Bu noktadan*: kayıp kişinin son görüldüğü yerden X dakikada yürüyerek ulaşabileceği alan
- *Bu noktaya*: ekibin X dakikada toplanma alanına hangi bölgelerden ulaşabileceği
- Yönlü model sayesinde iki sonuç farklıdır (yokuş aşağı yayılmak yokuş yukarıdan kolaydır)
- Eş-süre çizgileri ve alan (km²)

**Görüş alanı (viewshed)**
- Gözcü, bina, drone (50 / 120 m) yüksekliği seçenekleri, hedef yüksekliği, 15 km'ye kadar yarıçap
- Dünya eğriliği ve atmosferik kırılma düzeltmesi. Telsiz röle ve drone konumu planlamak için.

**Harita ve koordinat**
- Gölgeli kabartma, eğim sınıfları, arazi örtüsü ve OSM yol katmanları (saydamlık ayarlı)
- Koordinat arama: ondalık derece, DMS (Türkçe K/G/D/B dahil) ve MGRS
- Durum çubuğunda imleç konumu (DD + MGRS), yükseklik, eğim ve arazi türü
- Klavye kısayolları (`?` ile listelenir), altlık haritaya ulaşılamazsa çevrimdışı görünüm

**Araştırma**
- `scripts/evaluate_models.py` ve `scripts/calibrate.py`: modellerin rotalarını OSM'deki gerçek patikalarla karşılaştırır, katsayıları eğitim/test ayrımıyla kalibre eder
  (örtüşme, sapma, uzunluk oranı, eşleştirilmiş Wilcoxon testi). Ayrıntı: [docs/yontem.md](docs/yontem.md)

## Çalıştırma

Docker ile (Antakya verisi imajın içinde gelir):

```bash
docker compose up --build
```

Tarayıcıda http://localhost:8000 adresini açın.

Docker'sız geliştirme:

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r backend/requirements-dev.txt
cd backend && uvicorn app.main:app --reload
```

Testler: `cd backend && pytest`

### OSM yol ve patikalarını eklemek

Repodaki Antakya verisinde OSM katmanı boştur. Eklemek için (internet gerekir, ~1 dk):

```bash
python scripts/prepare_region.py regions/antakya.json
```

Bu komut DEM ve arazi örtüsünü de yeniden indirir. Ardından araştırma deneyi:

```bash
python scripts/evaluate_models.py data/antakya --samples 200 --out results/antakya
```

### Yeni bölge

`regions/antakya.json` dosyasını kopyalayıp `bbox` (boylam/enlem) ve `crs` (UTM dilimi) değerlerini
değiştirin, `prepare_region.py` ile hazırlayın ve `REGION=<id>` ile başlatın.

## Proje yapısı

```
backend/app/
  region.py      bölge verisini yükleme, koordinat dönüşümleri
  costmodel.py   Tobler fonksiyonu, arazi örtüsü ve yol katsayıları
  graph.py       ızgarayı 16 yönlü, yönlü grafa çevirme + Dijkstra (scipy)
  routing.py     ara noktalı rota ve istatistikler
  analysis.py    ulaşılabilirlik ve görüş alanı
  layers.py      raster katmanları PNG'ye çevirme
  coords.py      DD / DMS / MGRS ayrıştırma ve biçimleme
  main.py        FastAPI uç noktaları
frontend/        MapLibre GL tabanlı arayüz (derleme adımı yok)
scripts/         veri hazırlama, yapay test bölgesi, model değerlendirme
regions/         bölge tanımları
data/antakya/    hazırlanmış pilot bölge verisi
```

API belgeleri sunucu çalışırken http://localhost:8000/docs adresindedir.

## Geliştirme süreci

Problem tanımı, pilot bölge seçimi, kapsam kararları ve araştırma sonuçlarının yorumu proje sahibine
aittir. Kodun yazımında ve belgelerin hazırlanmasında yapay zekâ destekli bir kodlama aracından
(Anthropic Claude) yararlanılmıştır.

## Lisans

Kod MIT lisanslıdır (bkz. [LICENSE](LICENSE)). Veri kaynaklarının kendi lisansları aşağıdadır.

## Veri kaynakları ve lisanslar

- Copernicus DEM GLO-30: © DLR e.V. 2010-2014 ve © Airbus Defence and Space GmbH 2014-2018,
  ESA tarafından Copernicus Programı kapsamında sağlanmıştır.
- ESA WorldCover 10 m 2021 v200: © ESA WorldCover project 2021 / Contains modified Copernicus
  Sentinel data (2021) processed by ESA WorldCover consortium. CC BY 4.0.
- OpenStreetMap: © OpenStreetMap katkıcıları, ODbL.
- Altlık harita: OpenFreeMap (OpenMapTiles şeması, © OpenStreetMap katkıcıları).
- MapLibre GL JS (BSD-3), mgrs (MIT): `frontend/vendor/` altında lisanslarıyla birlikte.
