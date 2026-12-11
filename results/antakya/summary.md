# Model karşılaştırması: Hatay - Antakya / Defne

Patika sayısı: 300, tolerans: 60 m, uzunluk: 800-6000 m

| Model | Örtüşme % (medyan) | Örtüşme % (ort.) | Ort. sapma m (medyan) | Uzunluk oranı (medyan) | Hata |
|---|---|---|---|---|---|
| tobler | 81.1 | 74.2 | 35 | 0.86 | 0 |
| arazi | 80.0 | 73.4 | 36 | 0.88 | 0 |
| arazi_egim30 | 80.0 | 73.4 | 36 | 0.88 | 0 |
| duz_cizgi | 66.7 | 65.1 | 48 | 0.85 | 0 |

Eğim bandına göre medyan örtüşme % (patika sayısı):

| Bant | n | tobler | arazi | arazi_egim30 | duz_cizgi |
|---|---|---|---|---|---|
| düz (<5°) | 40 | 72.8 | 78.4 | 78.4 | 71.2 |
| orta (5-15°) | 145 | 80.0 | 78.3 | 78.3 | 66.7 |
| dik (>15°) | 115 | 84.6 | 83.9 | 83.9 | 66.7 |

Eşleştirilmiş test (arazi vs tobler, örtüşme %): 300 patika, arazi daha iyi: 104, eşit: 93, daha kötü: 103. Wilcoxon p = 0.5216
