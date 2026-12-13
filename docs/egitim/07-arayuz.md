# Ders 7: Arayüz

## Yapı
Derleme adımı yok: `index.html` + `style.css` + iki betik.
- `app.js`: harita, sekmeler, rota, ulaşılabilirlik, tek nokta görüş alanı, katmanlar, kısayollar.
- `features.js`: olasılık haritası, çoklu gözcü, iniş alanı, GPX, görev kartı.
- `vendor/`: MapLibre GL (harita), mgrs, pmtiles, protomaps basemaps. İnternet olmadan da yüklenir.

## Durum (state)
Tek bir `state` nesnesi uygulamanın o anki durumunu tutar (rota noktaları, sonuçlar, açık sekme).
Arayüz bu nesneden çizilir. Yeni bir özellik eklerken önce "durumu nerede tutacağım" diye düşün.

## MapLibre kavramları
- **Source (kaynak):** Veri. `geojson` (rota çizgisi), `image` (analiz sonuçları, PNG + 4 köşe),
  `vector` (altlık karolar).
- **Layer (katman):** Kaynağın nasıl çizileceği (`line`, `raster`, `circle`, `symbol`).
- **Stil değişimi:** Altlık değişince bütün kaynaklar silinir; `style.load` olayında
  `addOverlays()` kendi katmanlarımızı yeniden ekler.
- **Raster sonuçlar:** Sunucu analiz sonucunu şeffaf PNG olarak base64 gönderir, harita onu bölgenin
  4 köşesine "gerer". UTM ızgarası haritada hafif döndüğü için 4 köşe gerekir.

## Eşzamanlılık
Kullanıcı hızlı tıklarsa eski istek yeni istekten sonra dönebilir. `state.requestId` her istekte
artar; dönen cevap son isteğe ait değilse çöpe atılır (`if (id !== state.requestId) return`).

## Çevrimdışı altlık
`pmtiles://` protokolü tek bir dosyadan HTTP aralık istekleriyle karo okur. Sunucu sadece dosyayı
statik olarak verir, karo sunucusu gerekmez.

## Alıştırma
1. Tarayıcıda F12 → Network sekmesini aç, bir rota çiz, `/api/route` isteğini ve cevabını incele.
2. Rota rengini `ROUTE_COLORS` içinden değiştir.
3. Kısayollara "R: rotayı ters çevir" ekle (`state.waypoints.reverse()` + `renderWaypoints()` + `updateRoute()`).

## Kendini test et
- Analiz sonuçları neden vektör değil PNG olarak geliyor?
- `requestId` olmasa hangi hata görülürdü?
