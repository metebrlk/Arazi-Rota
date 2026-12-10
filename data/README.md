# data/

Her alt klasör hazırlanmış bir pilot bölgedir: `dem.tif`, `landcover.tif`, `paths.tif`,
`region.json` ve (OSM ile hazırlandıysa) `osm_ways.geojson`. Üç raster de aynı UTM ızgarasına hizalıdır.

- `antakya/`: Hatay, Antakya ve Defne çevresi. 30 m, EPSG:32637. Repoda hazır gelir.
  OSM yol/patika verisi eklemek için: `python scripts/prepare_region.py regions/antakya.json`
- `demo/`: yapay test bölgesi, `python scripts/make_demo_region.py` ile üretilir (Git'e girmez).

Yeni bölge eklemek için `regions/` altına bir JSON yazıp `prepare_region.py` çalıştırmak yeterli.
