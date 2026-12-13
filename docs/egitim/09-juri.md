# Ders 9: Jüri hazırlığı

Muhtemel sorular ve önerilen cevap iskeletleri. Cevapları kendi cümlelerinle, ezberlemeden anlat.

**1. Projenin özgün katkısı ne?**
Tek bir araçta, açık veriyle ve internetsiz çalışan arazi farkında yaya planlaması: yönlü yürüme
modeli, süre tabanlı arama alanı, arazi farkında kayıp kişi olasılığı, çoklu gözcü yerleşimi, iniş
alanı. Ve bunun gerçek güzergahlarla iki bölgede ölçülmesi.

**2. Neden Google Maps kullanmıyorsunuz?**
Google yol ağına bağlıdır, yol dışı rota vermez. Afet bölgesinde yollar kapalı, internet yok.
Ayrıca ticari API'ler kişisel/afet verisini yurt dışına gönderir.

**3. Arazi örtüsü işe yaramadıysa neden hâlâ uygulamada?**
Veri onu doğrulamadı ama çürütmedi de (güven aralıkları sıfırın iki yanında). Enkaz katsayısı
deprem senaryosu için gerekli ve OSM verisiyle zaten ölçülemez. Ayarlanabilir bıraktık, varsayılanı
belgeledik. Rapor bunu açıkça söylüyor.

**4. Doğruluğu nasıl ölçtünüz?**
OSM patikalarıyla güzergah örtüşmesi (eğitim/test ayrımı, düz çizgi tabanı, Wilcoxon, bootstrap)
ve GPS izleriyle hız hatası. (Ders 8)

**5. Hesap süresi?**
~850 bin düğüm, ~13.5 milyon kenar: graf 0.6 sn, rota 0.3 sn, ulaşılabilirlik 0.05 sn. Graf
parametre bazında önbellekte.

**6. Kodu siz mi yazdınız?**
Dürüst cevap: problem tanımı, bölge, kapsam kararları ve sonuçların yorumu benim; kodu yapay zekâ
destekli bir araçla birlikte yazdım ve README'de belirttim. Ardından her modülü bu eğitimlerle
çalıştım: [istedikleri bir dosyayı açıp anlat]. (Şartnamede yapay zekâ ile ilgili madde varsa ona göre.)

**7. Sınırlamalar?**
30 m çözünürlük, DSM (bina/ağaç tepeleri), WorldCover depremden önce, katsayılar kalibre değil,
Türkiye'de ISRID verisi yok, OSM'de yaya patikası az. (`docs/yontem.md` bölüm 8)

**8. Bir sonraki adım?**
GPS izi ve gerçek arama-kurtarma kayıtlarıyla (AFAD, AKUT işbirliği) kalibrasyon, 10 m çözünürlük,
hasar haritası entegrasyonu, mobil sürüm.

## Sunum önerisi (5 dk)
1. Problem (30 sn): Deprem sonrası yol yok, internet yok, ekip nereden yürümeli?
2. Canlı demo (2 dk): Rota → arama alanı → olasılık sektörleri → gözcü → iniş alanı → görev kartı.
3. Bilimsel kısım (1.5 dk): Deney tasarımı ve iki bölgenin sonuçları, negatif bulgu dahil.
4. Sınırlamalar ve gelecek (1 dk).
