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

## Jüride dürüstlük neden avantaj
"Önerdiğimiz ek bileşen işe yaramadı" demek zayıflık değil, yöntemin sağlam olduğunun kanıtıdır.
Jüri, her şeyi olumlu bulan bir öğrenci çalışmasından şüphelenir. Senin cevabın: "Ölçtük, eğim
belirleyici, arazi örtüsü bu çözünürlükte ve bu veriyle ayırt edilemiyor; sebepleri şunlar."

## Alıştırma
1. `results/antakya/calibration.md` ve `results/amanos/calibration.md`'yi oku, tabloları kendi
   cümlelerinle anlat.
2. `evaluate_models.py --tolerance 30` ile çalıştır. Sonuçlar nasıl değişti, neden?

## Kendini test et
- Neden test kümesini kalibrasyonda kullanmıyoruz?
- p = 0.45 ne demek? "Fark yok" demek mi?
- Düz çizgi kıyas tabanı neden gerekli?
