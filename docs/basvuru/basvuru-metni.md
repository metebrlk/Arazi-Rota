# TÜBİTAK 2242 başvuru metni

Başvuru formundaki alanlara kopyalanmak üzere hazırlanmıştır. Alan adları 2027 formunda farklı olabilir.

**Proje adı:** Afet Sonrası Arama-Kurtarma İçin Arazi Farkında Rota ve Arama Alanı Planlayıcı (Arazi Rota)

**Kategori:** Akıllı Şehirler ve Ulaşım

**Anahtar kelimeler:** arama-kurtarma, afet yönetimi, en düşük maliyetli yol, coğrafi bilgi sistemleri, sayısal yükseklik modeli

## Özet

Büyük depremlerden sonra yolların kapanması ve iletişimin kesilmesi, arama-kurtarma ekiplerinin sahaya ulaşmasını geciktirmektedir. Yaygın navigasyon araçları yol ağına bağlıdır ve yol dışı yürüyüşü planlamaz. Bu projede, açık verilerle çalışan ve hesaplarını yerel bilgisayarda yapan bir rota ve arama alanı planlayıcı geliştirilmiştir. Yükseklik, arazi örtüsü, yol ağı ve deprem hasar verisi 30 metrelik ortak bir ızgarada birleştirilmiş, yürüme süresi yönlü bir graf üzerinde hesaplanmıştır. Araçla ulaşım, kayıp kişi olasılık haritası, görüş alanı, helikopter iniş alanı ve suda sürüklenme modülleri aynı arayüzde toplanmıştır. Rota modeli, Hatay'ın iki bölgesinde haritalanmış yollarla karşılaştırılmıştır. Yollar modele gösterilmeden yapılan sınamada, eğime dayalı model düz çizgiye göre ortalama örtüşmeyi Antakya'da 8,1, Amanos'ta 10,6 yüzde puan artırmış ve iki fark da istatistiksel olarak anlamlı bulunmuştur. Arazi örtüsünün eklenmesi, katsayılar veriden öğrenildiğinde bile anlamlı bir katkı sağlamamıştır. Örneklemin neredeyse tamamı toprak yollardan oluştuğu için sonuç, yaya davranışının doğrudan doğrulaması sayılmamaktadır. Suda sürüklenme modeli iki gerçek vakayla düzeltilmiş, ancak taşkında uzak taşınmayı az tahmin etmeyi sürdürmüştür. Yürüme hızını sınamaya yetecek konum izi bulunamamıştır. Çalışma, bütünleşik ve yeniden üretilebilir bir ön ürün sunmakta, sahada kullanımdan önce gerçek olay kayıtlarıyla doğrulama gerektiğini göstermektedir.

## Problem ve amaç

Deprem sonrasında kapanan yollar ve kesilen iletişim, ekiplerin sahaya ulaşmasını geciktirmektedir. Yol ağına bağlı navigasyon araçları, yolun bittiği yerde plan üretemez. Projenin amacı, ekibin güzergahını, kayıp kişinin ulaşmış olabileceği alanı ve arama önceliğini açık veriyle, yerel bilgisayarda hesaplayan bir karar destek aracı geliştirmek ve rota modelinin başarısını ölçmektir.

## Özgün değer

Algoritmaların tek tek yeni olduğu iddia edilmemektedir. Özgün yan; yaya, araç ve karışık rota, olasılık sektörleri, gözcü yerleşimi, iniş alanı ve suda sürüklenmenin tek bir Türkçe araçta birleştirilmesidir. Karışık ulaşımda aracın bırakılacağı yer, iki katmanlı graf üzerinde tek aramayla bulunmaktadır. Rota modeli iki bölgede ayrı test kümesiyle sınanmış, olumsuz bulgular da raporlanmıştır.

## Yöntem

Yükseklik, arazi örtüsü, yol ve hasar verileri 30 metrelik ızgarada birleştirilmiştir. Yürüme süresi, eğime bağlı Tobler fonksiyonu ve zemin katsayılarıyla 16 komşulu yönlü grafta hesaplanmış, en kısa yol Dijkstra algoritmasıyla bulunmuştur. Model, kendisine gösterilmeyen gerçek yollarla karşılaştırılmıştır. Katsayılar eğitim kümesinde ayarlanmış, farklar ayrı test kümesinde Wilcoxon testi ve bootstrap güven aralığıyla değerlendirilmiştir. Suda sürüklenme, 2000 parçacıklı Monte Carlo benzetimiyle modellenmiş ve iki gerçek vakayla karşılaştırılmıştır.

## Bulgular

- Eğim modeli, düz çizgiye göre örtüşmeyi Antakya'da 8,1 (p = 0,0002), Amanos'ta 10,6 yüzde puan (p < 0,0001) artırmıştır.
- Arazi örtüsü anlamlı katkı sağlamamıştır. Kalibre modelin Tobler'e farkı Antakya'da +0,6 (p = 0,93), Amanos'ta +1,8 puandır (p = 0,44).
- Deneydeki güzergahların yaklaşık %98'i toprak yoldur. Bu nedenle sonuç, yaya davranışını doğrudan doğrulamaz.
- Sürüklenme modeli taşkın vakasında gerçek mesafeyi az tahmin etmektedir. İki vaka model düzeltilirken kullanıldığından bağımsız doğrulama değildir.
- Her bölgede yalnız bir yürüyüş izi bulunduğundan GPS hız deneyi sonuçsuz kalmıştır.

## Uygulanabilirlik

Araç açık kaynaklıdır, 95 otomatik testi geçmektedir ve hesaplarını bulut servisi olmadan yapar. Canlı debi ve hava verisi için internet gerekir; yoksa değerler elle girilir. Yeni bir bölge, sınır koordinatları tanımlanıp veriler indirilerek eklenir. Hasar verisi yalnız Antakya merkezini kapsar ve Şubat 2023 durumunu gösterir. Sahada kullanımdan önce arama-kurtarma ekipleriyle deneme ve gerçek olay kayıtlarıyla doğrulama gereklidir.

## Katma değer ve yaygın etki

Olası kullanıcılar AFAD, jandarma arama-kurtarma birimleri, belediyeler ve gönüllü ekiplerdir. Beklenen katkı, planlama süresinin kısalması ve arama önceliklerinin gerekçeli olarak paylaşılabilmesidir. Bu katkı henüz ölçülmemiştir. Kodun ve deney verilerinin açık olması, yöntemin başka afet bölgelerinde sınanmasını sağlar.

## Yapay zekâ kullanım beyanı

Araç ve sürüm: Anthropic Claude (metin taslağı: Claude Opus 5.6; kod aşamasındaki sürüm: [doldurulacak]). Kullanıldığı aşamalar: kod ve deney betiklerinin yazımı, belgelerin hazırlanması, sonuçların ilk yorumu, başvuru metni ve raporun ilk taslağı. Problem tanımı, bölge seçimi ve kapsam kararları başvuru sahibine aittir. [Teslimden önce kendi kontrol ve katkılarınızı doğru biçimde anlatın.]
