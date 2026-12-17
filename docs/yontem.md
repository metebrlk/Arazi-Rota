# Yöntem

Bu belge rota ve analiz hesaplarının nasıl yapıldığını ve bilinen sınırlamaları anlatır.
TÜBİTAK 2242 raporunun "Yöntem" bölümüne temel olacak şekilde yazılmıştır.

## 1. Veri hazırlama

| Katman | Kaynak | Özgün çözünürlük | İşlem |
|---|---|---|---|
| Yükseklik | Copernicus DEM GLO-30 | ~30 m (1 yay saniyesi) | UTM 37N'ye çift doğrusal yeniden örnekleme |
| Arazi örtüsü | ESA WorldCover 2021 v200 | 10 m | 30 m ızgaraya en sık sınıf (mode) ile |
| Yol / patika | OpenStreetMap (Overpass) | vektör | 3 sınıfa ayrılıp `all_touched` ile rasterleştirme |

Üç katman aynı ızgaraya hizalanır (Antakya: 927 x 915 piksel, ~834 km²).

## 2. Yürüme süresi modeli

Her piksel bir düğüm, her düğüm 16 komşusuna (8 komşu + 8 "at hamlesi") yönlü kenarla bağlıdır.
At hamleleri, 8 yönlü ızgaralardaki merdiven etkisini azaltır ve rotayı 26.6° / 63.4° doğrultularında da
düz gidebilir hale getirir. At hamlesinin arada kestiği iki piksel de geçilebilir olmalıdır
(ince bir dereyi atlamasın diye) ve zemin katsayısına dahil edilir.

Kenar süresi:

```
t = d / (v_tobler(g) · k_zemin · k_ekip)
```

- `d`: iki piksel merkezi arasındaki yatay mesafe (30, 42.4 veya 67.1 m)
- `g = Δz / d`: hareket yönündeki eğim (iniş negatif)
- `v_tobler`: Tobler (1993) yürüyüş fonksiyonu, km/s

| Model | Hız fonksiyonu | Zemin |
|---|---|---|
| Klasik Tobler (yönsüz) | `6 · exp(-3.5 · (|g| + 0.05))` | Sadece su geçilemez |
| Arazi modeli (yönlü) | `6 · exp(-3.5 · |g + 0.05|)` | Arazi örtüsü + yol + enkaz |

Yönlü modelde en yüksek hız ~%5 inişte (6 km/s), düzde ~5 km/s'dir. Yani A'dan B'ye süre,
B'den A'ya süreden farklıdır.

**Zemin katsayısı** (`k_zemin`), iki uç pikselin ortalaması:

| WorldCover sınıfı | Katsayı | Not |
|---|---|---|
| Orman (10) | 0.55 | |
| Çalılık (20) | 0.65 | Hatay'da yoğun maki |
| Çayır (30) | 0.90 | |
| Tarım (40) | 0.80 | |
| Yapılaşmış (50) | *enkaz katsayısı* (varsayılan 0.50) | Deprem sonrası enkaz, ayarlanabilir |
| Çıplak (60) | 0.85 | |
| Su (80) | 0 | Geçilemez, köprü (yol) varsa geçilir |
| Sulak alan (90) | 0.30 | |

Yol sınıfları arazi örtüsünün yerine geçer: araç yolu 1.00, toprak yol 0.95, patika 0.90.
Yapılaşmış alandaki yollar enkazdan etkilenir: `min(yol katsayısı, 1.4 · enkaz katsayısı)`.

Katsayılar literatürdeki arazi yürüyüşü çalışmalarından esinlenen **başlangıç değerleridir**,
bu bölge için kalibre edilmemiştir. Araştırma deneyinin amacı da tam olarak bunları sınamaktır.

**Geçilemezlik:** Hareket yönündeki eğim azami eğimi (varsayılan 40°) aşan kenarlar ve su pikselleri.

## 3. En kısa yol

Graf scipy'nin `csgraph.dijkstra` fonksiyonuyla çözülür (C uygulaması). Antakya'da ~850 bin düğüm ve
~13.5 milyon kenar var. Graf kurulumu ~0.6 s, tek kaynaklı tam arama ~0.3 s sürer. Aynı parametrelerle
yapılan istekler için graf bellekte tutulur (son 3 parametre seti).

Ara noktalı rotada her bacak ayrı hesaplanıp birleştirilir.

## 4. Ulaşılabilirlik (arama alanı)

Dijkstra, süre sınırıyla (`limit`) tek kaynaktan çalıştırılır. "Bu noktaya" seçeneğinde grafın
transpozu kullanılır, böylece süre "oradan buraya" yönünde ölçülür. Eş-süre çizgileri
`skimage.measure.find_contours` ile çıkarılır.

Kullanım senaryosu: kayıp kişinin son görüldüğü noktadan geçen süreye göre olası arama alanı.
Not: Bu, kişinin *en hızlı* yürüyüşle ulaşabileceği üst sınırdır. Gerçek kayıp kişi davranışı
(ör. Koester'in Lost Person Behavior istatistikleri) bu sürümde modellenmemiştir.

## 5. Görüş alanı

Gözlemciden, yarıçap karesinin kenarındaki her piksele bir ışın çizilir (R2 yaklaşımı). Işın boyunca
şimdiye kadarki en büyük dikey açı tutulur. Bir pikselin `zemin + hedef yüksekliği` açısı bu değere
eşit ya da büyükse piksel görünür. Dünya eğriliği ve kırılma: `düşüş = d² / (2R) · (1 - 0.13)`.

## 6. Araştırma deneyi

**Soru:** Arazi örtüsü ve yön bilgisi eklenmiş model, insanların gerçekte kullandığı patikaları
klasik Tobler modelinden daha iyi tahmin ediyor mu?

**Yöntem:** OSM'deki 0.8-6 km uzunluğundaki patika ve toprak yollardan rastgele örnek alınır.
Her patikanın iki ucu arasında, modellere OSM yollarını **göstermeden** (`use_paths=False`) rota
hesaplanır. Rotanın patikaya 60 m'den yakın kısmının yüzdesi (örtüşme), ortalama sapma ve uzunluk
oranı ölçülür. Modeller aynı patikalar üzerinde eşleştirilmiş Wilcoxon işaretli sıralar testiyle
karşılaştırılır.

Kıyas tabanı olarak iki uç arasındaki düz çizgi de aynı ölçütlerle değerlendirilir. Patikalar ortalama
eğimlerine göre üç banda ayrılır. Sadece tamamen bölge içinde kalan patikalar kullanılır.

**İlk sonuç (Antakya, 300 patika, seed 42):** Ayrıntı `results/antakya/summary.md`.

- İki model de düz çizgiden açıkça iyi: medyan örtüşme %80-81, düz çizgide %67. Fark dik arazide
  en büyük (%84-85 ve %67). Yani eğim bilgisi gerçek güzergahları açıklıyor.
- Arazi modeli klasik Tobler'den **anlamlı olarak iyi değil** (Wilcoxon p = 0.52). Sadece düz
  arazide (<5°, n = 40) biraz önde (%78 ve %73).
- %30 eğim sınırı sonucu değiştirmedi. Tobler fonksiyonu 30° üstü yamaçları zaten çok yavaş
  saydığından en iyi rotalar oralardan geçmiyor.
- Örneklemin %90'ı toprak yol (`track`). Bunlar çoğunlukla tarla ve orman yolu olduğu için
  arazi örtüsü katsayılarını sınamak açısından zayıf bir örneklem. Bölgede yaya patikası (`path`,
  `footway`) sayısı az (~160).

### 6.1 Kalibrasyon (eğitim/test)

Varsayılan katsayıların tahmine dayalı olması nedeniyle, katsayılar veriden öğrenildiğinde arazi
örtüsünün işe yarayıp yaramadığı sınandı (`scripts/calibrate.py`, ayrıntı `results/antakya/calibration.md`).

- Uygun 316 patika rastgele ikiye bölündü: 158 eğitim, 158 test. Test kümesi kalibrasyonda kullanılmadı.
- Altı sınıfın (orman, çalılık, çayır, tarım, yapılaşmış, çıplak) katsayısı 0.10-1.00 aralığında
  koordinat inişle, eğitim kümesindeki ortalama örtüşmeyi en yükseğe çıkaracak şekilde seçildi.
- Kalibre katsayılar: orman 0.80, çalılık 0.55, çayır 0.95, tarım 1.00, yapılaşmış 0.95, çıplak 0.30.
  Çoğu 1'e yaklaştı, yani veri arazi örtüsü cezasını büyük ölçüde geri çekti.

**Test kümesi sonucu** (ortalama örtüşme farkı, yüzde puan, %95 bootstrap güven aralığı):

| Karşılaştırma | Fark | %95 GA | Wilcoxon p |
|---|---|---|---|
| Kalibre arazi − Tobler | +0.6 | [−2.4, +3.7] | 0.93 |
| Kalibre arazi − varsayılan arazi | +1.0 | [−2.0, +3.9] | 0.65 |
| Tobler − düz çizgi | **+8.1** | **[+4.6, +12.0]** | **0.0002** |

### 6.2 Yorum

1. **Eğim modeli gerçek güzergahları anlamlı olarak açıklıyor.** Tobler, düz çizgiye göre
   örtüşmeyi ~8 puan artırıyor ve fark istatistiksel olarak anlamlı.
2. **Arazi örtüsü, 30 m çözünürlükte ek açıklama gücü sağlamıyor.** Veriden öğrenilen katsayılar
   bile test kümesinde Tobler'i anlamlı olarak geçemedi. Bu negatif bir sonuçtur ve raporda
   olduğu gibi verilmelidir.
3. Olası nedenler: (a) Örneklemin büyük çoğunluğu tarla ve orman yolu. Bunlar arazi örtüsüne göre
   değil, parsel sınırlarına ve mülkiyete göre çizilir. (b) WorldCover 10 m'den 30 m'ye indirgenince
   ince orman/tarla sınırları kayboluyor. (c) Bölgedeki yaya patikası sayısı (~160) ayrı bir analiz
   için yetersiz.
4. Uygulamada varsayılan katsayılar değiştirilmedi, çünkü veri yeni bir değeri desteklemiyor.
   Enkaz katsayısı deprem senaryosu için tutuldu, ama bu katsayı da bu deneyle doğrulanamaz
   (OSM patikaları depremden önceki duruma göre çizilmiş).

### 6.3 İkinci bölge: Amanos Dağları (Belen-Güzelyayla)

Aynı deney daha dağlık ve yaya patikası olması beklenen bir bölgede tekrarlandı
(`regions/amanos.json`, ayrıntı `results/amanos/`). 239 uygun patika, 119 eğitim / 120 test.

| Karşılaştırma (test kümesi) | Fark | %95 GA | Wilcoxon p |
|---|---|---|---|
| Varsayılan arazi − Tobler | +1.8 | [−2.6, +6.3] | 0.46 |
| Kalibre arazi − Tobler | +1.8 | [−1.9, +5.6] | 0.44 |
| Tobler − düz çizgi | **+10.6** | **[+6.3, +15.0]** | **<0.0001** |

- Beklenenin aksine bölgede de yaya patikası az: OSM'de 0.5 km'den uzun, bölge içinde kalan sadece
  7 yaya patikası var. Bu yüzden "sadece yaya patikaları" kalibrasyonu yapılamadı (en az 40 gerekli).
  Örneklem yine büyük ölçüde toprak yollardan oluşuyor.
- Arazi modeli burada Tobler'den hafifçe önde (medyan örtüşme %87.5 ve %83.3) ama fark anlamlı değil.
- Kalibrasyon test kümesinde kazanç sağlamadı (−0.05 puan).

### 6.4 İki bölgenin birlikte yorumu

- **Tutarlı ve anlamlı bulgu:** Eğim tabanlı yürüme modeli, gerçek güzergahları düz çizgiden iki
  bağımsız bölgede de anlamlı olarak daha iyi açıklıyor (+8.1 ve +10.6 puan).
- **Tutarlı negatif bulgu:** 30 m çözünürlükte WorldCover arazi örtüsü, OSM yollarıyla ölçüldüğünde
  Tobler'e anlamlı katkı sağlamıyor. Veriden kalibre edilen katsayılar da bunu değiştirmiyor.
- **Ölçüm sınırı:** Türkiye'de OSM'deki yaya patikası kapsamı, yaya hareketini doğrudan sınamak için
  yetersiz. Arazi örtüsünün yaya hızına etkisini ölçmek için GPS izi verisi gerekiyor.

### 6.5 Hız doğrulaması (GPS izleri): yetersiz veri

`scripts/evaluate_speed.py` OSM'ye yüklenmiş herkese açık GPS izlerinden yürüme hızını ölçer
(Antakya 19.503, Amanos 17.170 nokta). Ancak yürüyüş filtresini (medyan hız 0.5-6.5 km/s) her
bölgede **sadece bir iz** geçti; eğitim kümesi boş kaldı. Tek izde yönlü Tobler Antakya'da, klasik
Tobler Amanos'ta daha iyi çıktı. Amanos izi dik yokuşta da ~4 km/s'de kaldığı için yürüyüş değil,
araç/bisiklet izi olması muhtemel. **Bu deneyden sonuç çıkarılmamalıdır.** Altyapı hazırdır; ekip
tarafından kaydedilen GPX izleriyle (arayüzdeki GPX yükleme de aynı ölçümü yapar) tekrarlanabilir.

**Sonraki adım için öneriler:** GPS izleri (ör. OSM GPS izleri, Wikiloc) ile yaya hareketini
doğrudan ölçmek, daha fazla yaya patikası olan dağlık bir bölgede (ör. Amanos yüksek kesimleri)
deneyi tekrarlamak, 10 m çözünürlükte çalışmak.

## 7. Saha planlama özellikleri

### 7.1 Kayıp kişi olasılık haritası

ISRID (International Search & Rescue Incident Database) kişi türüne göre son görülme noktasına (IPP)
uzaklık yüzdeliklerini verir. Kullanılan değerler (km, %25 / %50 / %75 / %95):

| Profil | Değerler | Kaynak |
|---|---|---|
| Yürüyüşçü, ılıman, dağlık | 1.0 / 2.9 / 5.1 / 12.0 | Koester, ICAR 2025, ISRID 2.0 |
| Demans, ılıman, dağlık | 0.16 / 0.97 / 2.57 / 11.27 | Koester, ICAR 2025, ISRID 2.0 (milden çevrildi) |

Dört yüzdeliğe en küçük kareler ile log-normal dağılım uydurulur (`ln q = μ + σ·z`). Piksel olasılığı,
mesafe yoğunluğunun halka çevresine bölünmesiyle bulunur: `p(d) ∝ f(d) / (2πd)`.

*Arazi modu* bu projenin önerisidir: `d` olarak kuş uçuşu mesafe yerine `yürüme süresi × 5.04 km/s`
kullanılır. Böylece aynı mesafedeki dik yamaç, düz vadiden daha düşük olasılık alır. Bu yaklaşım
ISRID verisiyle **doğrulanmamıştır**, çünkü Türkiye için olay veritabanı yoktur.

Sektörler: olasılık kütlesinin %95'ini içeren pikseller, olasılığa göre örneklenip k-ortalamalar ile
bölünür. Sektörler birim alan olasılığına göre önceliklendirilir (aynı arama eforuyla en çok olasılık).

### 7.2 Çoklu gözcü yerleşimi

Hedef alanı en iyi gören k noktanın seçimi maksimum kapsama problemidir (NP-zor). Adaylar,
~300 m pencerede yerel yükseklik maksimumu olan tepelerdir (en fazla 60). Her aday için görüş alanı
hesaplanır, ardından her adımda görülmeyen alanı en çok artıran aday seçilir. Açgözlü algoritma
optimumun en az `1 − 1/e ≈ %63`'ünü garanti eder (Nemhauser, Wolsey ve Fisher, 1978).

### 7.3 Helikopter iniş alanı

Ölçütler: eğim ≤ 7° (ayarlanabilir), açık zemin (çayır, tarım, çıplak), `boyut × boyut` piksellik kare
sığmalı (morfolojik aşındırma), orman/yapı/su çevresinde engel payı (genişletme). Bağlı bileşenler
alan ve ortalama eğime göre, yürüme noktası verilirse yürüme süresine göre sıralanır.

### 7.4 GPS izi karşılaştırması

Yüklenen iz, grafın kenar ağırlıklarıyla **izin kendi güzergahı boyunca** yürütülür (en kısa yol
değil). Böylece "model bu izi ne kadar sürede yürüneceğini tahmin ediyor" sorusu cevaplanır ve
zaman damgalı izlerde `gerçek süre / model süresi` oranı çıkar. Bu, modelin doğrudan hız
doğrulamasına temel oluşturur.

### 7.5 Araçla ve karışık ulaşım

Kayıp kişi araçla gelmiş olabilir; ekip de araçla gidip yürüyebilir. OSM `highway` etiketleri yedi
yol türüne ayrılıp aynı 30 m ızgaraya yazılır (ana yol küçük yolun üstüne). Her araç tipinin
(binek, 4x4, motosiklet) her yol türünde sabit bir hızı ve toprak yol / patika için en dik eğim sınırı
vardır (binek toprak yolda %15, 4x4 %35, motosiklet %30). Asfalt yolda eğim sınırı uygulanmaz:
yol araç için yapılmıştır ve 30 m DSM yol eğimini olduğundan dik gösterebilir. Eğim, DEM hafifçe
yumuşatılarak hesaplanır. 4x4 ve motosiklet isteğe bağlı yol dışına çıkabilir (çayır, tarla, çıplak
zemin; orman, yapılaşmış alan ve su hariç; eğim sınırı %20 / %15).

Karışık mod iki katmanlı tek bir grafla çözülür: düğüm *i* "araçtayım", düğüm *N+i* "yayayım".
Araç katmanından yaya katmanına her sürülebilir hücrede park süresi (2 dk) maliyetli tek yönlü bir
geçiş vardır. Tek bir Dijkstra, aracın en iyi bırakılacağı yeri kendisi bulur. Aracın bırakıldığı
yer biliniyorsa rota iki bacağa bölünür.

Sınırlar: hızlar kalibre edilmemiştir; trafik, yol kapanması, köprü yıkımı bilinmez; enkaz katsayısı
yapılaşmış alandaki yollara toptan uygulanır; OSM'de `tracktype` (toprak yol kalitesi) çoğu yolda yoktur.

### 7.6 Suda sürüklenme

**Akış ağı.** WorldCover su hücreleri DEM'de 10 m alçaltılır ("yakma"), sonra priority-flood
(Barnes vd. 2014) ile her hücrenin suyunu verdiği komşu bulunur; çukur ve düzlükler kendiliğinden
çözülür. Havza alanı 1 km²'yi geçen hücreler akarsu sayılır. Düşme noktası en yakın akarsuya
taşınır ve bölge sınırına kadar akış ekseni çıkarılır (1 boyutlu model).

**Hız.** Manning denklemi ve genişlik için hidrolik geometri (W = a·Q^0.5, Leopold ve Maddock 1953)
birleştirilince geniş kanalda kapalı form çıkar:

    v = a^-0.4 · Q^0.2 · S^0.3 · n^-0.6

S, akış ekseni boyunca ±500 m penceredeki yerel eğimdir. Pürüzlülük n (0.03-0.07) ve genişlik
katsayısı a (2.5-6) bilinmediği için her parçacıkta rastgele seçilir; böylece belirsizlik sonuca taşınır.

**Parçacıklar.** 2000 parçacık 60 sn adımlarla ilerler. Yüzeyde akıntının %80-105'i, dipte %5-30'u
hızla gider. Takılma, akış ekseni boyunca birikimli bir tehlike fonksiyonuyla modellenir: yatak
boyunca sürekli küçük bir tehlike (yavaş kesimlerde 3 katı) ve köprü (akışa dik iki yanında yol olan
hücre) ile keskin kıvrımlarda (~500 m'de >75° dönüş) nokta tehlikesi. Debi arttıkça takılma azalır
(kaba kural). Kişi yüzmüyorsa ceset ilk ~10 dakikada batar; yüzeye çıkış süresi birikmiş derece-gün
kuralıyla (60-150 °C·gün / su sıcaklığı) kabaca tahmin edilir, 4 °C altında 3 gün içinde çıkmaz kabul edilir.

**Debi ve yağış.** İnternet varsa GloFAS v4 günlük debi serisi (Open-Meteo Flood API) kullanılır.
GloFAS yağışı zaten içerir (yağış → yüzey akışı → debi), bu yüzden yağış ikinci kez eklenmez; günlük
seri sayesinde 3 gün içindeki debi artışı hıza yansır. GloFAS ~5 km çözünürlüktedir ve küçük dereleri
çözemez: bölge içi havzası 100 km²'den küçük derelerde debi, son 24 saatin en yoğun 6 saatlik
yağışından rasyonel yöntemle (Q = 0.278·C·i·A, C = 0.3) kabaca tahmin edilir. Su sıcaklığı, son 7 günün
hava sıcaklığından kaba bir kuralla önerilir. Her değer elle değiştirilebilir.

**Dipte harekete geçme eşiği.** Batmış ceset, akıntı hızı parçacığa özgü bir eşiği (0.4-0.9 m/s)
aşmadıkça yerinden oynamaz; aşınca aşan kısmın %5-30'u hızla ilerler. Takılma tehlikesi debiyle
(10/Q)^0.5 oranında azalır (0.15-1.3 arası). Bu iki kural ilk sürümde yoktu; kamuya açık iki vakada
model gerçekle çeliştiği için eklendi (bkz. 7.9).

**OSM su yapıları.** `scripts/fetch_water_features.py` ile indirilen OSM akarsu eksenleri, akış yönünde
hiç yükselmeyecek şekilde DEM'e oyulur (akarsu 15 m, dere 5 m); böylece kentteki köprü ve bina
gürültüsü akışı saptıramaz. Akarsunun bölgeye girdiği kenar hücreleri çıkış sayılmaz. OSM köprü
çizgileri, yol rasterinden yapılan köprü sezgisinin yerine geçer. Baraj (takılma olasılığı %90-95),
savak/regülatör (%40-60) ve çağlayanlar takılma noktası olarak eklenir. Akış yolu denize ulaşınca biter.

**Sınırlar.** Derinlik (batimetri), dip malzemesi ve gerçek kesit yoktur; baraj, regülatör ve savaklar
bilinmez; kollardan gelen ek debi ihmal edilir; takılma olasılıkları, dip hızı oranı ve derece-gün
aralığı literatürden esinlenen kaba değerlerdir ve kalibre edilmemiştir. Bölgede deniz kıyısı yoktur,
kıyı akıntısı (Copernicus Marine) ve rüzgâr sürüklenmesi (leeway) bu yüzden uygulanmadı. Çıktı bir
"öncelikli arama koridoru"dur; sahada uzman (AFAD, DSİ, dalgıç ekipler) yargısının yerini tutmaz.

### 7.7 Denizde sürüklenme (kıyı modülü)

Samandağ bölgesi (`regions/samandag.json`) Asi ağzını ve açığındaki denizi kapsar. Deniz, yüksekliği
~0 olan ve bölge kenarına bağlı büyük su kütlesidir. Nesnenin hızı iki bileşenin toplamıdır:
yüzey akıntısı ve leeway (rüzgârın suyun üstünde kalan kısma etkisi). Suda kişi için leeway rüzgâr
yönünde rüzgâr hızının %0.5-1.5'i, rüzgâra dik ±%0-0.5'idir (Allen ve Plourde 1999; Breivik vd. 2011
tablolarındaki kişi sınıfına yakın kaba aralık). Akıntı (Meteo-France SMOC) ve 10 m rüzgâr Open-Meteo'dan
saatlik seri olarak alınır, bölge içinde sabit kabul edilir. 1000 parçacık 10 dakikalık adımlarla
ilerler; her parçacığın akıntı hız (±%30) ve yön (±20°) hatası ve yatay difüzyonu (K = 10 m²/s) vardır.
Karaya değen parçacık kıyıya vurmuş sayılır. Batmış ceset yüzeye çıkana kadar yerinde kabul edilir.

Sınırlar: tek nokta verisi; kıyıya yakın akıntı, dalga, gelgit ve dip akıntısı yok; İskenderun körfezi
için ayrı bölge hazırlanmadı.

### 7.8 Deprem hasar verisi (Copernicus EMS EMSR648)

Antakya için Copernicus EMS'in 6 Şubat 2023 depremi aktivasyonundaki AOI11 Antakya hasar
derecelendirme ürünü (Monit01 r1 v2) kullanılır: 394 yapı adası (68 yıkık, 212 hasarlı, 114 olası
hasarlı) ve 73 yol kesimi (39 yıkık, 31 hasarlı, 3 olası hasarlı). Yıkık yol kesimi kapalı sayılır.
Yapı adası hasarı 30 m çevreye yayılır ve yanındaki yolun hızı düşer (yıkık 0.2, hasarlı 0.5,
olası 0.8). Yürüyüşte, verinin kapsadığı yapılaşmış alanda genel enkaz katsayısı yerine hasar
derecesinden gelen katsayı kullanılır (hasarsız 0.8 … yıkık 0.3). Verinin kapsamadığı yerde
(herhangi bir kayda 300 m'den uzak) genel enkaz katsayısı geçerlidir.

Sınırlar: veri Şubat 2023 durumudur, bugünkü yol durumunu göstermez; AOI11 yalnız Antakya merkezini
kapsar; "bina" kaydı tek bina değil yapı adasıdır.

### 7.9 Gerçek vakalarla sınama

Haberlerde yer alan iki Asi vakası kullanıldı (`scripts/validate_water_cases.py`,
`results/validation/water_cases.md`). Vaka 1: 2 Şubat 2026'da Defne Turunçlu'da suya düşen kişinin
bedeni 9 gün sonra Asi ağzında bulundu (yaklaşık 42 km, GloFAS debisi 104-163 m³/s). Vaka 2:
Aralık 2026'da Demirköprü'de suya düşen kişinin bedeni yaklaşık 20 m ileride bulundu (düşük debi).

İlk sürüm iki vakada da tutmadı: Vaka 1'de parçacıkların yalnız %1-4'ü 9 günde denize ulaştı
(model taşkında cesedi fazla tutuyordu), Vaka 2'de ise parçacıkların %1'i 100 m içinde kaldı (model
düşük debide cesedi fazla taşıyordu). İki fiziksel düzeltmeden (dipte harekete geçme eşiği, debiyle
güçlü azalan takılma) sonra Vaka 2'de parçacıkların %64'ü ilk saatte 100 m içinde kalıyor; Vaka 1'de
denize ulaşan oran %3-12'ye çıktı ama hâlâ düşük. Yani model taşkında uzak taşınmayı hâlâ az tahmin
ediyor. İki vaka düzeltmeyi yönlendirdiği için bağımsız doğrulama değildir; AFAD/jandarma kayıtlarından
daha çok vaka gerekir.

## 8. Bilinen sınırlamalar

1. **GLO-30 bir yüzey modelidir (DSM).** Bina ve ağaç tepelerini içerir. Kentte binalar "tepe",
   ormanda ağaçlar yükseklik farkı olarak görünür, bu da eğimi şişirebilir.
2. **WorldCover 2021, depremden öncesidir.** Yıkılan binalar, açılan çadır kentler ve yeni yollar
   yansımaz. Enkaz katsayısı tüm yapılaşmış alana eşit uygulanır, hasar haritası kullanılmaz.
3. **30 m çözünürlük** dar patikaları, istinat duvarlarını ve küçük dereleri kaçırabilir.
4. **Tobler fonksiyonu** patikada yürüyen sağlıklı yetişkinler için türetilmiştir. Yük, gece ve
   yorgunluk tek bir hız katsayısıyla temsil edilir.
5. **Zemin katsayıları kalibre edilmemiştir** (bkz. bölüm 2).
6. Nehir derinliği ve kesiti bilinmez; sürüklenme modeli mertebe düzeyindedir (bkz. 7.6).

## Kaynaklar

- Tobler, W. (1993). *Three presentations on geographical analysis and modeling.* NCGIA Technical Report 93-1.
- Copernicus DEM, ESA. https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model
- Zanaga, D. ve diğ. (2022). *ESA WorldCover 10 m 2021 v200.* https://doi.org/10.5281/zenodo.7254221
- Koester, R. J. (2008). *Lost Person Behavior.* dbS Productions.
- Koester, R. J. (2025). *Lost Person Behavior update* (ICAR 2025 sunumu).
  https://www.alpine-rescue.org/system/production/article/documents/file/005/312/a4507c99bbf7f6ade0b44cd1068b2354b42ae1dd3748ad1612445944f372f92c/20251009-1130-ICAR_2025_LPB_Koester.pdf
- Nemhauser, G. L., Wolsey, L. A., Fisher, M. L. (1978). An analysis of approximations for maximizing
  submodular set functions. *Mathematical Programming*, 14, 265-294.
- Barnes, R., Lehman, C., Mulla, D. (2014). Priority-flood: An optimal depression-filling and
  watershed-labeling algorithm for digital elevation models. *Computers & Geosciences*, 62, 117-127.
- Leopold, L. B., Maddock, T. (1953). *The hydraulic geometry of stream channels and some physiographic
  implications.* USGS Professional Paper 252.
- Harrigan, S. ve diğ. (2020). GloFAS-ERA5 operational global river discharge reanalysis 1979-present.
  *Earth System Science Data*, 12, 2043-2060.
- Open-Meteo Flood API, Weather API ve Marine API. https://open-meteo.com/en/docs/flood-api
- Allen, A. A., Plourde, J. V. (1999). *Review of leeway: field experiments and implementation.*
  U.S. Coast Guard Research and Development Center, Report CG-D-08-99.
- Breivik, Ø., Allen, A. A., Maisondieu, C., Roth, J. C. (2011). Wind-induced drift of objects at sea:
  the leeway field method. *Applied Ocean Research*, 33(2), 100-109.
- Copernicus Emergency Management Service, EMSR648 (Türkiye depremi, 2023), AOI11 Antakya Grading.
  https://rapidmapping.emergency.copernicus.eu/EMSR648/
