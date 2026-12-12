# Kalibrasyon: Hatay - Amanos (Nur) Dağları, Belen-Güzelyayla

Uygun patika: 239. Eğitim: 119, test: 120 (ayrık kümeler, seed 7).
Patika türleri: tümü (track dahil).
Tolerans 60 m, uzunluk 800-6000 m. Modeller OSM yollarını görmüyor.

## Eğitim (koordinat iniş)
```
Başlangıç (varsayılan katsayılar): eğitim ortalama örtüşme %73.62
  tur 1, Ağaçlık / orman        -> 0.8   eğitim %75.90
  tur 1, Çalılık                -> 0.7   eğitim %75.90
  tur 1, Çayır                  -> 0.9   eğitim %75.90
  tur 1, Tarım alanı            -> 0.8   eğitim %75.90
  tur 1, Yapılaşmış alan        -> 0.1   eğitim %76.01
  tur 1, Çıplak / seyrek bitki  -> 0.9   eğitim %76.25
  tur 2, Ağaçlık / orman        -> 0.8   eğitim %76.25
  tur 2, Çalılık                -> 0.7   eğitim %76.25
  tur 2, Çayır                  -> 0.9   eğitim %76.25
  tur 2, Tarım alanı            -> 0.8   eğitim %76.25
  tur 2, Yapılaşmış alan        -> 0.1   eğitim %76.25
  tur 2, Çıplak / seyrek bitki  -> 0.9   eğitim %76.25
```

| Sınıf | Varsayılan | Kalibre |
|---|---|---|
| Ağaçlık / orman | 0.55 | 0.75 |
| Çalılık | 0.65 | 0.65 |
| Çayır | 0.90 | 0.90 |
| Tarım alanı | 0.80 | 0.80 |
| Yapılaşmış alan | 0.50 | 0.10 |
| Çıplak / seyrek bitki | 0.85 | 0.95 |

## Test kümesi

| Model | Ortalama örtüşme % | Medyan % | Rota yok |
|---|---|---|---|
| tobler | 72.3 | 83.7 | 0 |
| arazi_varsayilan | 74.2 | 87.5 | 0 |
| arazi_kalibre | 74.1 | 87.9 | 0 |
| duz_cizgi | 61.7 | 64.9 | 0 |

Eşleştirilmiş karşılaştırmalar (test kümesi, örtüşme farkı, yüzde puan):

| Karşılaştırma | Ort. fark | %95 GA (bootstrap) | Daha iyi / eşit / daha kötü | Wilcoxon p |
|---|---|---|---|---|
| arazi_kalibre − tobler | +1.77 | [-1.91, +5.63] | 36 / 48 / 36 | 0.442 |
| arazi_kalibre − arazi_varsayilan | -0.05 | [-2.53, +2.37] | 24 / 63 / 33 | 0.99 |
| arazi_varsayilan − tobler | +1.82 | [-2.62, +6.30] | 46 / 36 / 38 | 0.455 |
| tobler − duz_cizgi | +10.62 | [+6.31, +15.04] | 65 / 23 / 32 | 6.81e-06 |

Eğitim skoru (kalibre): %76.25. Süre: 6.7 dk.
