# Ders 3: Maliyet modeli ve graf

## Amaç
Projenin kalbi: "buradan oraya yürümek ne kadar sürer" sorusunu bir graf problemine çevirmek.

## Tobler yürüyüş fonksiyonu
`v = 6 · e^(-3.5 · |g + 0.05|)` km/s, `g` = dikey fark / yatay mesafe (iniş negatif).
- Düzde (g = 0): ~5 km/s. En hızlı: %5 inişte (6 km/s). Dik yokuşta hız üstel düşer.
- **Yönlü:** Aynı yamacı inmek çıkmaktan hızlı. "Klasik" (yönsüz) sürüm `|g|` kullanır, iniş = çıkış.

## Zemin katsayısı
Arazi modelinde hız ayrıca çarpılır: orman 0.55, çalılık 0.65, tarım 0.80, yol 1.0... ve deprem
senaryosu için yapılaşmış alanda *enkaz katsayısı* (varsayılan 0.5). Bu değerler `costmodel.py`'de.
Araştırma kısmında bunların veriyle desteklenmediğini bulduk (Ders 8), bu yüzden ayarlanabilirler.
Antakya merkezinde enkaz katsayısının yerine gerçek hasar verisi de kullanılabilir (Ders 12).
Araç için aynı graf fikri, eğim yerine yol türüyle kurulur (Ders 9).

## Izgaradan grafa
- Her piksel bir **düğüm**. Antakya'da 927 x 915 ≈ 850 bin düğüm.
- Her düğüm 16 komşusuna **yönlü kenar** ile bağlı: 8 komşu + 8 "at hamlesi" (satrançtaki gibi 2+1).
  At hamlesi olmasaydı rota sadece 0°, 45°, 90° yönlerinde gidebilir, merdiven gibi görünürdü.
- Kenar ağırlığı = süre (saniye) = mesafe / hız. Yönlü olduğu için A→B ≠ B→A.
- Geçilemez: su, veri yok, azami eğimden dik kenar → kenar hiç eklenmez.

`graph.py → build_graph`, döngü yerine **numpy dilimleme** ile çalışır: "bütün piksellerin sağ
komşusu" tek bir dizi işlemidir. Bu yüzden 13 milyon kenar 1 sn'nin altında kurulur. Python döngüsüyle
dakikalar sürerdi.

## Dijkstra
Bir kaynaktan tüm düğümlere en kısa süreyi bulan klasik algoritma (öncelik kuyruğu ile).
`scipy.sparse.csgraph.dijkstra` C ile yazılmış, ~0.3 sn. `return_predecessors=True` her düğüm için
"buraya hangi düğümden geldim" bilgisini verir; rota bu zincir geriye izlenerek çıkarılır.

## Alıştırma
1. `tobler_kmh(np.array([-0.3, -0.05, 0, 0.1, 0.3]), True)` sonuçlarını hesapla, kâğıda eğri çiz.
2. `graph.py`'de `NEIGHBORS = NEIGHBORS_8` yapıp arayüzde bir rotaya bak. Ne değişti? Geri al.
3. `test_graph.py → test_knight_moves_do_not_jump_over_barrier` testini oku: neyi koruyor?

## Jüri sorarsa
**"Neden A* değil de Dijkstra?"**
Dijkstra tek çalıştırmada bütün noktalara süreyi verir; arama alanı ve iniş alanı sıralaması da aynı sonucu
kullanır. Süre zaten 1 saniyenin altında, A*'ın hız kazancına ihtiyaç yok.

**"Tobler fonksiyonu arama-kurtarma ekibi için uygun mu?"**
Tam değil. Patikada yürüyen sağlıklı yetişkinler için türetilmiştir. Yük, gece ve sedye için tek bir hız katsayısı
kullanıyoruz (ör. sedye 0,45); bu katsayılar ölçülmüş değil, varsayımdır.

## Kendini test et
- Neden düğüm başına 16 kenar, neden 4 değil?
- Graf neden "seyrek matris" (csr_matrix) olarak tutuluyor?
- Yönlü modelde "buradan oraya" ile "oradan buraya" süreleri neden farklı?

<details><summary>Cevaplar</summary>

- 4 komşuyla rota yalnız dik açılarla döner, gerçek mesafeden %40'a kadar uzun çıkabilir. 16 yön bunu azaltır.
- 850 bin x 850 bin'lik tablonun neredeyse tamamı boştur; yalnız var olan ~13,5 milyon kenar saklanır.
- Bir yöndeki çıkış, öbür yönde iniştir ve hızları farklıdır.
</details>
