# Hız doğrulaması (GPS izleri): Hatay - Amanos (Nur) Dağları, Belen-Güzelyayla

Toplam 18 parça, 1 tanesi yürüyüş filtresini geçti. 569 adım (~50 m).
İzler ikiye bölündü: eğitim 0 adım (0 iz), test 569 adım (1 iz).
Uyarı: kümelerden biri 100 adımdan küçük, sonuçlar güvenilir değil.

## Eğitimden öğrenilen katsayılar (gözlenen hız / yönlü Tobler, medyan)

| Zemin | Adım (eğitim) | Varsayılan | Öğrenilen |
|---|---|---|---|

## Test kümesi

| Model | Medyan mutlak log hata | Sistematik sapma (gerçek/model) | Parça süre hatası (medyan) |
|---|---|---|---|
| tobler | 0.136 | x1.04 | %4.4 |
| yonlu_tobler | 0.168 | x0.91 | %8.1 |
| arazi_varsayilan | 0.168 | x0.92 | %6.8 |
| arazi_ogrenilen | 0.168 | x0.92 | %6.8 |

Eşleştirilmiş fark (medyan mutlak log hata, negatif = ilk model daha iyi), %95 bootstrap GA:

- yonlu_tobler − tobler: +0.033 [+0.018, +0.049]
- arazi_varsayilan − yonlu_tobler: +0.000 [-0.004, +0.003]
- arazi_ogrenilen − yonlu_tobler: +0.000 [-0.004, +0.003]
- arazi_ogrenilen − arazi_varsayilan: +0.000 [+0.000, +0.000]

## Eğime göre medyan hız (test, km/s)

| Eğim aralığı | n | Gözlenen | Yönlü Tobler |
|---|---|---|---|
| -0.40 .. -0.20 | 12 | 4.26 | 3.24 |
| -0.20 .. -0.10 | 64 | 4.26 | 4.47 |
| -0.10 .. -0.03 | 120 | 4.33 | 5.65 |
| -0.03 .. +0.03 | 156 | 4.44 | 5.15 |
| +0.03 .. +0.10 | 135 | 4.18 | 4.03 |
| +0.10 .. +0.20 | 68 | 4.02 | 3.17 |
| +0.20 .. +0.40 | 14 | 3.96 | 2.19 |
