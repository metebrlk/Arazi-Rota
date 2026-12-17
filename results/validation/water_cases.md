# Suda sürüklenme: kamuya açık vakalarla sınama

Küçük örneklem (2 vaka). İstatistiksel doğrulama değildir; modelin davranışının gerçekle
çelişip çelişmediğine bakılır.

## Vaka 1: Turunçlu (Defne) -> Asi ağzı (Samandağ), Şubat 2026, 9 gün

Akış yolu uzunluğu (düşme noktası -> deniz): 41.9 km. Nehre taşıma: 30 m; bölge geçişinde 0 m.

Debi: GloFAS Asi ana kolu, 104-163 m³/s (taşkına yakın). Kişi batmış kabul edildi.

| Su sıcaklığı (°C) | Saat | Medyan mesafe (km) | Denize ulaşmış | Takılı |
|---|---|---|---|---|
| 8 | 24 | 5.7 | %0 | %55 |
| 8 | 72 | 8.0 | %0 | %78 |
| 8 | 144 | 8.2 | %1 | %84 |
| 8 | 216 | 9.3 | %3 | %84 |
| 10 | 24 | 5.7 | %0 | %55 |
| 10 | 72 | 8.0 | %0 | %78 |
| 10 | 144 | 8.2 | %1 | %84 |
| 10 | 216 | 9.4 | %8 | %83 |
| 12 | 24 | 5.7 | %0 | %55 |
| 12 | 72 | 8.0 | %0 | %78 |
| 12 | 144 | 8.9 | %2 | %82 |
| 12 | 216 | 11.1 | %12 | %81 |

Gerçek: beden 9. günde (216 sa) denize döküldüğü yerde bulundu.

## Vaka 2: düşük debide batmış ceset (Demirköprü benzeri)

Gerçek: beden düştüğü yerden yaklaşık 20 m ileride, 3 m derinlikte bulundu (bölge dışı).
Model, Antakya içindeki Asi noktasında 5 m³/s ile çalıştırıldı.

| Saat | 100 m içinde | 500 m içinde | Medyan (m) |
|---|---|---|---|
| 1 | %64 | %100 | 74 |
| 6 | %47 | %82 | 107 |
| 24 | %44 | %72 | 113 |

## İlk sürümün sonucu (düzeltmeden önce)

İlk modelde (1) dipteki ceset her akıntıda hareket ediyordu, (2) taşkında takılma en fazla
yarıya iniyordu. Sonuç iki vakada da gerçekle çelişti:

Vaka 1, ilk sürüm:

| Su sıcaklığı (°C) | Saat | Medyan mesafe (km) | Denize ulaşmış | Takılı |
|---|---|---|---|---|
| 8 | 24 | 4.4 | %0 | %93 |
| 8 | 72 | 4.4 | %0 | %100 |
| 8 | 144 | 4.4 | %0 | %100 |
| 8 | 216 | 4.7 | %1 | %98 |
| 10 | 24 | 4.4 | %0 | %93 |
| 10 | 72 | 4.4 | %0 | %100 |
| 10 | 144 | 4.4 | %0 | %100 |
| 10 | 216 | 5.3 | %2 | %96 |
| 12 | 24 | 4.4 | %0 | %93 |
| 12 | 72 | 4.4 | %0 | %100 |
| 12 | 144 | 4.7 | %1 | %98 |
| 12 | 216 | 6.0 | %4 | %95 |

Vaka 2, ilk sürüm:

| Saat | Medyan mesafe (km) | Denize ulaşmış | Takılı |
|---|---|---|---|---|
| 8 | 24 | 4.4 | %0 | %93 |
| 8 | 72 | 4.4 | %0 | %100 |
| 8 | 144 | 4.4 | %0 | %100 |
| 8 | 216 | 4.7 | %1 | %98 |
| 10 | 24 | 4.4 | %0 | %93 |
| 10 | 72 | 4.4 | %0 | %100 |
| 10 | 144 | 4.4 | %0 | %100 |
| 10 | 216 | 5.3 | %2 | %96 |
| 12 | 24 | 4.4 | %0 | %93 |
| 12 | 72 | 4.4 | %0 | %100 |
| 12 | 144 | 4.7 | %1 | %98 |
| 12 | 216 | 6.0 | %4 | %95 |

Gerçek: beden 9. günde (216 sa) denize döküldüğü yerde bulundu.

## Vaka 2: düşük debide batmış ceset (Demirköprü benzeri)

Gerçek: beden düştüğü yerden yaklaşık 20 m ileride, 3 m derinlikte bulundu (bölge dışı).
Model, Antakya içindeki Asi noktasında 5 m³/s ile çalıştırıldı.

| Saat | 100 m içinde | 500 m içinde | Medyan (m) |
|---|---|---|---|
| 1 | %1 | %54 | 475 |
| 6 | %1 | %30 | 958 |
| 24 | %1 | %30 | 1025 |

Yapılan iki fiziksel düzeltme: dipteki ceset için harekete geçme eşiği (0.4-0.9 m/s) ve
debiyle daha güçlü azalan takılma (10/Q)^0.5. Bu iki vaka düzeltmeyi yönlendirdiği için
artık bağımsız doğrulama sayılmaz; yeni vakalarla sınanmalıdır.

## Kaynaklar

- Vaka 1: Söz Gazetesi, 11.02.2026, https://sozgazetesi.com.tr/2026/02/11/asi-nehrinde-kaybolan-berkandan-aci-haber/
- Vaka 2: Hatay Ekspres, https://www.hatayekspres.com/asi-nehrinde-akintiya-kapilan-vatandasin-cansiz-bedenine-ulasildi/171037
- Konumlar: OpenStreetMap Nominatim; debi: GloFAS v4 (Open-Meteo Flood API); hava: Open-Meteo arşivi.
