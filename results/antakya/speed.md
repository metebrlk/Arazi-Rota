# Hız doğrulaması (GPS izleri): Hatay - Antakya / Defne

Toplam 6 parça, 1 tanesi yürüyüş filtresini geçti. 352 adım (~50 m).
İzler ikiye bölündü: eğitim 0 adım (0 iz), test 352 adım (1 iz).
Uyarı: kümelerden biri 100 adımdan küçük, sonuçlar güvenilir değil.

## Eğitimden öğrenilen katsayılar (gözlenen hız / yönlü Tobler, medyan)

| Zemin | Adım (eğitim) | Varsayılan | Öğrenilen |
|---|---|---|---|

## Test kümesi

| Model | Medyan mutlak log hata | Sistematik sapma (gerçek/model) | Parça süre hatası (medyan) |
|---|---|---|---|
| tobler | 0.117 | x1.08 | %4.2 |
| yonlu_tobler | 0.089 | x1.02 | %10.7 |
| arazi_varsayilan | 0.091 | x1.02 | %7.5 |
| arazi_ogrenilen | 0.091 | x1.02 | %7.5 |

Eşleştirilmiş fark (medyan mutlak log hata, negatif = ilk model daha iyi), %95 bootstrap GA:

- yonlu_tobler − tobler: -0.029 [-0.050, -0.012]
- arazi_varsayilan − yonlu_tobler: +0.002 [-0.001, +0.010]
- arazi_ogrenilen − yonlu_tobler: +0.002 [-0.001, +0.010]
- arazi_ogrenilen − arazi_varsayilan: +0.000 [+0.000, +0.000]

## Eğime göre medyan hız (test, km/s)

| Eğim aralığı | n | Gözlenen | Yönlü Tobler |
|---|---|---|---|
| -0.10 .. -0.03 | 41 | 5.24 | 5.71 |
| -0.03 .. +0.03 | 259 | 5.17 | 5.07 |
| +0.03 .. +0.10 | 39 | 5.15 | 4.34 |
