# Ders 6: Saha özellikleri

## Kayıp kişi olasılık haritası (lpb.py)
Arama-kurtarmada "kişi nerede olabilir?" sorusunun istatistiksel cevabı. ISRID veritabanı, kişi türüne
göre son görülme noktasına (IPP) uzaklıkların yüzdeliklerini verir (ör. yürüyüşçü: %50'si 2.9 km içinde).
1. **Log-normal uydurma:** Mesafeler sağa çarpık dağılır. `ln(q) = μ + σ·z` doğrusu dört yüzdeliğe
   en küçük kareler ile oturtulur (`np.polyfit`). `z`: standart normal yüzdelikleri.
2. **Halka yoğunluğu:** Aynı uzaklıktaki bütün pikseller olasılığı paylaşır; uzaklık arttıkça halka
   büyür, piksel başına olasılık `f(d) / 2πd` olur.
3. **Arazi modu (projenin katkısı):** `d` = yürüme süresi × düz zemin hızı. Dik yamacın arkası,
   aynı kuş uçuşu mesafedeki vadiden daha az olası. Doğrulanmamış bir öneri olduğunu açıkça söylüyoruz.
4. **Sektörler:** Olasılığın %95'i k-ortalamalar ile N parçaya bölünür. Öncelik = birim alandaki
   olasılık (aynı ekip-saatle en çok olasılığı tarayan sektör önce).

## Çoklu gözcü yerleşimi (coverage.py)
"3 drone ile bu alanı en iyi nereden görürüm?" = **maksimum kapsama problemi**, NP-zor.
**Açgözlü algoritma:** Her adımda henüz görülmeyen alanı en çok artıran tepeyi seç. Kapsama fonksiyonu
"azalan getirili" (submodüler) olduğu için açgözlü çözüm optimumun en az %63'ünü garanti eder.
Bu, jüride iyi bir "neden bu algoritma" cevabıdır.

## Helikopter iniş alanı (hlz.py)
Morfolojik görüntü işleme:
- **Aşındırma (erosion):** "2x2'lik kare tamamen sığıyor mu?" Sığmayan kenar pikselleri silinir.
- **Genişletme (dilation):** Orman ve yapıyı 1 piksel büyütüp **engel payı** oluşturur.
- **Bağlı bileşen etiketleme (`ndimage.label`):** Bitişik uygun pikselleri tek aday alan yapar.

## GPS izi (track.py)
Ekibin gerçek izi, grafın kenar ağırlıklarıyla **kendi güzergahı boyunca** yürütülür. "Model bu
yolu ne kadar sürede tahmin ediyor" ile "gerçekte ne kadar sürdü" kıyaslanır. Plan rotasından
sapma KD-ağacı ile ölçülür.

## Görev kartı (`features.js` → `openSheet`)
Rota, sektörler, iniş alanları, araç rotası ve su sürüklenmesi sonuçlarını tek yazdırılabilir sayfada toplar.

## Alıştırma
1. Aynı IPP için "Kuş uçuşu" ve "Arazi" modlarını karşılaştır. Sektör 1 nereye kaydı, neden?
2. İniş alanında azami eğimi 3°'ye indir. Kaç aday kaldı?
3. `PROFILES`'a kendi bulduğun bir profil ekle (kaynağını yaz).

## Jüri sorarsa
**"ISRID verisi Türkiye'yi temsil eder mi?"**
Bilmiyoruz. Uluslararası bir veritabanı; Türkiye için benzer açık bir kayıt kullanamadık. Yüzdelikler arayüzde
elle değiştirilebilir, yani yerel istatistik çıkarsa doğrudan girilir.

**"Arazi modundaki olasılık haritasını doğruladınız mı?"**
Hayır. Kuş uçuşu mesafe yerine yürüme süresi kullanmak bizim önerimiz. Doğrulamak için son görülme ve bulunma
noktası bilinen gerçek kayıtlar gerekir.

**"İniş alanına helikopter gerçekten inebilir mi?"**
Yalnız aday gösteriyoruz. Elektrik teli, zemin sertliği, toz ve rüzgâr veride yok. Kararı pilot verir.

## Kendini test et
- Neden normal değil log-normal dağılım?
- Açgözlü algoritma neden en iyi çözümü garanti etmez, ama neden yine de iyidir?
- Aşındırma ve genişletme sırası değişse ne olurdu?

<details><summary>Cevaplar</summary>

- Mesafe negatif olamaz ve çoğu kişi yakında, az sayıda kişi çok uzakta bulunur: sağa çarpık.
- Her adımda en iyisini seçmek bütünün en iyisini garanti etmez; ama azalan getiri sayesinde en az %63'ü garantidir.
- Önce genişletip sonra aşındırmak uygun alandaki delikleri doldurur, tehlikeli yerleri uygun gösterebilirdi.
</details>
