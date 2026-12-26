# Ders 9: Araçla ve karışık rota

**Dosya:** `backend/app/vehicle.py` · **Arayüz:** Rota sekmesi → "Araçla" ya da "Araç + yürüyüş"

## Amaç
"Araçla nereye kadar gidebilirim, nerede inip yürümeliyim?" sorusunun nasıl tek bir Dijkstra ile
çözüldüğünü anlamak. Ders 3 (graf) bilinmeden bu ders oturmaz.

## 1. Araç grafı yaya grafından neden ayrı?
Yayada neredeyse her hücre geçilebilir, hızı eğim belirler. Araçta tersi: hücrelerin çoğu geçilemez
(yol yok), geçilenlerde hızı **yol türü** belirler, eğim ise "çıkabilir mi, çıkamaz mı" sınırıdır.

| Araç | Köy yolu | Toprak yol | Toprak yolda en dik eğim | Yol dışı |
|---|---|---|---|---|
| Binek | 45 km/sa | 12 km/sa | %15 | çıkamaz |
| 4x4 | 45 km/sa | 20 km/sa | %35 | 8 km/sa, en çok %20 eğim |
| Motosiklet | 45 km/sa | 20 km/sa | %30 | 6 km/sa, en çok %15 eğim |

Bu sayılar `VEHICLES` sözlüğünde durur. Seçilmiş başlangıç değerleridir, ölçülmemiştir.

Kodda sırayla:
- `road_raster`: OSM `highway` etiketini 7 yol türüne çevirip 30 m ızgaraya yazar. Aynı hücreden iki yol
  geçiyorsa büyük yol üstte kalır.
- `cell_speed`: her hücre için hız ve izin verilen en dik eğim. Hız 0 = geçilemez.
- `build_vehicle_graph`: Ders 3'teki 16 komşu döngüsünün aynısı. Yalnız geçilebilirlik kuralı farklı.
- `snap`: tıklanan nokta yolda değilse en yakın sürülebilir hücreye taşınır (en çok 1,5 km).

**Asfaltta neden eğim sınırı yok?** Yol zaten araç için yapılmış. 30 m'lik yüzey modeli, dar bir yolun
eğimini yanındaki yamaçla karıştırıp olduğundan dik gösterebilir; sınır koysak gerçek yolları kapatırdık.

## 2. Karışık mod: iki katlı bina
Her hücreden iki tane olduğunu düşün: **araç katı** ve **yaya katı**. İki kat arasında, her sürülebilir
hücrede 2 dakikalık (park süresi) **tek yönlü** bir merdiven var.

```
[ araç grafı   park geçişi ]
[    0         yaya grafı  ]        <- mixed_graph(): 2N x 2N seyrek matris
```

Başlangıç araç katında, hedef yaya katında. Dijkstra en kısa yolu bulunca, yolun kat değiştirdiği hücre
en iyi park yeridir. Ayrı bir "park yeri arama" algoritması gerekmez. Bu yapıya **çok modlu graf** denir.

## 3. Gerçek bir örnek
Antakya merkezden (36.2025, 36.1606) doğuya, (36.2000, 36.2100) noktasına, enkaz katsayısı 0.5:

| | Mesafe | Süre |
|---|---|---|
| Sadece yürüyüş | 5,6 km | 108 dk |
| Binek + yürüyüş | 10,2 km araç + 0,2 km yürüyüş | 26 dk |

Araç neredeyse iki kat yol gidiyor ama çok daha erken varıyor. Kısa yol ile hızlı yol aynı şey değildir.

Araç tipi de rotayı değiştirir. (36.1600, 36.2200) hedefine binek 17,1 km (32 dk), 4x4 12,3 km (27 dk)
gider: 4x4, bineğin çıkamadığı toprak yolu kullanabiliyor.

## Alıştırma
`backend/` klasöründe `deneme.py` adıyla kaydet, `python deneme.py` ile çalıştır:

```python
from pathlib import Path
from app.costmodel import CostParams
from app.graph import build_graph
from app.region import load_region
from app.vehicle import VEHICLES, build_vehicle_graph, plan

bolge = load_region(Path("../data/antakya"))
yaya = build_graph(bolge, CostParams())
arac = build_vehicle_graph(bolge, VEHICLES["binek"], rubble=0.5)
for park_sn in (120, 1200):
    print(park_sn, plan(bolge, "karisik", [[36.1606, 36.2025], [36.21, 36.20]], arac, yaya, park_s=park_sn)["summary"])
```

1. Park süresi 2 dakikadan 20 dakikaya çıkınca park yeri değişti mi? Çalıştırmadan önce tahmin et.
2. `"binek"` yerine `"4x4"` yazıp hedefi `[36.22, 36.16]` yap. Bineğe göre ne değişti?

## Jüri sorarsa
**"Araç hızlarını nereden aldınız?"**
Tipik değerlerden seçtik, ölçmedik ve kalibre etmedik. Süreler bu yüzden yaklaşıktır. Yolun hangi noktada
bittiği ve nereden yürünmesi gerektiği, dakikanın kendisinden daha güvenilir bir bilgidir.

**"Kapalı yolları biliyor musunuz?"**
Genel olarak hayır. Trafik ve güncel yol kapanması yok. Yalnız Antakya merkezi için Şubat 2023 hasar verisi
eklenebiliyor (Ders 12). Sahadan gelen kapanma bilgisini işlemek doğal bir sonraki adım.

**"Bunun navigasyon uygulamasından farkı ne?"**
Navigasyon yolun bittiği yerde durur. Biz yolun bittiği yerden sonrasını da aynı hesaba katıyoruz ve aracın
nerede bırakılacağını süreyi en aza indirecek şekilde seçiyoruz.

## Kendini test et
- Araca geri binmek neden modelde yok? Eklemek için hangi kenar gerekir?
- Binek için yol dışı hücre sayısı neden hiç artmaz?

<details><summary>Cevaplar</summary>

- Alıştırma 1: Park yeri **değişmez**, yalnız toplam süre 18 dakika artar. Yol tam bir kez kat değiştirdiği
  için park süresi her seçeneğe aynı sabiti ekler; sabit eklemek sıralamayı bozmaz. Park süresi yere göre
  değişseydi (ör. kentte 10 dk, kırda 1 dk) sonuç değişebilirdi.
- Geri binme: yaya katından araç katına kenar gerekir, ama yalnız aracın bırakıldığı hücrede geçerli olmalı.
  Bu, grafın "araç nerede" bilgisini de taşımasını gerektirir ve düğüm sayısını patlatır.
- Binekte `offroad_kmh` 0'dır, kod yol dışı bölümünü hiç çalıştırmaz.
</details>
