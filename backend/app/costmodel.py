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

    def normalized(self) -> "CostParams":
        """Önbellek anahtarı olarak kullanılabilmesi için değerleri yuvarlar."""
        if self.model not in MODELS:
            raise ValueError(f"bilinmeyen model: {self.model}")
        return CostParams(self.model, round(self.max_slope_deg, 1), round(self.speed_factor, 2),
                          round(self.rubble_factor, 2), self.use_paths)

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


def surface_factor(landcover: np.ndarray, paths: np.ndarray, p: CostParams) -> np.ndarray:
    """Her piksel için zemin hız katsayısı (0 = geçilemez)."""
    if p.model == "tobler":
        # Temel model zemini yok sayar ama suyu yine de geçilemez kabul eder
        factor = np.where(landcover == 80, 0.0, 1.0)
        return factor
    lut = np.ones(256)
    for code, f in LANDCOVER_FACTOR.items():
        lut[code] = f
    lut[50] = p.rubble_factor
    factor = lut[landcover]
    if p.use_paths:
        for cls, f in PATH_FACTOR.items():
            on_path = paths == cls
            # Yapılaşmış alandaki yollar da enkazdan etkilenir
            factor[on_path] = np.where(landcover[on_path] == 50, min(f, p.rubble_factor * 1.4), f)
    return factor
