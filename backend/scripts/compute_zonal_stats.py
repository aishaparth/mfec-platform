"""
Computes per-district zonal statistics from the real raster layers
(DEM, Slope, Aspect, LULC, CWSI, NDVI, NDWI) against the app's district
boundaries, and writes a new `terrain_stats` dataset.

Rasters are NOT assumed to share a common CRS/resolution — each is
reprojected on the fly (via rasterstats + geopandas .to_crs()) to match
whatever CRS that raster actually has, so this works whether or not the
source files have been manually harmonized.

Run standalone:
    python backend/scripts/compute_zonal_stats.py [--json]

Writes backend/src/data/defaults/terrain_stats.json (mirrored to live/).
"""
import json
import math
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterstats import zonal_stats

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DATA = Path(__file__).resolve().parents[1] / 'src' / 'data'
DEFAULTS_DIR = BACKEND_DATA / 'defaults'
LIVE_DIR = BACKEND_DATA / 'live'
DISTRICTS_GEOJSON = ROOT / 'frontend' / 'public' / 'geojson' / 'districts.json'

RASTERS = {
    'dem':    ROOT / 'data' / 'DEM, Slope, & Aspect' / 'Meghalaya_STRM_DEM_UTM_Projected_USGS.tif',
    'slope':  ROOT / 'data' / 'DEM, Slope, & Aspect' / 'Slope_Meghalaya_Final.tif',
    'aspect': ROOT / 'data' / 'DEM, Slope, & Aspect' / 'Aspect_Meghalaya_Final.tif',
    'lulc':   ROOT / 'data' / 'LULC25_26' / 'LULC25_26' / 'Meghalaya_LULC.tif',
    'cwsi':   ROOT / 'data' / 'CWSI_mean' / 'CWSI_Stress_Classes.tif',
    'ndvi':   ROOT / 'data' / 'NDVI' / 'Meghalaya_NDVI_MAP_250m.tif',
    'ndwi':   ROOT / 'data' / 'NDWI' / 'NDWI' / 'NDWI.tif',
}


def load_districts():
    gdf = gpd.read_file(str(DISTRICTS_GEOJSON))
    name_col = 'district' if 'district' in gdf.columns else 'name'
    return gdf.rename(columns={name_col: 'district'})[['district', 'geometry']]


def raster_nodata_and_crs(path):
    with rasterio.open(path) as ds:
        return ds.nodata, ds.crs


def continuous_stat(districts, path, stat='mean'):
    nodata, crs = raster_nodata_and_crs(path)
    gdf = districts.to_crs(crs)
    results = zonal_stats(gdf.geometry, str(path), stats=[stat], nodata=nodata, all_touched=True)
    return {row['district']: (r[stat] if r[stat] is not None else None) for row, r in zip(gdf.to_dict('records'), results)}


def circular_mean_aspect(districts, path):
    """Aspect is a compass direction (0-360 deg) — arithmetic mean is wrong
    (mean of 350 and 10 should be ~0, not 180). Averages sin/cos instead."""
    nodata, crs = raster_nodata_and_crs(path)
    gdf = districts.to_crs(crs)
    out = {}
    with rasterio.open(path) as ds:
        from rasterio.mask import mask
        for _, row in gdf.iterrows():
            try:
                arr, _ = mask(ds, [row.geometry], crop=True, nodata=nodata)
                arr = arr[0].astype(float)
                valid = arr[arr != nodata] if nodata is not None else arr.ravel()
                valid = valid[~np.isnan(valid)]
                valid = valid[(valid >= 0) & (valid <= 360)]
                if valid.size == 0:
                    out[row['district']] = None
                    continue
                rad = np.deg2rad(valid)
                mean_angle = math.degrees(math.atan2(np.sin(rad).mean(), np.cos(rad).mean()))
                out[row['district']] = round(mean_angle + 360 if mean_angle < 0 else mean_angle, 1)
            except Exception:
                out[row['district']] = None
    return out


def categorical_pct(districts, path):
    nodata, crs = raster_nodata_and_crs(path)
    gdf = districts.to_crs(crs)
    results = zonal_stats(gdf.geometry, str(path), categorical=True, nodata=nodata, all_touched=True)
    out = {}
    for row, r in zip(gdf.to_dict('records'), results):
        total = sum(r.values()) or 1
        out[row['district']] = {str(int(k)): round(v / total * 100, 1) for k, v in r.items() if k is not None}
    return out


# NDWI.tif is a pre-classified 4-class raster (1=Dry Land <-0.2, 2=Low
# Water/Moist Soil -0.2..0.0, 3=Moderate Water 0.0..0.3, 4=Water >0.3 — per
# data/NDWI/Meghalaya_NDWI_4Class_Stats.csv), not a continuous index — there
# is no real continuous NDWI band to read. This computes a real, transparent
# class-weighted proxy from the real class percentages (using each class's
# range midpoint), so downstream consumers get an honest derived number
# instead of a fabricated placeholder.
NDWI_CLASS_MIDPOINTS = {'1': -0.35, '2': -0.10, '3': 0.15, '4': 0.45}


def weighted_ndwi_index(class_pct):
    if not class_pct:
        return None
    return round(sum((class_pct.get(c, 0) / 100.0) * mid for c, mid in NDWI_CLASS_MIDPOINTS.items()), 3)


def moisture_stress_from_weighted_ndwi(w):
    # Thresholds calibrated to the real observed range across Meghalaya's 12
    # districts (~ -0.05 to -0.22) — see compute_zonal_stats.py run output.
    if w is None:
        return None
    if w >= -0.09:
        return 'None'
    if w >= -0.14:
        return 'Low'
    if w >= -0.19:
        return 'Medium'
    return 'High'


def build_terrain_stats():
    districts = load_districts()
    canonical = list(districts['district'])

    elevation = continuous_stat(districts, RASTERS['dem'], 'mean')
    slope = continuous_stat(districts, RASTERS['slope'], 'mean')
    aspect = circular_mean_aspect(districts, RASTERS['aspect'])
    # Raw pixel values are unscaled (range ~700-9000); MODIS NDVI convention
    # is a x0.0001 scale factor (matches the documented source in
    # districtData.js), giving the expected -1..1 NDVI range.
    ndvi_raw = continuous_stat(districts, RASTERS['ndvi'], 'mean')
    ndvi = {d: (v * 0.0001 if v is not None else None) for d, v in ndvi_raw.items()}
    lulc = categorical_pct(districts, RASTERS['lulc'])
    cwsi = categorical_pct(districts, RASTERS['cwsi'])
    ndwi = categorical_pct(districts, RASTERS['ndwi'])

    rows = []
    for d in canonical:
        ndwi_pct = ndwi.get(d, {})
        ndwi_weighted = weighted_ndwi_index(ndwi_pct)
        rows.append({
            'district': d,
            'elevation_m': round(elevation.get(d), 1) if elevation.get(d) is not None else None,
            'slope_deg': round(slope.get(d), 1) if slope.get(d) is not None else None,
            'aspect_deg': aspect.get(d),
            'ndvi_mean': round(ndvi.get(d), 3) if ndvi.get(d) is not None else None,
            'lulc_class_pct': lulc.get(d, {}),
            'cwsi_class_pct': cwsi.get(d, {}),
            'ndwi_class_pct': ndwi_pct,
            'ndwi_weighted': ndwi_weighted,
            'moisture_stress': moisture_stress_from_weighted_ndwi(ndwi_weighted),
        })
    return rows


def write_dataset(key, data):
    text = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
    (DEFAULTS_DIR / f'{key}.json').write_text(text, encoding='utf-8')
    (LIVE_DIR / f'{key}.json').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    rows = build_terrain_stats()
    write_dataset('terrain_stats', rows)
    if '--json' in sys.argv:
        print(json.dumps({'written': {'terrain_stats': len(rows)}}, ensure_ascii=False))
    else:
        print(f'terrain_stats: {len(rows)} districts written')
        for r in rows:
            print(f"  {r['district']}: elev={r['elevation_m']}m slope={r['slope_deg']}deg aspect={r['aspect_deg']}deg ndvi={r['ndvi_mean']}")
    sys.exit(0)
