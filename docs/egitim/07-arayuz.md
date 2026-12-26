# Ders 7: Arayüz

## Yapı
Derleme adımı yok: `index.html` + `style.css` + dört betik.
- `app.js`: harita, sekmeler, rota, ulaşılabilirlik, tek nokta görüş alanı, katmanlar, kısayollar.
- `features.js`: olasılık haritası, çoklu gözcü, iniş alanı, GPX, görev kartı.
- `travel.js`: yürüyerek / araçla / karışık mod, araç tipi, park yeri, alt sekme seçicileri.
- `water.js`: akarsu ve deniz sürüklenmesi, internetten veri çekme, süre düğmeleri.
- `vendor/`: MapLibre GL (harita), mgrs, pmtiles, protomaps basemaps. İnternet olmadan da yüklenir.

## Dört sekme
1. **Rota:** Yürüyerek · Araçla · Araç + yürüyüş
2. **Kayıp kişi:** Karada (ulaşılabilirlik, olasılık) · Suda (akarsu; Samandağ'da deniz de)
3. **Analiz:** Görüş alanı ve gözcüler · Helikopter iniş
4. **Katman:** eğim, arazi örtüsü, yollar, akarsular, altlık harita

## Durum (state)
`state` nesnesi uygulamanın o anki durumunu tutar (rota noktaları, sonuçlar, açık sekme).
Arayüz bu nesneden çizilir. Su bölümünün kendi `water` nesnesi vardır. Yeni bir özellik eklerken önce "durumu
nerede tutacağım" diye düşün.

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

## Jüri sorarsa
**"Sahada stres altındaki biri bunu kullanabilir mi?"**
Gerçek bir ekiple kullanılabilirlik testi yapmadık. Temel kullanım iki tıklama; ayrıntılar "Gelişmiş ayarlar"
altında. Bir sonraki adım, ekiplerle deneyip gözlemek olmalı.

**"Telefonda çalışıyor mu?"**
Tarayıcı tabanlı ama masaüstü için tasarlandı; ayrı bir mobil sürüm yok. Sahaya GPX dosyası ve yazdırılmış
görev kartıyla çıkılması düşünüldü.

## Kendini test et
- Analiz sonuçları neden vektör değil PNG olarak geliyor?
- `requestId` olmasa hangi hata görülürdü?

<details><summary>Cevaplar</summary>

- Yüz binlerce hücreyi çokgen olarak göndermek ağır olurdu; tek bir PNG küçük ve hızlıdır.
- Hızlı iki tıklamada eski rotanın yenisinin üstüne yazılması: haritada yanlış rota görünürdü.
</details>
