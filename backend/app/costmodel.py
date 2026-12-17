"""Yürüme hızı ve arazi maliyeti modelleri.

İki model var ve araştırma kısmında birbiriyle karşılaştırılıyor:

* "tobler": Klasik, yönsüz Tobler. Sadece eğimin büyüklüğüne bakar, iniş ile çıkışı
  aynı sayar, arazi örtüsünü ve yolları yok sayar. Literatürdeki en yaygın temel model.
* "arazi": Yönlü Tobler (inişte hızlı, dik inişte yavaş) + arazi örtüsü katsayısı
  + yol/patika katsayısı + deprem sonrası yapılaşmış alan (enkaz) cezası.

Katsayılar literatürdeki yaya hareketliliği çalışmalarından esinlenen başlangıç
değerleridir, kesin değildir. Bu yüzden API'den değiştirilebilirler.
"""
from dataclasses import asdict, dataclass

import numpy as np

# Arazi örtüsü hız katsayısı (1.0 = düz, açık zeminde Tobler hızı)
LANDCOVER_FACTOR = {
    10: 0.55,  # orman: çalı altı, devrik ağaç
    20: 0.65,  # çalılık (Hatay'da yoğun maki)
    30: 0.90,  # çayır
    40: 0.80,  # tarla: sürülmüş toprak, çit
    50: 1.00,  # yapılaşmış alan (enkaz cezası ayrıca uygulanır)
    60: 0.85,  # çıplak kaya / seyrek bitki
    70: 0.40,  # kar
    80: 0.00,  # su: geçilemez (köprü varsa yol katsayısı geçerli)
    90: 0.30,  # sulak alan
    95: 0.20,  # mangrov
    100: 0.75, # yosun/liken
}
# Yol sınıfı hız katsayısı: arazi örtüsünün yerine geçer
PATH_FACTOR = {1: 1.00, 2: 0.95, 3: 0.90}

MODELS = ("tobler", "arazi")


@dataclass(frozen=True)
class CostParams:
    model: str = "arazi"
    max_slope_deg: float = 40.0   # bundan dik yamaçlar geçilemez
    speed_factor: float = 1.0     # ekip hızı (ör. 0.7 = yüklü ekip / gece)
    rubble_factor: float = 0.5    # yapılaşmış alandaki hız çarpanı (deprem sonrası enkaz)
    use_paths: bool = True        # OSM yol/patikalarını kullan
    # Arazi örtüsü katsayılarını değiştirmek için: ((sınıf, katsayı), ...). None = varsayılanlar.
    # Kalibrasyon scripti bunu kullanır. 50 (yapılaşmış) verilirse rubble_factor'ın yerine geçer.
    landcover_factors: tuple[tuple[int, float], ...] | None = None
    use_damage: bool = False      # EMSR648 hasar verisi varsa yapılaşmış alanda genel enkaz yerine kullan

    def normalized(self) -> "CostParams":
        """Önbellek anahtarı olarak kullanılabilmesi için değerleri yuvarlar."""
        if self.model not in MODELS:
            raise ValueError(f"bilinmeyen model: {self.model}")
        lf = None
        if self.landcover_factors:
            lf = tuple(sorted((int(k), round(float(v), 3)) for k, v in self.landcover_factors))
        return CostParams(self.model, round(self.max_slope_deg, 1), round(self.speed_factor, 2),
                          round(self.rubble_factor, 2), self.use_paths, lf, self.use_damage)

    def as_dict(self) -> dict:
        return asdict(self)


def tobler_kmh(gradient: np.ndarray, directional: bool) -> np.ndarray:
    """Tobler yürüyüş fonksiyonu. gradient = dikey fark / yatay mesafe (iniş negatif).

    Yönlü: 6·e^(-3.5·|g + 0.05|) -> en hızlı ~%5 inişte (6 km/s), düzde ~5 km/s.
    Yönsüz: iniş de çıkış gibi değerlendirilir.
    """
    if directional:
        return 6.0 * np.exp(-3.5 * np.abs(gradient + 0.05))
    return 6.0 * np.exp(-3.5 * (np.abs(gradient) + 0.05))


def surface_factor(landcover: np.ndarray, paths: np.ndarray, p: CostParams, damage=None) -> np.ndarray:
    """Her piksel için zemin hız katsayısı (0 = geçilemez)."""
    if p.model == "tobler":
        # Temel model zemini yok sayar ama suyu yine de geçilemez kabul eder
        factor = np.where(landcover == 80, 0.0, 1.0)
        return factor
    lut = np.ones(256)
    for code, f in LANDCOVER_FACTOR.items():
        lut[code] = f
    lut[50] = p.rubble_factor
    for code, f in p.landcover_factors or ():
        lut[code] = f
    rubble = lut[50]
    factor = lut[landcover]
    if p.use_paths:
        for cls, f in PATH_FACTOR.items():
            on_path = paths == cls
            # Yapılaşmış alandaki yollar da enkazdan etkilenir
            factor[on_path] = np.where(landcover[on_path] == 50, min(f, rubble * 1.4), f)
    if damage is not None and p.use_damage:
        # Gerçek hasar verisinin kapsadığı yerde, yapılaşmış alanın hızı hasar derecesinden gelir
        from .vehicle import DAMAGE_WALK_FACTOR

        grade, blocked, covered = damage
        built = (landcover == 50) & covered
        for code, f in DAMAGE_WALK_FACTOR.items():
            m = built & (grade == code)
            factor[m] = np.where(paths[m] > 0, min(1.0, f * 1.4), f)
    return factor
