# Model karşılaştırması: Hatay - Amanos (Nur) Dağları, Belen-Güzelyayla

Patika sayısı: 239, tolerans: 60 m, uzunluk: 800-6000 m

| Model | Örtüşme % (medyan) | Örtüşme % (ort.) | Ort. sapma m (medyan) | Uzunluk oranı (medyan) | Hata |
|---|---|---|---|---|---|
| tobler | 83.3 | 73.5 | 34 | 0.82 | 2 |
| arazi | 87.5 | 74.5 | 32 | 0.83 | 2 |
| arazi_egim30 | 87.5 | 74.5 | 32 | 0.83 | 2 |
| duz_cizgi | 65.0 | 64.0 | 48 | 0.81 | 0 |

Eğim bandına göre medyan örtüşme % (patika sayısı):

| Bant | n | tobler | arazi | arazi_egim30 | duz_cizgi |
|---|---|---|---|---|---|
| düz (<5°) | 26 | 100.0 | 100.0 | 100.0 | 100.0 |
| orta (5-15°) | 97 | 85.7 | 87.5 | 87.5 | 69.4 |
| dik (>15°) | 116 | 79.5 | 78.2 | 78.2 | 53.5 |

Eşleştirilmiş test (arazi vs tobler, örtüşme %): 237 patika, arazi daha iyi: 88, eşit: 81, daha kötü: 68. Wilcoxon p = 0.1784
