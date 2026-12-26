# Ders 12: Deprem hasar katmanı (EMSR648)

**Dosyalar:** `data/antakya/damage_emsr648.geojson`, `vehicle.py` → `damage_layers`, `costmodel.py`
**Arayüz:** Rota → Gelişmiş ayarlar → "Deprem hasar verisini kullan"

## Amaç
Varsayılan "her yapılaşmış alanda hız yarıya iner" kabulünün yerine gerçek hasar gözlemini koymak ve bu
verinin neyi gösterip neyi göstermediğini bilmek.

## 1. Veri nedir?
Copernicus Acil Durum Yönetim Servisi (EMS), afetten sonra uydu görüntüsünden hasar haritası çıkarır.
EMSR648, 6 Şubat 2023 depremi için açılan kaydın numarasıdır. Kullandığımız parça Antakya merkezidir:

| | Yıkık | Hasarlı | Olası hasarlı | Toplam |
|---|---|---|---|---|
| Yapı adası | 68 | 212 | 114 | 394 |
| Yol kesimi | 39 | 31 | 3 | 73 |

**Dikkat:** "394 bina" deme. Kayıtlar tek bina değil **yapı adasıdır**.

## 2. Hesaba nasıl giriyor?
1. Yapı adası noktaları ızgaraya yazılır ve çevresindeki 1 hücreye (30 m) yayılır: enkaz yola taşar.
2. Yıkık yol kesimi araç için **kapanır** (hız 0).
3. Kalan hücrelerde hız çarpanı:

| Hasar | Araç | Yürüyüş (yapılaşmış alan) |
|---|---|---|
| Kayıt yok (kapsanan alanda) | 1,0 | 0,8 |
| Olası hasarlı | 0,8 | 0,7 |
| Hasarlı | 0,5 | 0,5 |
| Yıkık | 0,2 | 0,3 |

4. **Kapsama:** Herhangi bir kayda ~300 m'den yakın hücreler "veri var" sayılır. Dışarıda genel enkaz
   katsayısı (varsayılan 0,5) geçerli kalır. Kapsanan alan ~29 km², bölgenin %4'ü, yapılaşmış alanın %28'i.

## 3. Örnek: binek araçla (36.1900, 36.1450) → (36.2250, 36.1750)

| Kabul | Mesafe | Süre |
|---|---|---|
| Enkaz yok (1,0) | 5,1 km | 7,3 dk |
| Genel enkaz (0,5) | 5,2 km | 13,6 dk |
| EMSR648 verisi | 5,5 km | 10,8 dk |

Hasar verisi rotayı biraz uzatıyor (kapalı yolların etrafından dolaşıyor) ama süreyi genel kabule göre
**kısaltıyor**: genel kabul her yeri hasarlı sayıyordu, veri hasarın nerede olduğunu söylüyor.

## Alıştırma
`backend/` klasöründe `deneme.py`:

```python
from pathlib import Path
from app.region import load_region
from app.vehicle import VEHICLES, build_vehicle_graph, damage_layers, plan

bolge = load_region(Path("../data/antakya"))
derece, kapali, kapsama = damage_layers(bolge)
print("kapalı hücre:", kapali.sum(), "kapsama km2:", round(kapsama.sum() * 0.0009, 1))
for ad, enkaz, hasar in (("enkaz yok", 1.0, False), ("genel", 0.5, False), ("EMSR648", 0.5, True)):
    g = build_vehicle_graph(bolge, VEHICLES["binek"], rubble=enkaz, use_damage=hasar)
    print(ad, plan(bolge, "arac", [[36.145, 36.19], [36.175, 36.225]], g, None)["summary"])
```

1. Tabloyu yeniden üret.
2. `DAMAGE_ROAD_FACTOR` içinde yıkık çarpanını 0.2'den 0.05'e indir. Rota değişiyor mu, yalnız süre mi? Geri al.

## Jüri sorarsa
**"Bu veri bugün geçerli mi?"**
Hayır. Şubat 2023 durumudur; bugün enkaz kalkmış, yollar değişmiştir. Bu yüzden varsayılan olarak kapalı.
Amacı, bir sonraki afette aynı biçimde gelecek verinin araca nasıl bağlanacağını göstermek.

**"Çarpanları neye göre seçtiniz?"**
Tahmine göre. Hasar derecesi ile araç hızı arasında ölçülmüş bir ilişki kullanmadık. Sıralama mantıklı,
sayıların kendisi doğrulanmış değil.

**"Uydudan hasar tespiti güvenilir mi?"**
Yukarıdan bakıldığı için yan cephe ve iç hasar kaçabilir. "Kayıt yok" bu yüzden "sağlam" demek değildir;
yürüyüşte böyle yerlere yine 0,8 çarpanı veriyoruz.

**"Yeni bir depremde ne kadar sürede kullanılır?"**
Hasar haritası yayımlanana kadar kullanılamaz; ilk saatlerde elde yalnız genel enkaz katsayısı olur.
Verinin araca aktarılması da şu an otomatik değil, dosyanın hazırlanması gerekiyor.

## Kendini test et
- Kapsama maskesi olmasaydı hangi hata çıkardı?
- Kapalı yol yayayı da durdurur mu?

<details><summary>Cevaplar</summary>

- Verinin hiç bakmadığı mahalleler "hasarsız" sanılırdı. "Veri yok" ile "hasar yok" ayrımı, bu dersin en
  önemli fikridir.
- Hayır. `kapali` maskesi yalnız araç grafında kullanılır; yaya yavaşlar ama geçer. Bu da bir kabuldür:
  tamamen çökmüş bir sokaktan yürümek gerçekte mümkün olmayabilir.
- Alıştırma 2: Bu örnekte ne rota ne süre değişir. En hızlı yol, 0,2 çarpanlı hücrelerden zaten kaçıyordu;
  çarpanı daha da düşürmek kullanılmayan yolları yavaşlatır.
</details>
