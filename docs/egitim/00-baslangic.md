# Ders 0: Başlangıç

## Amaç
Projeyi çalıştırmak, klasörlerin ne işe yaradığını bilmek ve haritaya tıkladığında arka planda
ne olduğunu baştan sona takip edebilmek.

## Çalıştırma
```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/Mac: source .venv/bin/activate)
pip install -r backend/requirements-dev.txt
cd backend
uvicorn app.main:app --reload     # http://localhost:8000
pytest -q                         # testler
```
`--reload`: kodu kaydettiğinde sunucu kendini yeniden başlatır. Windows'ta kısa yol: repo kökündeki
`baslat.bat`. Başka bölge açmak için `baslat.bat samandag` (bölgeler: `antakya`, `amanos`, `samandag`).

Sonraki derslerde "`deneme.py` olarak kaydet" denince dosyayı `backend/` içine koy ve oradan çalıştır.
İşin bitince sil, repoya ekleme.

## Mimari (tek cümleyle)
Tarayıcıdaki **ön yüz** (HTML + JavaScript, `frontend/`) haritayı çizer ve kullanıcı tıklamalarını
toplar; hesap gerektiren her şeyi HTTP ile **arka uca** (Python + FastAPI, `backend/app/`) sorar.
Arka uç, açılışta bölgenin raster verisini (`data/antakya/`) belleğe yükler ve cevabı JSON olarak döner.

```
Tarayıcı (MapLibre)  --POST /api/route {points, params}-->  FastAPI (main.py)
                                                              |-> graph.py: maliyet grafı (önbellekli)
                                                              |-> routing.py: Dijkstra + istatistik
                     <------------- GeoJSON + istatistik ------
```

## Hangi dosya ne yapıyor?
| Grup | Dosyalar | Ders |
|---|---|---|
| Temel | `region.py`, `coords.py`, `costmodel.py`, `graph.py`, `routing.py` | 1-4 |
| Alan ve saha analizi | `analysis.py`, `lpb.py`, `coverage.py`, `hlz.py`, `track.py` | 5-6 |
| Araç ve hasar | `vehicle.py` | 9, 12 |
| Su ve deniz | `water.py`, `coast.py`, `weather.py` | 10, 11, 13 |
| Dışa açılan kapı | `main.py` (HTTP uç noktaları), `layers.py` (PNG), `gpx.py` | 0, 7 |

## Bir yürüyüş rotasının yolculuğu
1. `app.js` → `map.on("click")` → `handlePoint` → `addWaypoint`: nokta listeye eklenir.
2. İki nokta olunca `updateRoute()` → `api("route", {points, params})`.
3. `main.py` → `route()` → `_route()` → `state().graphs.get(params)`: bu parametrelerle graf daha önce
   kurulduysa bellekten gelir, kurulmadıysa `build_graph` ile kurulur (1 sn'nin altında).
4. `routing.find_route` her bacak için Dijkstra çalıştırır, yolu geri izler, istatistikleri hesaplar.
5. Cevap GeoJSON `Feature` olarak döner; `refreshRoutes()` çizgiyi ve paneli günceller.

## Önemli kavramlar
- **API uç noktası:** `@app.post("/api/route")` gibi süslü satırlar (decorator) bir URL'yi bir Python
  fonksiyonuna bağlar.
- **Pydantic modeli:** `RouteRequest` gibi sınıflar gelen JSON'u doğrular. Hatalı veri gelirse
  FastAPI otomatik 422 hatası döner. Sunucu çalışırken http://localhost:8000/docs adresinde hepsini görürsün.
- **`lru_cache`:** `state()` fonksiyonu ilk çağrıda veriyi yükler, sonra hep aynı nesneyi döner.

## Alıştırma
1. http://localhost:8000/docs adresini aç, `/api/point` uç noktasını "Try it out" ile dene.
2. `main.py` içindeki `health()` fonksiyonuna `"version": app.version` ekle, tarayıcıda
   `/api/health` adresine bak.

## Jüri sorarsa
**"Sistemi iki cümlede anlatın."**
Tarayıcıdaki harita tıklamaları toplar, Python sunucusu araziyi bir ağ gibi modelleyip en hızlı yolu ve arama
alanlarını hesaplar. Harita ve arazi verisi yerelde durur, bu yüzden temel özellikler internetsiz çalışır.

**"Tamamen çevrimdışı mı?"**
Rota, arama alanı ve görüş alanı evet. Güncel debi, yağış, akıntı ve rüzgâr internetten gelir; internet yoksa
elle girilir. Çevrimdışı altlık haritanın da önceden indirilmiş olması gerekir.

## Kendini test et
- Ön yüz neden rotayı kendisi hesaplamıyor?
- Graf neden önbellekte tutuluyor? Hangi durumda yeniden kurulur?
- `/docs` sayfası nereden geliyor?

<details><summary>Cevaplar</summary>

- Hesap 850 bin düğümlük veri ve bilimsel Python kütüphaneleri ister; tarayıcıya taşımak yavaş ve zor olurdu.
- Kurulumu pahalı, kullanımı ucuz olduğu için. Eğim sınırı, enkaz, hız ya da model değişince yeniden kurulur.
- FastAPI, uç nokta tanımlarından ve Pydantic modellerinden otomatik üretir.
</details>
