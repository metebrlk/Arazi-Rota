# Ders 5: Alan analizleri

## Ulaşılabilirlik (analysis.py → reachability)
"Bu noktadan 60 dakikada nereye yürünür?" = süre sınırlı Dijkstra (`limit=3600`). Sınırı aşan düğümler
sonsuz kalır, bu yüzden geniş bölgede bile hızlıdır (~0.05 sn).
- **"Bu noktaya" modu:** Grafın **transpozu** (`forward.T`) kullanılır: her kenar ters çevrilir.
  Böylece "oradan buraya" süreleri tek Dijkstra ile bulunur. Yönlü modelde iki sonuç farklıdır:
  tepeden aşağı yayılmak, tepeye çıkmaktan kolaydır.
- **Eş-süre çizgileri:** `skimage.measure.find_contours` raster üzerinde 10, 20, 30... dakika eğrilerini
  çıkarır (yükseklik eğrisi mantığıyla).

- **Araçla ya da karışık:** Kayıp kişi araçla gitmiş olabilir. `vehicle.reach_times` aynı hesabı araç grafında ya
  da iki katlı grafta yapar (Ders 9). Araçlı modda yalnız "bu noktadan" yönü var.

## Görüş alanı (analysis.py → viewshed)
Bir noktadan hangi piksellerin görüldüğü.
1. Gözlemciden yarıçap karesinin kenarındaki her piksele bir **ışın** çizilir.
2. Işın boyunca her pikselin gözlemciye göre **dikey açısı** (yükseklik farkı / mesafe) hesaplanır.
3. "Şimdiye kadarki en büyük açı" (`np.maximum.accumulate`) ufuk çizgisidir. Bir pikselin hedef
   yüksekliği bu ufkun üstündeyse görünür.
4. **Dünya eğriliği:** Uzak noktalar `d² / 2R` kadar "aşağıda" kalır; atmosferik kırılma bunun
   ~%13'ünü geri kazandırır.

Testler fiziksel durumlarla doğrulanır: düz arazide her yer görünür, duvarın arkası görünmez,
koninin tepesinden bütün yamaçlar görünür (`test_analysis.py`).

## Alıştırma
1. Arayüzde aynı noktada gözlemci yüksekliğini 1.7 m → 120 m (drone) yap, görünen alan nasıl değişiyor?
2. "Bu noktadan" ve "Bu noktaya" sonuçlarını bir tepe üzerinde karşılaştır, farkı açıkla.

## Jüri sorarsa
**"60 dakikalık alan, kişinin orada olduğu anlamına mı gelir?"**
Hayır, en hızlı yürüyüşle ulaşabileceği **üst sınırdır**. Kişi durmuş ya da yaralanmış olabilir. Nerede olma
ihtimalinin yüksek olduğu ayrı bir sorudur (Ders 6).

**"Görüş alanında ağaçlar hesapta mı?"**
Kısmen. Yüzey modeli ağaç ve bina tepelerini içerir ama 30 m'de yumuşatılmış hâlde. Tek bir binanın gölgesi
görünmez; telsiz kapsaması için de yalnız kaba bir ön elemedir.

## Kendini test et
- Transpoz graf neden "bu noktaya" sorusunu cevaplar?
- Viewshed'de neden pikselin kendi açısıyla değil, **önceki** piksellerin en büyük açısıyla kıyaslıyoruz?

<details><summary>Cevaplar</summary>

- Her kenar ters çevrilince "hedeften çıkan" yol, gerçekte "hedefe gelen" yol olur.
- Bir noktayı kapatan şey gözlemciyle arasındaki engellerdir; kendi arkasındaki ya da kendisi değil.
</details>
