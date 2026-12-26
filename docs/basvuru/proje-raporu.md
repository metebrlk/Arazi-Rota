---
title: "Afet Sonrası Arama-Kurtarma İçin Arazi Farkında Rota ve Arama Alanı Planlayıcı (Arazi Rota)"
subtitle: "TÜBİTAK 2242 Üniversite Öğrencileri Araştırma Proje Yarışmaları, proje raporu taslağı"
lang: tr
---

**Kategori:** Akıllı Şehirler ve Ulaşım

**Başvuru sahibi:** [Ad Soyad, üniversite, bölüm, sınıf]

**Danışman (varsa):** [Unvan, ad soyad, kurum]

**Kaynak kod:** https://github.com/metebrlk/Arazi-Rota

# Özet

Büyük depremlerden sonra yolların kapanması ve iletişimin kesilmesi, arama-kurtarma ekiplerinin sahaya ulaşmasını geciktirmektedir. Yaygın navigasyon araçları yol ağına bağlıdır ve yol dışı yürüyüşü planlamaz. Bu projede, açık verilerle çalışan ve hesaplarını yerel bilgisayarda yapan bir rota ve arama alanı planlayıcı geliştirilmiştir. Yükseklik, arazi örtüsü, yol ağı ve deprem hasar verisi 30 metrelik ortak bir ızgarada birleştirilmiş, yürüme süresi yönlü bir graf üzerinde hesaplanmıştır. Araçla ulaşım, kayıp kişi olasılık haritası, görüş alanı, helikopter iniş alanı ve suda sürüklenme modülleri aynı arayüzde toplanmıştır. Rota modeli, Hatay'ın iki bölgesinde haritalanmış yollarla karşılaştırılmıştır. Yollar modele gösterilmeden yapılan sınamada, eğime dayalı model düz çizgiye göre ortalama örtüşmeyi Antakya'da 8,1, Amanos'ta 10,6 yüzde puan artırmış ve iki fark da istatistiksel olarak anlamlı bulunmuştur. Arazi örtüsünün eklenmesi, katsayılar veriden öğrenildiğinde bile anlamlı bir katkı sağlamamıştır. Örneklemin neredeyse tamamı toprak yollardan oluştuğu için sonuç, yaya davranışının doğrudan doğrulaması sayılmamaktadır. Suda sürüklenme modeli iki gerçek vakayla düzeltilmiş, ancak taşkında uzak taşınmayı az tahmin etmeyi sürdürmüştür. Yürüme hızını sınamaya yetecek konum izi bulunamamıştır. Çalışma, bütünleşik ve yeniden üretilebilir bir ön ürün sunmakta, sahada kullanımdan önce gerçek olay kayıtlarıyla doğrulama gerektiğini göstermektedir.

**Anahtar kelimeler:** arama-kurtarma, afet yönetimi, en düşük maliyetli yol, coğrafi bilgi sistemleri, sayısal yükseklik modeli

# 1. Giriş

## 1.1 Projenin amacı ve önemi

6 Şubat 2023 Kahramanmaraş merkezli depremlerde karayolu altyapısındaki çökmeler ve ulaşım engelleri ekiplerin sahaya zamanında ulaşmasını geciktirmiş, baz istasyonlarının hasar görmesi sahadan bilgi alınmasını zorlaştırmıştır (Yıldırım ve Turan, 2026). Böyle bir durumda ekip lideri üç soruya hızlı cevap arar: Hedefe hangi güzergahtan, ne kadar sürede gidilir? Kayıp kişi bu süre içinde nereye ulaşmış olabilir? Alan hangi sırayla aranmalıdır?

Projenin amacı, bu sorulara açık veriyle ve internet bağlantısına bağlı kalmadan cevap üretebilen bir karar destek aracı geliştirmek ve rota modelinin gerçek güzergahları ne ölçüde açıkladığını ölçmektir. Araştırma soruları şunlardır:

1. Eğime dayalı bir yürüme modeli, haritalanmış gerçek güzergahları düz çizgiden daha iyi tahmin eder mi?
2. Arazi örtüsü ve hareket yönü bilgisi eklenince tahmin iyileşir mi?
3. Suda sürüklenme modeli, kamuya açık gerçek vakalarla uyumlu mudur?

## 1.2 Literatür

Yürüme hızını eğime bağlayan Tobler (1993) fonksiyonu, en düşük maliyetli yol çalışmalarında yaygın bir temeldir. Arama-kurtarmada Doherty ve diğerleri (2014), Yosemite Ulusal Parkı'nda kuş uçuşu mesafeye dayalı arama alanlarını arazi ve insan yapımı ögeleri hesaba katan bir seyahat maliyeti modeliyle karşılaştırmıştır. Danser (2018), aynı parktaki 117 yürüyüşçü olayına en düşük maliyetli yol analizi uygulamış, modellenen yolların kayıp kişilerin gerçek yolu olduğunun doğrulanmadığını belirtmiştir. Drexel ve diğerleri (2018), halka modeli ile seyahat süresi yüzeyi modelini, önerdikleri yol ağı tabanlı modelle karşılaştırmıştır.

Arazi örtüsünün etkisi konusunda Campbell ve diğerleri (2017), yürüme hızının LiDAR ile ölçülen bitki yoğunluğu, eğim ve yüzey pürüzlülüğü arttıkça düştüğünü ve en büyük etkinin yoğunluktan geldiğini göstermiştir. Campbell ve diğerleri (2024) bu üç ölçüyü tek bir modelde birleştirmiştir. Bu bulgular, sınıf etiketi taşıyan kaba arazi örtüsü haritalarının neden yetersiz kalabileceğini anlamak açısından önemlidir.

Afet tarafında HeiGIT (2023), depremden etkilenen bölge için gönüllülerin işaretlediği yol hasarını hesaba katan ve 10 dakikada bir güncellenen bir rota servisi açmıştır. Bu servis güncel yol bilgisi açısından bu projeden üstündür. Projenin hedeflediği boşluk, yol ağının dışındaki yürüyüş ile arama planlamasının aynı yerel araçta birleştirilmesidir.

## 1.3 Yenilik (özgünlük) unsuru

Kullanılan algoritmaların her biri literatürde vardır. Projenin özgün yanı bunların birleştirilmesi ve sınanmasıdır:

- Yaya, araç ve araç-yürüyüş rotaları, arama alanı, olasılık sektörleri, gözcü yerleşimi, iniş alanı ve suda sürüklenme tek bir Türkçe araçta ve ortak ızgarada toplanmıştır.
- Karışık ulaşımda aracın bırakılacağı yer önceden verilmez. İki katmanlı graf üzerinde tek bir en kısa yol aramasıyla bulunur.
- Kayıp kişi istatistikleri kuş uçuşu mesafe yerine yürüme süresinden türetilen eşdeğer mesafeyle uygulanabilir. Bu öneri henüz olay verisiyle doğrulanmamıştır.
- Rota modeli iki bölgede eğitim ve test ayrımıyla sınanmış, olumsuz sonuçlar da raporlanmıştır.

Yenilik düzeyi ulusal ölçekte uygulama ve bütünleştirme yeniliği olarak değerlendirilmektedir. Bu değerlendirme sistematik bir pazar veya patent taramasına dayanmamaktadır.

## 1.4 İlgili teknoloji alanları

Coğrafi bilgi sistemleri, uzaktan algılama, graf algoritmaları, Monte Carlo benzetimi, web haritacılığı ve afet yönetimi.

# 2. Yöntem ve teknikler

## 2.1 Çalışma alanı ve veri

Ana pilot bölge Antakya ve Defne çevresidir (yaklaşık 834 km²). Rota deneyi Amanos Dağları'nın Belen-Güzelyayla kesiminde tekrarlanmıştır. Kıyı modülü için Samandağ bölgesi hazırlanmıştır. Veri kaynakları Tablo 1'de verilmiştir.

**Tablo 1.** Veri kaynakları

| Veri | Kaynak | Kullanım |
|:-----------------|:----------------------------|:----------------------------------|
| Yükseklik | Copernicus DEM GLO-30 (ESA, t.y.) | Eğim, görüş alanı, akış ağı |
| Arazi örtüsü | ESA WorldCover 2021, 10 m (Zanaga ve diğerleri, 2022) | Zemin katsayısı; 30 m'ye indirgenmiştir |
| Yol, patika, su yapıları | OpenStreetMap katkıcıları (2026) | Rota, takılma noktaları ve deney |
| Deprem hasarı | EMSR648, AOI11 (Copernicus Emergency Management Service, 2023) | Antakya merkezinde yol ve yapı adası hasarı |
| Debi ve hava | GloFAS (Harrigan ve diğerleri, 2020) ve Open-Meteo (t.y.) | Sürüklenme; internet yoksa elle girilir |

## 2.2 Yürüme süresi ve rota

Her piksel bir düğümdür ve 16 komşusuna yönlü kenarlarla bağlanır. Antakya grafında 848.205 düğüm ve yaklaşık 13,5 milyon kenar vardır. Kenar süresi şöyle hesaplanır:

> *t* = *d* / (*v*(*g*) · *k*~zemin~ · *k*~ekip~)
>
> *v*(*g*) = 6 · exp(−3,5 · |*g* + 0,05|)

Burada *d* yatay mesafe, *g* hareket yönündeki eğim, *v* km/sa cinsinden hızdır (Tobler, 1993). Eğim yönlü olduğundan gidiş ve dönüş süreleri farklıdır. Zemin katsayısı ormanda 0,55, çalılıkta 0,65, tarımda 0,80, çayırda 0,90'dır. Bunlar literatürden esinlenen başlangıç değerleridir, ölçülmüş değerler değildir. En kısa yol Dijkstra algoritmasıyla bulunur. Süre sınırı verildiğinde aynı arama ulaşılabilir alanı üretir.

Karışık ulaşımda grafın bir katmanı araç, diğeri yaya hareketini gösterir. Araç katmanından yaya katmanına 2 dakikalık park süresiyle tek yönlü geçiş tanımlıdır. Hasar verisi açıldığında yıkık yol kesimleri kapatılır, hasarlı yapı adalarının yanındaki yollar yavaşlatılır.

## 2.3 Arama planlama modülleri

- **Olasılık haritası:** Uluslararası arama-kurtarma olay veritabanının yüzdelik mesafelerine (Koester, 2025) log-normal dağılım uydurulur. Olasılığın %95'i öncelik sıralı sektörlere bölünür.
- **Gözcü yerleşimi:** Görüş alanı hesaplanan aday tepeler arasından, her adımda görülmeyen alanı en çok azaltan tepe seçilir (Nemhauser ve diğerleri, 1978).
- **İniş alanı:** Eğim, açık zemin, asgari boyut ve engellere uzaklık ölçütleri uygulanır.

## 2.4 Suda sürüklenme

Akarsu ağı yükseklik verisinden çıkarılır (Barnes ve diğerleri, 2014). Akış hızı Manning denklemi ve hidrolik geometriyle (Leopold ve Maddock, 1953) tahmin edilir. 2000 parçacıklı Monte Carlo benzetiminde pürüzlülük, kanal genişliği, takılma ve dipte hareket eşiği rastgele seçilerek belirsizlik sonuca taşınır. Denizde yüzey akıntısı ve rüzgâr etkisi toplanır (Allen ve Plourde, 1999; Breivik ve diğerleri, 2011). Takılma olasılıkları ve dip hızı oranı kaba varsayımlardır.

## 2.5 Rota deneyi

OpenStreetMap'te 0,8-6 km uzunluğunda olan ve tamamen bölge içinde kalan toprak yol ve patikalar seçilmiştir. Her güzergahın iki ucu modele verilmiş, yol verisi modelden gizlenmiştir. Ana ölçüt örtüşmedir: rotanın gerçek güzergaha 60 metreden yakın kısmının yüzdesi. Kıyas tabanı iki uç arasındaki düz çizgidir.

Uygun güzergahlar rastgele iki kümeye ayrılmıştır: Antakya'da 158 eğitim ve 158 test, Amanos'ta 119 eğitim ve 120 test. Altı arazi örtüsü katsayısı yalnız eğitim kümesinde ayarlanmıştır. Farklar test kümesinde eşleştirilmiş Wilcoxon işaretli sıralar testi ve %95 bootstrap güven aralığıyla değerlendirilmiştir.

## 2.6 Hız ve sürüklenme sınamaları

Yürüme hızı için OpenStreetMap'e yüklenmiş açık GPS izleri kullanılmış, medyan hızı 0,5-6,5 km/sa dışında kalan izler elenmiştir. Sürüklenme modeli, basında yer alan iki Asi Nehri vakasıyla karşılaştırılmıştır (Söz Gazetesi, 2026; Hatay Ekspres, t.y.). Raporda kişilerin adına yer verilmemiştir.

## 2.7 İş-zaman çizelgesi

Tablo 2, depodaki sürüm geçmişine göre hazırlanmıştır.

**Tablo 2.** Tamamlanan iş paketleri (Aralık 2026)

| İş paketi | Tarih |
|:--------------------------------------------------------|:---------|
| Temel uygulama, veri hazırlama, rota ve arama alanı | 9-10 Aralık |
| Antakya deneyi ve kalibrasyon | 11 Aralık |
| Amanos tekrarı | 12 Aralık |
| Olasılık, gözcü, iniş alanı, çevrimdışı altlık, GPS deneyi | 13 Aralık |
| Araç, su, kıyı ve hasar modülleri, vaka sınaması | 17 Aralık |

# 3. Bulgular

## 3.1 Geliştirilen araç

Araç yerel sunucu ve web arayüzünden oluşur. 95 otomatik testin tamamı geçmiştir. Dört çekirdekli bir sunucuda Antakya grafının kurulması 0,9 saniye, tek kaynaktan bütün bölgenin taranması 0,35 saniye sürmüştür (tek ölçüm). Arayüzden üç örnek Şekil 1-3'te verilmiştir. Şekillerdeki noktalar gösterim amaçlıdır.

![**Şekil 1.** Yaya rotası: arazi modeli (kırmızı) ve klasik Tobler (mavi, kesikli) ile yükseklik profili](gorsel/sekil1-rota.jpg){width=88%}

![**Şekil 2.** Kayıp kişi olasılık haritası ve öncelik sıralı altı arama sektörü](gorsel/sekil2-sektorler.jpg){width=88%}

![**Şekil 3.** Asi Nehri'nde 20 m³/s debi varsayımıyla 3 günlük sürüklenme benzetimi ve öncelikli arama noktaları](gorsel/sekil3-suruklenme.jpg){width=88%}

## 3.2 Rota deneyi

Test kümesi sonuçları Tablo 3'te, karşılaştırmalar Tablo 4'te verilmiştir.

**Tablo 3.** Test kümesinde ortalama örtüşme (%)

| Model | Antakya (n = 158) | Amanos (n = 120) |
|:------------------------------------|--------------:|--------------:|
| Düz çizgi | 65,4 | 61,7 |
| Klasik Tobler (yalnız eğim) | 73,5 | 72,3 |
| Arazi modeli, varsayılan katsayılar | 73,2 | 74,2 |
| Arazi modeli, kalibre katsayılar | 74,1 | 74,1 |

**Tablo 4.** Test kümesinde eşleştirilmiş farklar (yüzde puan)

| Karşılaştırma | Bölge | Fark | %95 güven aralığı | p |
|:------------------------------|:---------|------:|:---------------|--------:|
| Tobler − düz çizgi | Antakya | +8,1 | [+4,6; +12,0] | 0,0002 |
| Tobler − düz çizgi | Amanos | +10,6 | [+6,3; +15,0] | < 0,0001 |
| Kalibre arazi − Tobler | Antakya | +0,6 | [−2,4; +3,7] | 0,93 |
| Kalibre arazi − Tobler | Amanos | +1,8 | [−1,9; +5,6] | 0,44 |
| Varsayılan arazi − Tobler | Antakya | −0,4 | [−3,7; +3,1] | 0,67 |
| Varsayılan arazi − Tobler | Amanos | +1,8 | [−2,6; +6,3] | 0,46 |
| Kalibre − varsayılan arazi | Antakya | +1,0 | [−2,0; +3,9] | 0,65 |
| Kalibre − varsayılan arazi | Amanos | −0,1 | [−2,5; +2,4] | 0,99 |

Kalibrasyondan önce yapılan model karşılaştırmasında örneklemin türü incelenmiştir. Antakya'daki 300 güzergahın 296'sı (%98,7), Amanos'taki 239 güzergahın 234'ü (%97,9) toprak yoldur. Patika veya yaya yolu olarak işaretli güzergah sayısı iki bölgede de dörttür.

## 3.3 GPS hız deneyi

Her iki bölgede de yürüyüş filtresini yalnızca bir iz geçmiştir. Eğitim kümesi boş kaldığından katsayı öğrenilememiştir. Antakya izinde yönlü Tobler, Amanos izinde klasik Tobler daha düşük medyan log hız hatası vermiştir. Bu deneyden modelin hız doğruluğu hakkında sonuç çıkarılamamıştır.

## 3.4 Suda sürüklenme vakaları

İki vakanın sonuçları Tablo 5'te verilmiştir. Vaka 1'de beden, 9 gün sonra 41,9 km uzaktaki nehir ağzında bulunmuştur (debi 104-163 m³/s). Vaka 2'de beden yaklaşık 20 m ileride bulunmuştur. Vaka 2'nin yeri pilot bölgenin dışındadır; benzetim Antakya'daki bir noktada 5 m³/s varsayımıyla yapılmıştır.

**Tablo 5.** Vakalar ve model sonuçları

| Ölçüt | İlk sürüm | Düzeltilmiş sürüm |
|:-----------------------------------------------|-------------:|-------------:|
| Vaka 1: 9. günde denize ulaşan parçacık | %1-4 | %3-12 |
| Vaka 1: 9. günde medyan mesafe | 4,7-6,0 km | 9,3-11,1 km |
| Vaka 2: 1. saatte 100 m içinde kalan parçacık | %1 | %64 |
| Vaka 2: 24. saatte 100 m içinde kalan parçacık | %1 | %44 |

Vaka 1'deki aralıklar 8, 10 ve 12 °C su sıcaklığı varsayımlarına aittir.

# 4. Sonuç ve tartışma

**Birinci soru: eğim.** Eğime dayalı model iki bölgede de düz çizgiden anlamlı olarak iyidir. Tablo 4'teki sekiz karşılaştırma için Bonferroni düzeltmesi yapıldığında da bu iki sonuç anlamlı kalmaktadır. Ancak örneklem neredeyse tamamen toprak yoldan oluşmaktadır ve bu yollar çoğunlukla araç geçişi için açılır. Sonuç, modelin arazideki yolların konumunu kısmen açıkladığını gösterir; yayaların nereden yürüdüğünü doğrudan göstermez. Düz çizgi de zayıf bir kıyas tabanıdır.

**İkinci soru: arazi örtüsü.** Arazi örtüsü ve yön bilgisi anlamlı bir iyileşme sağlamamıştır. Kalibrasyon da durumu değiştirmemiştir. Bu olumsuz bir sonuçtur. Etkinin sıfır olduğu da kanıtlanmış değildir, çünkü güven aralıkları birkaç puanlık kazanç veya kayıpla uyumludur. Olası nedenler, toprak yolların parsel sınırlarına göre çizilmesi, 30 metrelik ızgarada ince sınırların kaybolması ve sınıf etiketinin bitki yoğunluğunu göstermemesidir. Son neden, yoğunluğu en etkili değişken bulan Campbell ve diğerleri (2017) ile uyumludur, fakat bu projede ayrıca sınanmamıştır.

**Üçüncü soru: sürüklenme.** İlk model iki vakada da tutmamıştır. Eklenen iki kural (dipte harekete geçme eşiği ve debiyle azalan takılma) düşük debili vakada uyumu belirgin artırmıştır. Taşkın vakasında ise gerçek konum hâlâ dağılımın ucundadır; model uzak taşınmayı az tahmin etmektedir. Aynı iki vaka düzeltmeyi yönlendirdiği için bağımsız doğrulama sayılamaz. Modül bu haliyle taşkında arama alanını sınırlamak için kullanılmamalıdır.

**Gerçekleşmeyen hedefler ve sınırlılıklar**

- Yürüme hızı doğrulanamamıştır; bu nedenle süre tahminlerinin sahadaki hatası bilinmemektedir.
- Hasar verisi yalnız Antakya merkezini kapsar ve Şubat 2023 durumunu gösterir (394 yapı adası, 73 yol kesimi). Rotalara etkisi gerçek saha kayıtlarıyla sınanmamıştır.
- Eğitim ve test güzergahları aynı bölgeden rastgele ayrılmıştır. Yakın güzergahlar benzer olabileceğinden güven aralıkları olduğundan dar çıkmış olabilir.
- Yükseklik verisi bina ve ağaç tepelerini içerir; 30 metrelik ızgara duvar ve dar geçitleri göstermez.
- Araç hızları, zemin katsayıları ve arazi farkında olasılık haritası kalibre edilmemiştir.
- Kıyı modülü yalnız Samandağ için hazırdır ve gerçek vakayla sınanmamıştır. Docker kurulumu denenmemiştir.
- Araç, arama-kurtarma ekipleriyle sahada denenmemiştir.

Sonuç olarak proje çalışan, açık kaynaklı ve yeniden üretilebilir bir ön üründür. Eğim bileşeni için sınırlı ama tutarlı bir kanıt vardır. Diğer bileşenler operasyonel karar için yeterince doğrulanmamıştır ve çıktılar uzman yargısını desteklemek dışında kullanılmamalıdır.

# 5. Öneriler

1. Gönüllü yürüyüşçülerden rıza alınarak eğim ve bitki örtüsü bakımından farklı güzergahlarda GPS izi toplanmalı, hız modeli kişi bazında ayrılmış test kümesiyle sınanmalıdır.
2. AFAD ve jandarmadan kişisel bilgilerden arındırılmış olay kayıtları istenmeli, sürüklenme ve olasılık modelleri daha önce kullanılmamış vakalarla değerlendirilmelidir.
3. Arazi örtüsü sınıfı yerine bitki yoğunluğu ve 10 metre veya daha ince çözünürlük denenmelidir.
4. Eğitim ve test kümeleri mekânsal bloklarla ayrılmalıdır.
5. Araç, bir arama-kurtarma ekibiyle masa başı tatbikatında mevcut planlama yöntemiyle karşılaştırılmalıdır.

# Yapay zekâ kullanım beyanı

Problem tanımı, pilot bölge seçimi ve kapsam kararları başvuru sahibine aittir. Kodun yazımında, deney betiklerinde, belgelerin hazırlanmasında, sonuçların ilk yorumunda ve bu raporun ilk taslağında Anthropic Claude kullanılmıştır (rapor taslağı: Claude Opus 5.6; kod aşamasındaki sürüm: [doldurulacak]). Raporun içeriğinden başvuru sahibi sorumludur. [Teslimden önce kendi kontrol ve katkılarınızı burada doğru biçimde anlatın.]

# 6. Kaynaklar

Allen, A. A. ve Plourde, J. V. (1999). *Review of leeway: Field experiments and implementation* (CG-D-08-99). U.S. Coast Guard Research and Development Center.

Barnes, R., Lehman, C. ve Mulla, D. (2014). Priority-flood: An optimal depression-filling and watershed-labeling algorithm for digital elevation models. *Computers & Geosciences, 62*, 117-127.

Breivik, Ø., Allen, A. A., Maisondieu, C. ve Roth, J. C. (2011). Wind-induced drift of objects at sea: The leeway field method. *Applied Ocean Research, 33*(2), 100-109.

Campbell, M. J., Cutler, S. L. ve Dennison, P. E. (2024). A singular, broadly-applicable model for estimating on- and off-path walking travel rates using airborne lidar data. *Scientific Reports, 14*. https://doi.org/10.1038/s41598-024-71359-6

Campbell, M. J., Dennison, P. E. ve Butler, B. W. (2017). A LiDAR-based analysis of the effects of slope, vegetation density, and ground surface roughness on travel rates for wildland firefighter escape route mapping. *International Journal of Wildland Fire*. https://doi.org/10.1071/WF17031

Copernicus Emergency Management Service. (2023). *EMSR648: Türkiye depremi, AOI11 Antakya*. https://rapidmapping.emergency.copernicus.eu/EMSR648/

Danser, R. A. (2018). *Applying least cost path analysis to search and rescue data: A case study in Yosemite National Park* (Yüksek lisans tezi). University of Southern California.

Doherty, P. J., Guo, Q., Doke, J. ve Ferguson, D. (2014). An analysis of probability of area techniques for missing persons in Yosemite National Park. *Applied Geography, 47*, 99-110. https://doi.org/10.1016/j.apgeog.2013.11.001

Drexel, S., Zimmermann-Janschitz, S. ve Koester, R. J. (2018). Network analysis for search areas in WiSAR operations. *International Journal of Emergency Services, 7*(3), 192-202. https://doi.org/10.1108/IJES-02-2017-0005

ESA. (t.y.). *Copernicus DEM GLO-30*. https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model

Harrigan, S. ve diğerleri. (2020). GloFAS-ERA5 operational global river discharge reanalysis 1979-present. *Earth System Science Data, 12*, 2043-2060.

Hatay Ekspres. (t.y.). *Asi Nehri'nde akıntıya kapılan vatandaşın cansız bedenine ulaşıldı*. https://www.hatayekspres.com/asi-nehrinde-akintiya-kapilan-vatandasin-cansiz-bedenine-ulasildi/171037

HeiGIT. (2023, 13 Şubat). *Disaster openrouteservice to support the current response efforts to the Türkiye/Syria earthquake*. https://heigit.org/disaster-openrouteservice-to-support-the-current-response-efforts-to-the-turkiye-syria-earthquake/

Koester, R. J. (2025). *Lost Person Behavior update* [Sunum]. ICAR 2025.

Leopold, L. B. ve Maddock, T. (1953). *The hydraulic geometry of stream channels and some physiographic implications* (Professional Paper 252). U.S. Geological Survey.

Nemhauser, G. L., Wolsey, L. A. ve Fisher, M. L. (1978). An analysis of approximations for maximizing submodular set functions. *Mathematical Programming, 14*, 265-294.

Open-Meteo. (t.y.). *Flood API*. https://open-meteo.com/en/docs/flood-api

OpenStreetMap katkıcıları. (2026). *OpenStreetMap* [Veri seti]. https://www.openstreetmap.org

Söz Gazetesi. (2026, 11 Şubat). [Asi Nehri vakası haberi]. https://sozgazetesi.com.tr/2026/02/11/asi-nehrinde-kaybolan-berkandan-aci-haber/

Tobler, W. (1993). *Three presentations on geographical analysis and modeling* (Technical Report 93-1). National Center for Geographic Information and Analysis.

Yıldırım, S. ve Turan, A. (2026). 6 Şubat Kahramanmaraş merkezli depremlerde yapılan müdahale çalışmalarının yönetişim perspektifinden değerlendirilmesi. *Fırat Üniversitesi Sosyal Bilimler Dergisi, 36*(1), 243-256. https://doi.org/10.18069/firatsbed.1647938

Zanaga, D. ve diğerleri. (2022). *ESA WorldCover 10 m 2021 v200*. https://doi.org/10.5281/zenodo.7254221

# 7. Ekler (sisteme ayrıca yüklenecek)

Kaynak kod, ayrıntılı yöntem belgesi (`docs/yontem.md`), deney çıktıları (`results/`) ve en fazla 3 dakikalık proje videosu (isteğe bağlı, henüz hazırlanmamıştır).
