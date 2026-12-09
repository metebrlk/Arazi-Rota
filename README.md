# Arazi Rota

Afet sonrası arama-kurtarma ekipleri için **arazi farkında yaya rota planlayıcı**.
Yol ağına bağlı kalmadan, arazinin eğimine (ileride arazi örtüsüne de) göre en hızlı
yürüme rotasını hesaplar, koordinatları enlem/boylam ve MGRS olarak gösterir,
rotayı GPX olarak dışa aktarır. Bulut servisine bağımlı değildir, Docker ile yerelde çalışır.

## Durum

Erken geliştirme (1. hafta). Şu an yapay bir yükseklik modeliyle çalışıyor.

- [x] FastAPI arka uç: `/api/route`, `/api/route.gpx`, `/api/coords`
- [x] Eğime göre maliyet (Tobler yürüyüş fonksiyonu) ve en düşük maliyetli rota
- [x] MapLibre ön yüz: nokta seçimi, rota çizimi, MGRS gösterimi, GPX indirme
- [ ] Pilot bölge için Copernicus DEM GLO-30 hazırlama
- [ ] ESA WorldCover ile arazi örtüsü maliyeti
- [ ] Kendi PMTiles altlığı (çevrimdışı)
- [ ] OSM patikalarıyla karşılaştırma (araştırma kısmı)

## Çalıştırma

Docker ile:

```bash
python scripts/make_demo_dem.py     # data/dem.tif üretir (rasterio ve pyproj gerekir)
docker compose up --build
```

Sonra tarayıcıda http://localhost:8000 adresini açın.

Docker'sız geliştirme:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt
python scripts/make_demo_dem.py
cd backend && uvicorn app.main:app --reload
```

Testler: `cd backend && pytest`

## Nasıl çalışıyor

1. Yükseklik modelinden her pikselin eğimi hesaplanır.
2. Tobler yürüyüş fonksiyonu eğimi yürüme hızına çevirir (düzde ~5 km/s).
   Bir pikseli geçme süresi = piksel boyu / hız. Bu süre pikselin "maliyeti"dir.
3. Azami eğimden dik pikseller geçilemez sayılır.
4. `scikit-image` içindeki `route_through_array` iki nokta arasında toplam
   maliyeti en düşük yolu bulur (Dijkstra benzeri).

## Veri kaynakları

- Copernicus DEM GLO-30 (© DLR e.V. 2010-2014 ve © Airbus Defence and Space GmbH 2014-2018, ESA tarafından Copernicus Programı kapsamında sağlanmıştır)
- ESA WorldCover 10 m (CC BY 4.0)
- OpenStreetMap (© OpenStreetMap katkıcıları, ODbL)
- Altlık harita (geçici): OpenFreeMap
