# Ders 13: Gerçek vakalarla sınama

**Dosyalar:** `scripts/validate_water_cases.py`, `results/validation/water_cases.md`

## Amaç
Modeli gerçekle karşılaştırmanın ne kanıtladığını ve ne kanıtlamadığını ayırt etmek. Jürinin en çok
üstüne geleceği konu budur.

> Bu vakalar gerçek insanların ölümüdür. Sunumda isim verme, haber görseli kullanma; "Vaka 1, Vaka 2" de.

## 1. İki vaka
| | Vaka 1 | Vaka 2 |
|---|---|---|
| Yer | Defne Turunçlu, Asi | Demirköprü, Asi |
| Koşul | Taşkına yakın, 104-163 m³/s (GloFAS) | Düşük debi (modelde 5 m³/s kabul edildi) |
| Gerçekte | 9 gün sonra denize döküldüğü yerde, ~42 km ötede | ~20 m ileride, 3 m derinlikte |

Vaka 2'nin yeri bölgemizin **dışında** kalıyor. Bu yüzden Antakya içinde benzer bir Asi noktasında denendi.
Yani o vakanın birebir canlandırması değil, bir davranış kontrolüdür.

## 2. İlk model yanıldı, iki yönde birden
| | Gerçek | İlk model | Düzeltilmiş model |
|---|---|---|---|
| Vaka 1: 9 günde denize ulaşan | ulaştı | %1-4 | %3-12 |
| Vaka 2: 1 saat sonra 100 m içinde | orada | %1 | %64 |
| Vaka 2: 24 saat sonra 100 m içinde | orada | %1 | %44 |

Aralıklar su sıcaklığından geliyor (8, 10, 12 °C). Taşkında cesedi fazla tutuyor, düşük debide fazla
taşıyordu. Tek bir "hız katsayısı" ile ikisi birden düzelmez; eksik olan fizikti:

1. **Harekete geçme eşiği:** Dipteki ceset, akıntı 0,4-0,9 m/s'yi aşmadan oynamaz. (Vaka 2'yi düzeltti.)
2. **Taşkında daha az takılma:** `(10/Q)` üssü 0,25'ten 0,5'e çıktı. (Vaka 1'i biraz iyileştirdi.)

## 3. Hâlâ yanlış olan
Vaka 1'de düzeltilmiş model bile gerçekleşen sonuca en fazla %12 olasılık veriyor; 9. günde medyan 9-11 km,
gerçek ~42 km. Tek bir vaka, düşük olasılıklı bir olayın gerçekleşmesi de olabilir. Ama elimizdeki tek
taşkın vakasında gerçek, modelin kuyruğunda kalıyor. Dürüst cümle: **"Model taşkında uzağa taşınmayı
büyük olasılıkla az tahmin ediyor."**

## 4. Neden "doğruladık" diyemeyiz?
Ders 8'deki eğitim/test ayrımını hatırla. Kuralları bu iki vakaya bakarak değiştirdik, yani bu vakalar artık
**eğitim verisi**. Aynı veriyle hem ayarlayıp hem ölçmek, sınavda soruları önceden görmek gibidir.

| Diyebilirsin | Diyemezsin |
|---|---|
| "İki vakayla sınadık, hatayı bulup düzelttik." | "Modeli doğruladık." |
| "Düşük debideki davranış artık gerçekle uyumlu." | "%64 doğrulukla çalışıyor." |
| "Bağımsız doğrulama için yeni vaka kaydı gerekiyor." | "İki vaka yeterli." |

%64 bir **doğruluk oranı değildir**: parçacıkların yüzde kaçının 100 m içinde kaldığını söyler.

## Alıştırma
1. Repo kökünde `python scripts/validate_water_cases.py` çalıştır (~20 sn). Dosyadaki sayılarla aynı mı?
2. `simulate` içindeki `v_crit` aralığını `rng.uniform(0.0, 0.01, N)` yap, yeniden çalıştır. Vaka 2'ye ne oldu?
   Sonra `git checkout backend/app/water.py results/validation` ile iki dosyayı da geri al.

## Jüri sorarsa
**"Modeliniz doğru mu?"**
Düşük debide makul, taşkında uzak taşınmayı az tahmin ediyor. Bağımsız doğrulaması yok. Bu yüzden çıktıyı
kesin konum değil, arama önceliği olarak sunuyoruz.

**"O zaman ne işe yarar?"**
Aramayı düzenlemeye: hangi köprü ve kıvrımlardan başlanacağı, debi değişince önceliğin nasıl kayacağı. Taşkında
bu sınırı bilerek arama aşağıya, denize doğru genişletilmeli. Karar yine sahadaki uzmanındır.

**"Neden yalnız iki vaka?"**
Yeri, zamanı ve bulunduğu nokta birlikte bilinen vaka gerekiyor; kamuya açık haberlerden bu ikisini
kullanabildik. AFAD ya da jandarma kayıtlarıyla çok daha fazlası yapılabilir.

**"Yeni vakalar gelse nasıl doğrularsınız?"**
Önce modeli dondururuz. Sonra her vakada bedenin bulunduğu yerin, modelin olasılık sıralamasında nereye
düştüğüne bakarız. Bulunan yerler sürekli düşük olasılıklı bölgedeyse model yanlıştır. Ayar gerekirse
vakaların bir kısmını ayırır, hiç dokunmadığımız kısımda ölçeriz.

## Kendini test et
- 100 yeni vaka gelse ve hepsiyle katsayı ayarlasan, sonucu nasıl raporlardın?
- Su 8 °C yerine 12 °C olunca Vaka 1 neden daha çok denize ulaşıyor?

<details><summary>Cevaplar</summary>

- "Kalibre edildi, doğrulanmadı" diye. Doğrulama için ayrı tutulmuş vakalar gerekirdi.
- Yüzeye çıkış 12 °C'de 5-12,5 gün, 8 °C'de 7,5-18,75 gün. Ilık suda 9 gün dolmadan daha çok parçacık yüzeye
  çıkıp hızla taşınıyor.
- Alıştırma 2: Dipteki ceset yeniden neredeyse her akıntıda oynar, 1 saat sonra 100 m içinde kalan
  oran %64'ten %2'ye düşer. Vaka 1'de denize ulaşma oranı neredeyse aynı kalır (%4-12): iki kural iki ayrı
  sorunu çözüyor.
</details>
