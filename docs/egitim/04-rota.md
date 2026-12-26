# Ders 4: Rota

## Amaç
Dijkstra sonucunu kullanıcının gördüğü rotaya ve istatistiklere çevirmek.

## routing.py
- `_locate`: (boylam, enlem) → düğüm. Bölge dışında ya da çıkış kenarı yoksa (su, dik) anlamlı hata.
- `_leg`: Tek bacak. Dijkstra + önceki-düğüm zinciri. Hedefe süre sonsuzsa "rota yok".
- `find_route`: Ara noktalar için bacakları uç uca ekler. Her noktanın toplam süresi `cum_time_s`.
- `route_stats`: Mesafe (3B: yatay + yükseklik farkı), tırmanış/iniş, en dik nokta, ve rotanın arazi
  türlerine ve yol sınıflarına göre dağılımı (`Counter`).
- `route_overlap`: İki rotanın ne kadar örtüştüğü. KD-ağacı (`cKDTree`) ile her noktanın diğer
  rotaya en yakın uzaklığı hızlıca bulunur.

## Model kıyası
`/api/route/compare` aynı noktalar için iki modeli birden hesaplar. Arayüzde kırmızı (arazi) ve
mavi kesikli (Tobler) çizgiler. Süreleri doğrudan kıyaslamak yanıltıcıdır: her model süreyi kendi
varsayımlarıyla hesaplar. Asıl ilginç olan güzergah farkıdır.

## Üç ulaşım modu
"Yürüyerek" modu bu dersteki `/api/route`'u kullanır. "Araçla" ve "Araç + yürüyüş" ise
`/api/route/multi` → `vehicle.plan` yolunu izler ve araç ile yürüyüşü ayrı parçalar olarak döner (Ders 9).
"Araç + yürüyüş" yalnız ilk ve son noktayı kullanır, aradaki noktaları hesaba katmaz.

## GPX
`gpx.py`: Rota bir "track" (iz), ara noktalar "waypoint" olarak yazılır. GPS cihazları ve Organic
Maps, OsmAnd gibi uygulamalar okur.

## Alıştırma
1. Gelişmiş ayarlarda "İki yürüyüş modelini karşılaştır"ı aç (yalnız "Yürüyerek" modunda çalışır), enkaz
   katsayısını 0.1 yap. Rota
   kenti nasıl dolanıyor?
2. `route_stats`'a "ortalama hız (km/s)" ekle ve arayüzde göster.

## Jüri sorarsa
**"Bulduğunuz rota gerçekten en iyisi mi?"**
Model ve ızgara içinde evet, Dijkstra en kısa süreyi garanti eder. Gerçek dünyada bu garanti yok: sonuç, hız
varsayımları ve 30 m veri kadar iyidir.

**"Rota tehlikeli yerden geçerse?"**
Azami eğim sınırı ve su engeli var; çığ, heyelan, mayın ya da özel mülk bilgisi yok. Rota öneridir, ekip
sahada karar verir.

## Kendini test et
- Ara noktalı rotada neden her bacak ayrı hesaplanıyor? Tek Dijkstra yetmez mi?
- 3B mesafe ile yatay mesafe arasındaki fark ne zaman önemli olur?

<details><summary>Cevaplar</summary>

- Tek Dijkstra ara noktaya uğramayı bilmez, doğrudan hedefe gider. Sırayla uğramak için her bacak ayrı çözülür.
- Dik arazide. %10 eğimde fark yalnız %0,5; 30°'de ise %15'tir.
</details>
