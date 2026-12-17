# Ders 10: Araçla ulaşım ve suda sürüklenme

Bu ders iki yeni modülü anlatır: `vehicle.py` (araç ve karışık rota) ve `water.py` + `weather.py`
(suda kaybolan kişi). İkisi de önceki derslerdeki graf ve raster fikirlerinin üzerine kurulu.

## 1. Araç grafı neden ayrı?

Yürüyüş grafında her hücre geçilebilir, hız eğime göre değişir. Araçta tersi: çoğu hücre
geçilemez (yol yok), geçilebilen hücrelerde hız yol türüne göre sabittir. `cell_speed()` her hücre
için hız (m/s) ve izin verilen en dik eğimi üretir. `build_vehicle_graph()` aynı 16 komşu döngüsünü
kullanır ama kenar geçilebilirliğini "iki hücre de sürülebilir mi + eğim sınırı aşılıyor mu" ile verir.

**Soru:** Asfalt yolda neden eğim sınırı yok? (Cevap: yol araç için yapılmış; 30 m DSM yol eğimini
yanlış gösterir, sınır koysak gerçek yolları kapatırdık.)

## 2. İki katmanlı graf (karışık mod)

`mixed_graph()` şu blok matrisi kurar:

```
[ araç grafı   park geçişi ]
[    0         yaya grafı  ]
```

Araç katmanındaki *i* düğümünden yaya katmanındaki *N+i* düğümüne park süresi kadar maliyetli bir
kenar var; tersi yok (araca geri binilmez). Dijkstra bu tek grafta en kısa yolu bulunca, yolun
araç katmanından yaya katmanına geçtiği nokta en iyi park yeridir. Ayrı bir "park yeri arama"
algoritmasına gerek kalmaz. Bu, ulaştırma literatüründe "çok modlu (multimodal) graf" denen yöntemdir.

**Alıştırma:** `PARK_SECONDS` değerini 120'den 1200'e çıkar. Karışık rotada araç daha uzağa mı
gidiyor, yoksa erken mi bırakılıyor? Neden?

## 3. Akış ağı (priority-flood)

`hydrology()` her hücrenin suyunu hangi komşuya verdiğini bulur. En alçak kenar hücrelerden başlayan
bir öncelik kuyruğu, yukarı doğru yayılır; her hücre ilk kez kimden "keşfedildiyse" suyunu ona
verir. Böylece çukurlar ve düz alanlar kendiliğinden çözülür. Sonra hücreler ters sırada dolaşılıp
havza alanı (akış birikimi) toplanır.

**Soru:** Neden su hücrelerini DEM'de 10 m alçaltıyoruz? (Cevap: DSM'de köprü ve bina gürültüsü
akışı yataktan saptırabilir; yakma, akışı nehir yatağına zorlar.)

## 4. Hız: Manning + hidrolik geometri

Manning: v = (1/n)·R^(2/3)·S^(1/2). Geniş kanalda R ≈ derinlik. Genişliği W = a·Q^0.5 ile ve
Q = W·d·v eşitliğiyle birleştirince v = a^-0.4 · Q^0.2 · S^0.3 · n^-0.6 çıkar. Kâğıt üzerinde bu
türetmeyi kendin yap: jüride sorulursa en güçlü cevabın bu olur.

Dikkat: Q^0.2 demek, debi 10 kat artınca hız sadece ~1.6 kat artar. Taşkında cesedin çok daha uzağa
gitmesinin asıl nedeni takılmanın azalmasıdır (`flood_scale`).

## 5. Monte Carlo ve takılma

Her parçacığın kendi n ve a değeri var: bilmediğimiz şeyi rastgele seçip sonuçta dağılım olarak
görüyoruz. Takılma için her parçacık bir "bütçe" çeker (üstel dağılım). Akış ekseni boyunca
birikimli tehlike H(s) bütçeyi doldurduğu yerde parçacık takılır. Bu, hayatta kalma analizindeki
tehlike oranı (hazard) fikrinin aynısıdır.

**Alıştırma:** `find_snags()` içinde köprü olasılığını 0.15'ten 0.5'e çıkar. 1 günlük sonuçta
arama noktaları köprülere mi kayıyor?

## 6. Hava ve debi

`weather.py` internet varsa GloFAS debisini ve Open-Meteo yağışını çeker. GloFAS zaten yağışı
içerdiği için yağışı ikinci kez eklemiyoruz. Küçük derede (havza < 100 km²) GloFAS işe yaramaz;
orada rasyonel yöntem (Q = 0.278·C·i·A) kullanılır.

## 7. Deniz (coast.py) ve hasar verisi

Denizde nesne iki kuvvetle taşınır: akıntı ve rüzgâr (leeway). `simulate_sea()` her parçacığa
kendi leeway oranını ve akıntı hatasını verir, 10 dakikalık adımlarla ilerletir, karaya değeni
"kıyıya vurmuş" sayar. Hasar verisinde (`damage_layers()`), yıkık yol kesimleri kapanır, hasarlı
yapı adalarının yanındaki yollar yavaşlar.

## 8. Gerçek vakalarla sınama: dürüstlük dersi

`scripts/validate_water_cases.py` iki Asi vakasını çalıştırır. İlk model ikisinde de tutmadı;
düzeltmeden sonra biri makul, diğeri hâlâ zayıf. Jüriye bunu saklamadan anlat: "Model önce yanlıştı,
nedenini bulduk, düzelttik, ama iki vakayla doğrulanmış sayılmaz" demek, "çalışıyor" demekten daha
güçlüdür.

## Sınırlar (ezberle, jüride kendin söyle)

- Derinlik ve dip verisi yok; hız mertebe düzeyinde.
- Baraj ve savaklar yok; kollardan gelen debi ihmal.
- Takılma ve yüzeye çıkış katsayıları kalibre edilmedi.
- Araç hızları sabit; trafik ve yol kapanması yok.

## Kendini sına

1. Karışık modda araç hiç kullanılmıyorsa sonuç ne gösterir?
2. Su sıcaklığı 25 °C ile 8 °C arasında batmış bir cesedin 3 günlük sonucu neden farklı?
3. GloFAS değeri küçük bir dere için neden yanıltıcı olabilir?
