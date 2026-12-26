# Ders 8: Araştırma ve istatistik

Bu ders 2242 raporunun "Yöntem" ve "Bulgular" kısmını savunabilmen için en önemlisi.

## Soru
"Arazi örtüsü eklenmiş yönlü model, klasik Tobler'den daha iyi mi?"

## Deney 1: Güzergah (OSM patikaları)
- **Fikir:** OSM'deki patikalar insanların gerçekte seçtiği yollardır. Modele patikanın iki ucunu ver,
  **yolları göstermeden** rota çizdir, patikaya ne kadar yakın düştüğünü ölç (örtüşme %).
- **Kıyas tabanı (baseline):** Düz çizgi. Bir model düz çizgiyi geçemiyorsa hiçbir şey öğrenmemiştir.
- **Eğitim/test ayrımı (`calibrate.py`):** Katsayılar patikaların yarısında ayarlanır, diğer yarısında
  ölçülür. Aynı veride ayarlayıp ölçseydik sonuç yapay olarak iyi çıkardı (**aşırı uyum**).
- **Eşleştirilmiş test:** Aynı patikada iki modelin farkına bakılır. **Wilcoxon işaretli sıralar
  testi** dağılım varsaymaz. **Bootstrap güven aralığı:** veriden 5000 kez yerine koyarak örnekleyip
  ortalama farkın %95 aralığını buluruz. Aralık sıfırı içeriyorsa fark anlamlı değil.

**Bulgu (iki bölge):** Tobler düz çizgiden anlamlı iyi (+8 ve +11 puan). Arazi örtüsü anlamlı katkı
yapmıyor. Bu bir **negatif sonuçtur** ve olduğu gibi raporlanır.

## Deney 2: Hız (GPS izleri, `evaluate_speed.py`)
Güzergah değil, **hız** ölçülür: GPS izleri ~50 m'lik adımlara bölünür, her adımın gerçek hızı
modelin tahmin ettiği hızla kıyaslanır. Araç ve bisiklet izleri hız filtresiyle elenir.
Ölçüt: `|ln(gerçek / tahmin)|` (log hata simetriktir: 2 kat hızlı ve 2 kat yavaş aynı cezayı alır).

**Sonuç: yok.** Antakya ve Amanos'ta yürüyüş filtresini geçen yalnız **birer iz** kaldı ve eğitim kümesi boş
çıktı. Amanos izi dik yokuşta da ~4 km/sa gittiği için yürüyüş bile olmayabilir. Bu deneyden "model hızı doğru
tahmin ediyor" sonucu **çıkarılamaz**. Altyapı hazır, eksik olan veri.

## Sınama 3: Su modeli (iki gerçek vaka)
İstatistiksel bir deney değil, davranış kontrolü. Ayrıntısı Ders 13'te.

## Kanıt tablosu (aklında kalsın)
| Bölüm | Kanıt | Durum |
|---|---|---|
| Eğimin güzergaha etkisi | İki bölge, eğitim/test, p < 0,001 | Destekleniyor |
| Arazi örtüsünün katkısı | Aynı deney, fark anlamsız | Gösterilemedi |
| Yürüme hızı | Bölge başına 1 iz | Sonuç yok |
| Akarsu sürüklenmesi | 2 vaka, ikisi de ayarda kullanıldı | Doğrulanmadı |
| Deniz, araç hızı, hasar çarpanı, olasılık haritası | Yok | Sınanmadı |

## Jüride dürüstlük neden avantaj
"Önerdiğimiz ek bileşen işe yaramadı" demek zayıflık değildir; sonucu önceden belirlemeden ölçtüğünü gösterir.
Jüri, her şeyi olumlu bulan bir öğrenci çalışmasından şüphelenir. Senin cevabın: "Ölçtük, eğim
belirleyici, arazi örtüsü bu çözünürlükte ve bu veriyle ayırt edilemiyor; sebepleri şunlar."

## Alıştırma
1. `results/antakya/calibration.md` ve `results/amanos/calibration.md`'yi oku, tabloları kendi
   cümlelerinle anlat.
2. Repo kökünde `python scripts/evaluate_models.py data/antakya --samples 60 --tolerance 30 --out results/deneme`
   çalıştır, sonra aynısını `--tolerance 60` ile yap. Sonuçlar nasıl değişti, neden? Bitince `results/deneme`
  klasörünü sil.

## Jüri sorarsa
**"OSM patikası insanların gerçekten yürüdüğü yol mu?"**
Tam değil, ve bu çalışmanın en zayıf yeri. Örneklemin yaklaşık %98'i toprak yol (tarla ve orman yolu); bunlar parsel
sınırlarına göre de çizilir. Bulgumuz "eğim, var olan yolların güzergahını açıklıyor" şeklinde okunmalı.

**"Arazi örtüsü etkisiz mi yani?"**
Bunu söyleyemeyiz. Bu veri ve bu çözünürlükte bir katkı **gösteremedik**. Güven aralığı küçük bir faydayı da küçük
bir zararı da dışlamıyor.

**"60 metre eşiğini neden seçtiniz?"**
İki piksel genişliği: ızgara hatasını affedecek kadar geniş, yanlış vadiyi doğru saymayacak kadar dar.

## Kendini test et
- Neden test kümesini kalibrasyonda kullanmıyoruz?
- p = 0.45 ne demek? "Fark yok" demek mi?
- Düz çizgi kıyas tabanı neden gerekli?

<details><summary>Cevaplar</summary>

- Katsayılar o veriye göre ayarlandığı için sonuç yapay olarak iyi çıkar.
- "Fark yokken bu kadar ya da daha büyük bir fark görme olasılığı %45" demek. Fark olmadığını kanıtlamaz.
- İki nokta yakınsa her makul rota patikaya yakın düşer. Düz çizgi, "hiç zekâ olmadan" kaç puan alındığını gösterir.
- Alıştırma 2: Eşik daralınca bütün örtüşme yüzdeleri düşer; önemli olan modellerin sıralamasıdır.
  60 patikalık bu deneme yalnız alıştırma içindir; raporda tam örneklemin sonuçları kullanılır.
</details>
