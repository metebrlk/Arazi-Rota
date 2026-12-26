# Ders 14: Jüri hazırlığı

Bütün derslerin özeti. Cevapları ezberleme; kendi cümlelerinle, yüksek sesle anlat. Modüle özgü sorular her dersin
"Jüri sorarsa" bölümünde.

## Önce şu üç cümle
1. **Ne:** Afet sonrası arama-kurtarma ekipleri için, yol dışını da hesaba katan rota ve arama alanı planlayıcısı.
2. **Kanıt:** Eğim modeli, gerçek yol güzergahlarını iki ayrı bölgede düz çizgiden anlamlı biçimde iyi açıkladı
   (+8 ve +11 puan).
3. **Sınır:** Arazi örtüsünün katkısını gösteremedik; su modeli bağımsız vakalarla doğrulanmadı.

Üçüncü cümleyi jüri sormadan sen söyle.

## Genel sorular

**1. Özgün katkınız ne?**
Tek tek yöntemler literatürde var: Tobler, Dijkstra, ISRID, Manning, leeway. Katkımız bunları açık veriyle, kendi
bilgisayarında çalışan tek araçta birleştirmek; kara, araç, nehir ve kıyıyı aynı arama planına koymak ve rota
modelini iki bölgede ölçüp olumsuz sonucu da raporlamak. Arazi süresine dayalı olasılık haritası bizim önerimiz,
ama doğrulanmadı.

**2. Neden Google Maps kullanmıyorsunuz?**
Yol ağına bağlıdır, yolun bittiği yerden sonrası için arazi maliyetli rota vermez. Ayrıca internet kesildiğinde
kendi verimizle çalışmaya devam ederiz ve kayıp kişinin konumu üçüncü bir şirketin sunucusuna gitmez.

**3. Arazi örtüsü işe yaramadıysa neden hâlâ uygulamada?**
Veri onu desteklemedi ama çürütmedi de. Enkaz katsayısı deprem senaryosu için gerekli ve OSM verisiyle zaten
ölçülemez. Ayarlanabilir bıraktık, durumu rapora yazdık.

**4. Doğruluğunuz yüzde kaç?**
Tek bir sayı yok. Güzergah örtüşmesinde kanıtımız var, hız için yok, su için yalnız iki vakalık bir kontrol var.
(Ders 8'deki kanıt tablosunu göster.)

**5. Hesap ne kadar sürüyor?**
Antakya'da ~850 bin düğüm, ~13,5 milyon kenar. Graf 1 saniyenin altında kurulur, sonraki rotalar da saniyenin
altındadır. Karışık mod ~1 sn, akış ağı ilk kullanımda birkaç saniye.

**6. Kodu siz mi yazdınız?**
Dürüst cevap: "Problem, bölge, kapsam kararları ve sonuçların yorumu bana ait. Kodu ve belgeleri yapay zekâ destekli
bir araçla hazırladım, README'de yazıyor." Ardından bir dosya açıp anlat. "Bütün modülleri çalıştım" cümlesini
ancak bu dersleri gerçekten bitirdiysen kur; jüri rastgele bir dosya açtırabilir. Yarışma şartnamesinde yapay zekâ
beyanı isteniyorsa ona uy.

**7. Bir uzmanla ya da kurumla çalıştınız mı?**
Yalnız gerçekten olanı söyle: kiminle, ne zaman görüştüğünü ve görüşme sonunda neyin değiştiğini. AFAD, AKUT ya da
jandarmayla iş birliği **yok**; varmış gibi anlaşılacak cümle kurma.

**8. Ekipler bunu yarın kullanabilir mi?**
Hayır, bu bir prototip. Önce sahada deneme, uzman değerlendirmesi ve su modeli için vaka verisi gerekir.

**9. Kötüye kullanılabilir mi?**
Kişi takibi yapmaz, canlı konum toplamaz; kullanıcı noktayı elle girer. Yine de konum verisi hassastır: gerçek bir
olayda görev kartı ve paylaşılan bağlantı kişinin yerini içerir, yetkisiz kişilere verilmemelidir.

**10. Sınırlamalar?**
- 30 m yüzey modeli; bina ve ağaç tepeleri yükseklik sayılır.
- Arazi örtüsü 2021, yani depremden önce. Hasar verisi yalnız Antakya merkezi ve Şubat 2023.
- Yürüme, araç, takılma ve hasar katsayıları kalibre değil.
- Su modeli taşkında uzak taşınmayı az tahmin ediyor; nehir derinliği ve yan kollar yok.
- Kıyı modülü yalnız Samandağ'da var ve hiçbir vakayla sınanmadı.
- Docker kurulumu hazır ama denenmedi. Demoyu normal kurulumla yap.

**11. Sonraki adım?**
Yeni özellik değil, veri: AFAD ya da jandarmadan anonimleştirilmiş vaka kayıtları, ekiplerin GPS izleri ve bir
tatbikatta saha denemesi.

## Cevabını bilmediğin soru gelirse
"Bunu ölçmedik" ya da "Bilmiyorum, şöyle kontrol ederdim" de. Uydurulan tek bir sayı, doğru olan bütün sayıların
güvenilirliğini düşürür.

## Söyleme → bunu söyle
| Söyleme | Söyle |
|---|---|
| "Kişinin yerini buluyor." | "Nereden aramaya başlanacağını öneriyor." |
| "Yapay zekâ rota hesaplıyor." | "Dijkstra algoritması ve fiziksel formüller hesaplıyor." |
| "Gerçek vakalarla doğrulandı." | "İki vakayla sınandı, hata bulunup düzeltildi." |
| "Deprem sonrası güncel yollar." | "Şubat 2023 hasar kaydı." |

## Sunum önerisi (yaklaşık 5 dk, süreyi şartnameye göre ayarla)
1. **Problem (30 sn):** Yol kapalı, internet yok, ekip nereden gitmeli?
2. **Demo (2 dk):** Araç + yürüyüş rotası → hasar verisini aç → olasılık sektörleri → suda sürüklenme → görev kartı.
   Bütün düğmelere basmaya çalışma; bu beşi yeter.
3. **Bilimsel kısım (1,5 dk):** İki bölgelik deney, olumsuz bulgu, iki su vakası ve düzeltilen hata.
4. **Sınırlar ve sonraki adım (1 dk).**

**Demo günü:** İnternetsiz dene. Debiyi elle gir. Aynı ekranların görüntüsünü yedek olarak hazırla.

## Son kontrol
Notlara bakmadan yapabiliyorsan hazırsın:
- [ ] Bir tıklamadan rotanın çizilmesine kadar olan yolu anlatmak (Ders 0)
- [ ] İki katlı grafı kâğıda çizmek (Ders 9)
- [ ] Hız formülünü üç denklemden çıkarmak (Ders 10)
- [ ] "Veri yok" ile "hasar yok" farkını açıklamak (Ders 12)
- [ ] Neden "doğruladık" demediğini açıklamak (Ders 13)
