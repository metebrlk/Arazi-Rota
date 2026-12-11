# Kalibrasyon: Hatay - Antakya / Defne

Uygun patika: 316. Eğitim: 158, test: 158 (ayrık kümeler, seed 7).
Tolerans 60 m, uzunluk 800-6000 m. Modeller OSM yollarını görmüyor.

## Eğitim (koordinat iniş)
```
Başlangıç (varsayılan katsayılar): eğitim ortalama örtüşme %73.89
  tur 1, Ağaçlık / orman        -> 0.8   eğitim %76.75
  tur 1, Çalılık                -> 0.8   eğitim %76.83
  tur 1, Çayır                  -> 0.9   eğitim %76.94
  tur 1, Tarım alanı            -> 1.0   eğitim %77.02
  tur 1, Yapılaşmış alan        -> 0.5   eğitim %77.02
  tur 1, Çıplak / seyrek bitki  -> 0.3   eğitim %77.43
  tur 2, Ağaçlık / orman        -> 0.8   eğitim %77.43
  tur 2, Çalılık                -> 0.6   eğitim %77.52
  tur 2, Çayır                  -> 0.9   eğitim %77.52
  tur 2, Tarım alanı            -> 1.0   eğitim %77.52
  tur 2, Yapılaşmış alan        -> 0.9   eğitim %77.81
  tur 2, Çıplak / seyrek bitki  -> 0.3   eğitim %77.81
  tur 3, Ağaçlık / orman        -> 0.8   eğitim %77.81
  tur 3, Çalılık                -> 0.6   eğitim %77.81
  tur 3, Çayır                  -> 0.9   eğitim %77.81
  tur 3, Tarım alanı            -> 1.0   eğitim %77.81
  tur 3, Yapılaşmış alan        -> 0.9   eğitim %77.81
  tur 3, Çıplak / seyrek bitki  -> 0.3   eğitim %77.81
```

| Sınıf | Varsayılan | Kalibre |
|---|---|---|
| Ağaçlık / orman | 0.55 | 0.80 |
| Çalılık | 0.65 | 0.55 |
| Çayır | 0.90 | 0.95 |
| Tarım alanı | 0.80 | 1.00 |
| Yapılaşmış alan | 0.50 | 0.95 |
| Çıplak / seyrek bitki | 0.85 | 0.30 |

## Test kümesi

| Model | Ortalama örtüşme % | Medyan % | Rota yok |
|---|---|---|---|
| tobler | 73.5 | 79.3 | 0 |
| arazi_varsayilan | 73.2 | 76.0 | 0 |
| arazi_kalibre | 74.1 | 81.8 | 0 |
| duz_cizgi | 65.4 | 66.5 | 0 |

Eşleştirilmiş karşılaştırmalar (test kümesi, örtüşme farkı, yüzde puan):

| Karşılaştırma | Ort. fark | %95 GA (bootstrap) | Daha iyi / eşit / daha kötü | Wilcoxon p |
|---|---|---|---|---|
| arazi_kalibre − tobler | +0.62 | [-2.38, +3.65] | 49 / 54 / 55 | 0.926 |
| arazi_kalibre − arazi_varsayilan | +0.97 | [-1.96, +3.91] | 43 / 71 / 44 | 0.652 |
| arazi_varsayilan − tobler | -0.35 | [-3.66, +3.10] | 55 / 50 / 53 | 0.668 |
| tobler − duz_cizgi | +8.13 | [+4.63, +12.01] | 79 / 28 / 51 | 0.000187 |

Eğitim skoru (kalibre): %77.81. Süre: 4.3 dk.
