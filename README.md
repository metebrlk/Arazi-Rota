# Arazi Rota

Afet sonrası arama-kurtarma ekipleri için **arazi farkında yaya rota ve alan analizi aracı**.
Yol ağına bağlı kalmadan arazinin eğimine, yönüne, örtüsüne ve (deprem sonrası) yapılaşmış
alanlardaki enkaza göre en hızlı yürüme rotasını hesaplar. Bir noktadan belirli sürede
ulaşılabilecek alanı ve bir gözlem noktasından görülebilen alanı çıkarır. Bulut servisine
bağımlı değildir: Docker ile tek bilgisayarda, internet olmadan da çalışır.

Pilot bölge: **Hatay, Antakya ve Defne çevresi** (6 Şubat 2023 depremleri), 30 m çözünürlük.

## Özellikler

**Rota: yürüyerek, araçla, araç + yürüyüş**
- Üç ulaşım modu: sadece yürüyüş, sadece araç, karışık (araç gidebildiği yere kadar, sonra yürüyüş;
  aracın bırakılacağı yeri algoritma kendisi seçer ya da bilinen park yeri girilir)
- Araç tipleri: binek, 4x4, motosiklet. Her yol türünde (OSM highway) hız ve toprak yol / patikada
  eğim sınırı ayrı; 4x4 ve motosiklet isteğe bağlı yol dışına çıkabilir
- Sonuç: X km araç + Y km yürüyüş ve süreleri, haritada iki renk
- İsteğe bağlı deprem hasar verisi (Copernicus EMS EMSR648, Antakya, Şubat 2023): yıkık yol kapalı,
  hasarlı yapı adası yanındaki yollar yavaş
- Ara noktalı rota (sürükle-bırak, sağ tıkla silme, Shift+tık ile en uygun yere ara nokta ekleme)
- İki maliyet modeli: *Arazi modeli* (yönlü Tobler + arazi örtüsü + OSM yol/patika + enkaz cezası)
  ve *Klasik Tobler* (sadece eğim). İkisi aynı anda çizilip karşılaştırılabilir.
- Ekip profilleri: normal, yüklü, gece, sedyeyle taşıma (hız katsayısı)
- Azami eğim sınırı, enkaz katsayısı, yol kullanımı ayarlanabilir
- Mesafe, süre, tırmanış/iniş, en dik nokta, arazi örtüsü ve zemin dağılımı
- Etkileşimli yükseklik profili (grafikte gezinince haritada konum gösterilir)
- GPX (izleme + ara noktalar) ve GeoJSON dışa aktarma, rotayı bağlantı olarak paylaşma

**Suda kaybolan kişi: akıntıyla sürüklenme**
- Akarsu ağı yükseklik verisinden çıkarılır (priority-flood + D8), düşme noktası en yakın akarsuya taşınır
- Manning denklemi + hidrolik geometri ile hız, 2000 parçacıklı Monte Carlo sürüklenme
- Köprü ve keskin kıvrımlarda takılma, batmış cesedin dipte yavaş ilerlemesi, su sıcaklığına bağlı yüzeye çıkış
- 1 sa / 6 sa / 1 gün / 3 gün olasılık dağılımı ve öncelikli arama noktaları
- İnternet varsa GloFAS nehir debisi (günlük seri) ve Open-Meteo yağış/sıcaklık; küçük derede yağıştan
  rasyonel yöntemle debi tahmini. İnternet yoksa debi elle girilir
- OSM akarsu, köprü, baraj ve savak verisi (varsa) akış ağını ve takılma noktalarını iyileştirir
- Denizde sürüklenme (Samandağ bölgesi): yüzey akıntısı + rüzgâr etkisi (leeway), kıyıya vurma;
  internet varsa Open-Meteo Marine akıntı ve rüzgâr serisi
- İki kamuya açık Asi vakasıyla sınandı (`results/validation/water_cases.md`): ilk sürüm tutmadı,
  düzeltildi, taşkında uzak taşınmayı hâlâ az tahmin ediyor
- Sınır: derinlik ve dip verisi yok; sonuç kesin konum değil, öncelikli arama koridorudur

**Arama alanı (ulaşılabilirlik)**
- Kişi yürüyerek, araçla ya da araçla gidip yürüyerek hareket ediyor olabilir
- *Bu noktadan*: kayıp kişinin son görüldüğü yerden X dakikada yürüyerek ulaşabileceği alan
- *Bu noktaya*: ekibin X dakikada toplanma alanına hangi bölgelerden ulaşabileceği
- Yönlü model sayesinde iki sonuç farklıdır (yokuş aşağı yayılmak yokuş yukarıdan kolaydır)
- Eş-süre çizgileri ve alan (km²)

**Görüş alanı (viewshed)**
- Gözcü, bina, drone (50 / 120 m) yüksekliği seçenekleri, hedef yüksekliği, 15 km'ye kadar yarıçap
- Dünya eğriliği ve atmosferik kırılma düzeltmesi. Telsiz röle ve drone konumu planlamak için.

**Kayıp kişi olasılığı ve arama sektörleri**
- Son görülme noktasından ISRID yüzdelik mesafelerine (yürüyüşçü, demans hastası ya da özel) log-normal
  dağılım uydurulur, her piksele olasılık verilir
- *Arazi* modunda kuş uçuşu mesafe yerine yürüme süresinden türetilen eşdeğer mesafe kullanılır
- Olasılığın %95'i öncelik sıralı N sektöre bölünür (POA ve birim alan olasılığı ile)

**Çoklu gözcü / telsiz röle yerleşimi**
- Bir yürüme alanını ya da daireyi en iyi gören N tepeyi açgözlü maksimum kapsama algoritmasıyla seçer
- Her gözcünün kattığı alan ve toplam kapsama yüzdesi, görülmeyen "kör" alanlar haritada

**Helikopter iniş alanı (HLZ) adayları**
- Eğim, açık zemin, asgari boyut ve orman/yapıdan uzaklık ölçütleriyle aday alanlar
- Seçili noktadan her adaya yürüme süresi ve buna göre sıralama

**Saha kullanımı**
- Yazdırılabilir görev kartı: harita, yaya/araç rotası, su sürüklenmesi, iniş alanları, sektörler
- GPX izi yükleme: gerçek süre ile model tahmini, plan rotasından sapma

**Harita ve koordinat**
- Gölgeli kabartma, eğim sınıfları, arazi örtüsü, OSM yol ve akarsu katmanları (saydamlık ayarlı)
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

Kodu adım adım öğrenmek için: [docs/egitim](docs/egitim/README.md)

### OSM yol ve patikalarını eklemek

Repodaki Antakya verisinde OSM katmanı boştur. Eklemek için (internet gerekir, ~1 dk):

```bash
python scripts/prepare_region.py regions/antakya.json
```

Bu komut DEM ve arazi örtüsünü de yeniden indirir. Ardından araştırma deneyi:

```bash
python scripts/evaluate_models.py data/antakya --samples 200 --out results/antakya
```

### Çevrimdışı altlık harita

Sahada internet olmayabilir. Bölgenin sokak/yol/yer adı karolarını tek bir dosyaya indirmek için
(internet gerekir, bir kez):

```bash
python scripts/prepare_basemap.py regions/antakya.json regions/amanos.json
```

Sunucu yeniden başlatılınca "Katman" sekmesinde "Çevrimdışı (yerel PMTiles)" altlığı varsayılan olur.

### GPS izleriyle hız doğrulaması

```bash
python scripts/fetch_gps_traces.py regions/antakya.json
python scripts/evaluate_speed.py data/antakya --out results/antakya
```

### Yeni bölge

`regions/antakya.json` dosyasını kopyalayıp `bbox` (boylam/enlem) ve `crs` (UTM dilimi) değerlerini
değiştirin, `prepare_region.py` ile hazırlayın ve `REGION=<id>` ile başlatın. Su yapıları için
`python scripts/fetch_water_features.py regions/<id>.json` çalıştırın.

Hazır bölgeler: `antakya` (varsayılan), `amanos`, `samandag` (kıyı ve Asi ağzı). Windows'ta
`baslat.bat samandag` ile kıyı bölgesi açılır.

## Proje yapısı

```
backend/app/
  region.py      bölge verisini yükleme, koordinat dönüşümleri
  costmodel.py   Tobler fonksiyonu, arazi örtüsü ve yol katsayıları
  graph.py       ızgarayı 16 yönlü, yönlü grafa çevirme + Dijkstra (scipy)
  routing.py     ara noktalı rota ve istatistikler
  analysis.py    ulaşılabilirlik ve görüş alanı
  vehicle.py     araç / karışık (araç + yürüyüş) rota ve ulaşılabilirlik
  water.py       akarsu ağı ve suda sürüklenme simülasyonu
  weather.py     GloFAS debisi, Open-Meteo yağış/sıcaklık, deniz akıntısı ve rüzgâr (internet varsa)
  coast.py       denizde sürüklenme (akıntı + leeway)
  lpb.py         kayıp kişi olasılık haritası ve arama sektörleri
  coverage.py    çoklu gözcü yerleşimi (maksimum kapsama)
  hlz.py         helikopter iniş alanı adayları
  track.py       GPS izi analizi ve plan karşılaştırması
  layers.py      raster katmanları PNG'ye çevirme
  coords.py      DD / DMS / MGRS ayrıştırma ve biçimleme
  main.py        FastAPI uç noktaları
frontend/        MapLibre GL tabanlı arayüz (derleme adımı yok): app.js çekirdek, features.js saha özellikleri,
                 travel.js ulaşım modları, water.js suda sürüklenme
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
