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

## GPX
`gpx.py`: Rota bir "track" (iz), ara noktalar "waypoint" olarak yazılır. GPS cihazları ve Organic
Maps, OsmAnd gibi uygulamalar okur.

## Alıştırma
1. Arayüzde aynı iki nokta için "iki modeli karşılaştır"ı aç, enkaz katsayısını 0.1 yap. Rota
   kenti nasıl dolanıyor?
2. `route_stats`'a "ortalama hız (km/s)" ekle ve arayüzde göster.

## Kendini test et
- Ara noktalı rotada neden her bacak ayrı hesaplanıyor? Tek Dijkstra yetmez mi?
- 3B mesafe ile yatay mesafe arasındaki fark ne zaman önemli olur?
