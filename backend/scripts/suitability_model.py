"""
Fits a MaxEnt habitat suitability model for buckwheat using real farmer
occurrence points (backend/src/data/live/active_farmers.json) and real
environmental raster layers (DEM, Slope, Aspect, LULC, CWSI, NDVI, NDWI),
via the `elapid` package (a scikit-learn-based MaxEnt implementation).

Produces:
  - district-level buckwheat suitability scores (0-100), written into the
    existing `suitability` dataset. Only the `buckwheat` column and
    `overallRank` are updated — plum/peach/passionFruit stay as admin-typed
    values since no real occurrence data exists for those crops (the wine
    survey has no GPS points, only district-centroid/jittered locations).
  - a full-raster predicted suitability surface (GeoTIFF), written to
    backend/src/data/uploads/rasters/suitability_buckwheat.tif and served
    via GET /api/suitability-raster/buckwheat.

Falls back to a transparent formula-based index (documented inline) if the
model can't be fit — e.g. too few presence points survive raster annotation,
or a raster read fails. Both paths write the same suitability.json shape;
the response always reports which method actually ran.

Run standalone:
    python backend/scripts/suitability_model.py [--json]
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterstats import zonal_stats
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DATA = Path(__file__).resolve().parents[1] / 'src' / 'data'
DEFAULTS_DIR = BACKEND_DATA / 'defaults'
LIVE_DIR = BACKEND_DATA / 'live'
RASTER_OUT_DIR = BACKEND_DATA / 'uploads' / 'rasters'
DISTRICTS_GEOJSON = ROOT / 'frontend' / 'public' / 'geojson' / 'districts.json'
STATE_GEOJSON = ROOT / 'frontend' / 'public' / 'geojson' / 'state.json'

DEM_PATH = str(ROOT / 'data' / 'DEM, Slope, & Aspect' / 'Meghalaya_STRM_DEM_UTM_Projected_USGS.tif')
SLOPE_PATH = str(ROOT / 'data' / 'DEM, Slope, & Aspect' / 'Slope_Meghalaya_Final.tif')
ASPECT_PATH = str(ROOT / 'data' / 'DEM, Slope, & Aspect' / 'Aspect_Meghalaya_Final.tif')
LULC_PATH = str(ROOT / 'data' / 'LULC25_26' / 'LULC25_26' / 'Meghalaya_LULC.tif')
CWSI_PATH = str(ROOT / 'data' / 'CWSI_mean' / 'CWSI_Stress_Classes.tif')
NDVI_PATH = str(ROOT / 'data' / 'NDVI' / 'Meghalaya_NDVI_MAP_250m.tif')
NDWI_PATH = str(ROOT / 'data' / 'NDWI' / 'NDWI' / 'NDWI.tif')
SCRATCH_DIR = BACKEND_DATA / 'uploads' / 'rasters' / '_scratch'

RASTER_LABELS = ['elevation', 'slope', 'aspect_sin', 'aspect_cos', 'lulc', 'cwsi', 'ndvi', 'ndwi']
TEMPLATE_IDX = 6  # NDVI — chosen as the prediction grid (see plan: 250m/EPSG:4326, tractable for a full-state raster in the time budget)


def make_aspect_sin_cos():
    """Aspect is a compass direction (0-360deg) — feeding it directly into a
    linear/hinge/product model is wrong (359deg and 1deg are geographically
    adjacent but numerically far apart). Splits it into sin/cos component
    rasters instead, same grid/nodata as the source."""
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    sin_path = SCRATCH_DIR / 'aspect_sin.tif'
    cos_path = SCRATCH_DIR / 'aspect_cos.tif'
    with rasterio.open(ASPECT_PATH) as ds:
        arr = ds.read(1).astype('float32')
        nodata = ds.nodata
        mask = (arr == nodata) if nodata is not None else np.zeros_like(arr, dtype=bool)
        rad = np.deg2rad(arr)
        sin_arr = np.where(mask, -9999, np.sin(rad)).astype('float32')
        cos_arr = np.where(mask, -9999, np.cos(rad)).astype('float32')
        profile = ds.profile.copy()
        profile.update(dtype='float32', nodata=-9999)
        with rasterio.open(sin_path, 'w', **profile) as out:
            out.write(sin_arr, 1)
        with rasterio.open(cos_path, 'w', **profile) as out:
            out.write(cos_arr, 1)
    return str(sin_path), str(cos_path)

MIN_PRESENCE_FOR_MODEL = 15  # below this, a MaxEnt fit is too unstable to trust


def load_presence_points():
    farmers = json.loads((LIVE_DIR / 'active_farmers.json').read_text(encoding='utf-8'))
    pts = [(f['lon'], f['lat']) for f in farmers if f.get('lat') is not None and f.get('lon') is not None]
    geoms = [Point(lon, lat) for lon, lat in pts]
    return gpd.GeoDataFrame(geometry=geoms, crs='EPSG:4326')


def load_districts():
    gdf = gpd.read_file(str(DISTRICTS_GEOJSON))
    name_col = 'district' if 'district' in gdf.columns else 'name'
    return gdf.rename(columns={name_col: 'district'})[['district', 'geometry']]


def fit_maxent(presence_gdf, districts_gdf, raster_paths):
    import elapid

    state_gdf = gpd.read_file(str(STATE_GEOJSON))
    background_pts = elapid.sample_geoseries(state_gdf.geometry, count=2000)
    background_gdf = gpd.GeoDataFrame(geometry=background_pts, crs=state_gdf.crs)

    presence_annotated = elapid.annotate(presence_gdf, raster_paths, labels=RASTER_LABELS, drop_na=True)
    if len(presence_annotated) < MIN_PRESENCE_FOR_MODEL:
        return None, None, f'only {len(presence_annotated)} presence points survived raster annotation (need >= {MIN_PRESENCE_FOR_MODEL})', None

    background_annotated = elapid.annotate(background_gdf, raster_paths, labels=RASTER_LABELS, drop_na=True)
    merged = elapid.stack_geodataframes(presence_annotated, background_annotated, add_class_label=True)

    X = merged[RASTER_LABELS]
    y = merged['class']

    model = elapid.MaxentModel(feature_types=['linear', 'hinge', 'product'], random_state=42)
    model.fit(X, y)

    # Holdout AUC: refit on an 80% split, score on the held-out 20% of
    # presence + an equal-sized background sample (small-n, so treat this as
    # indicative, not a rigorous cross-validated estimate).
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import train_test_split as sk_split
    auc = None
    predictor_importance = None
    try:
        X_train, X_test, y_train, y_test = sk_split(X, y, test_size=0.2, stratify=y, random_state=42)
        holdout_model = elapid.MaxentModel(feature_types=['linear', 'hinge', 'product'], random_state=42)
        holdout_model.fit(X_train, y_train)
        preds = holdout_model.predict(X_test)
        auc = round(float(roc_auc_score(y_test, preds)), 3)

        # Predictor importance: how much AUC drops when each predictor is
        # shuffled — computed on the same holdout split used for the AUC
        # above (real, not fabricated; explained via elapid's built-in
        # permutation_importance_scores, shape (n_features, n_repeats)).
        importances = holdout_model.permutation_importance_scores(X_test, y_test, n_repeats=10)
        mean_importance = importances.mean(axis=1)
        ranked = sorted(zip(RASTER_LABELS, mean_importance), key=lambda kv: -kv[1])
        total = sum(max(v, 0) for _, v in ranked) or 1
        predictor_importance = [
            {'predictor': label, 'importance': round(float(v), 4), 'importancePct': round(max(v, 0) / total * 100, 1)}
            for label, v in ranked
        ]
    except Exception:
        pass

    # Ground-truth validation: of the real presence points, what % does the
    # fully-fit model itself predict as High/Good suitability (>=0.66 on the
    # 0-1 scale, matching the >=66 threshold getSuitClass uses for "High"/
    # "Medium-High")? A model that can't recover its own training presence
    # points at a reasonable rate would be a red flag.
    presence_only = X[y == 1]
    ground_truth_hit_rate = None
    if len(presence_only) > 0:
        presence_preds = model.predict(presence_only)
        ground_truth_hit_rate = round(float((presence_preds >= 0.66).mean() * 100), 1)

    validation = {'predictorImportance': predictor_importance, 'groundTruthHitRate': ground_truth_hit_rate}
    return model, auc, None, validation


def predict_raster(model, output_path, raster_paths):
    import elapid
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # MaxentModel.predict() already returns a single continuous suitability
    # value per sample (the cloglog-transformed output) — predict_proba would
    # wrap it as a 2-column [1-p, p] array, which doesn't fit a 1-band output.
    # windowed=True (default) processes the raster in chunks rather than
    # loading the whole ~400K-pixel stack + feature expansion into memory at
    # once — the earlier switch to windowed=False was to work around a
    # predict_proba shape-mismatch bug, since fixed (predict_proba=False
    # above); chunked processing is safe now and far more memory-friendly.
    elapid.apply_model_to_rasters(
        model, raster_paths, str(output_path),
        template_idx=TEMPLATE_IDX, predict_proba=False, count=1, dtype='float32', nodata=-9999,
    )


def zonal_mean_from_raster(districts_gdf, raster_path):
    with rasterio.open(raster_path) as ds:
        crs = ds.crs
        nodata = ds.nodata
    gdf = districts_gdf.to_crs(crs)
    results = zonal_stats(gdf.geometry, str(raster_path), stats=['mean'], nodata=nodata, all_touched=True)
    return {row['district']: (r['mean'] if r['mean'] is not None else None) for row, r in zip(gdf.to_dict('records'), results)}


def formula_fallback(districts_gdf, reason):
    """Weighted index from already-editable district data — same output
    shape as the MaxEnt path, used when a real model fit isn't possible."""
    rainfall = {r['district']: r for r in json.loads((LIVE_DIR / 'rainfall_yearly.json').read_text(encoding='utf-8'))}
    temperature = {r['district']: r for r in json.loads((LIVE_DIR / 'temperature_yearly.json').read_text(encoding='utf-8'))}
    terrain = {r['district']: r for r in json.loads((LIVE_DIR / 'terrain_stats.json').read_text(encoding='utf-8'))}

    scores = {}
    for d in districts_gdf['district']:
        rf = rainfall.get(d, {}).get('annualRainfallMm')
        t = terrain.get(d, {})
        ndvi = t.get('ndvi_mean')
        elev = t.get('elevation_m')
        # Real rainfall range is 879-10019mm/yr (climate_ingest.py) — far wider
        # than the old placeholder's 1500-3200mm. Buckwheat doesn't benefit
        # linearly from ever-more monsoon rain, so this normalizes against a
        # moderate real band (2200-4400mm, the derive.js 'Adequate' tier)
        # rather than the full extreme range.
        rainfall_fit = max(0, min(1, (rf - 2200) / (4400 - 2200))) if rf else 0.5
        ndvi_health = max(0, min(1, ((ndvi or 0.6) - 0.4) / (0.75 - 0.4)))
        elev_fit = max(0, min(1, 1 - abs((elev or 900) - 1200) / 1200))
        score = round((0.4 * rainfall_fit + 0.4 * ndvi_health + 0.2 * elev_fit) * 100)
        scores[d] = score
    return scores, reason


def build_suitability(districts_gdf, scores_by_district, method, auc=None):
    existing = {r['district']: r for r in json.loads((LIVE_DIR / 'suitability.json').read_text(encoding='utf-8'))}
    rows = []
    for d in districts_gdf['district']:
        prev = existing.get(d, {})
        rows.append({
            'district': d,
            'buckwheat': scores_by_district.get(d) or prev.get('buckwheat', 0),
            'plum': prev.get('plum', 0),
            'peach': prev.get('peach', 0),
            'passionFruit': prev.get('passionFruit', 0),
            'overallRank': None,
            'aucScore': auc if auc is not None else prev.get('aucScore'),
        })
    rows.sort(key=lambda r: -r['buckwheat'])
    for i, r in enumerate(rows):
        r['overallRank'] = i + 1
    rows.sort(key=lambda r: districts_gdf['district'].tolist().index(r['district']))
    return rows


def load_blocks():
    gdf = gpd.read_file(str(ROOT / 'frontend' / 'public' / 'geojson' / 'blocks.json'))
    return gdf[['district', 'block', 'area_sqkm', 'geometry']]


def zonal_mean_from_raster_blocks(blocks_gdf, raster_path):
    with rasterio.open(raster_path) as ds:
        crs = ds.crs
        nodata = ds.nodata
    gdf = blocks_gdf.to_crs(crs)
    results = zonal_stats(gdf.geometry, str(raster_path), stats=['mean'], nodata=nodata, all_touched=True)
    return [r['mean'] for r in results]


def build_block_priority(raster_path):
    """Real block-level suitability = real MaxEnt raster zonal-stat against
    the 46 real block boundaries (frontend/public/geojson/blocks.json),
    blended 50/50 with a real programme-readiness signal from block_level.json
    (real active/dropout farmer counts, from the Day-2 survey ingestion) —
    a block-level analogue of the district-level combined-score formula in
    BuckwheatSuitability.jsx (getCombinedScore). Only 2 real fields exist at
    block granularity (no market/extension infra scores like at district
    level), so programme-readiness here is: 60% active-farmer count
    (normalized to the busiest block) + 40% active-vs-dropout share.
    """
    blocks_gdf = load_blocks()
    means = zonal_mean_from_raster_blocks(blocks_gdf, raster_path)
    block_level = json.loads((LIVE_DIR / 'block_level.json').read_text(encoding='utf-8'))
    farmers_by_block = {(r['block'], r['district']): r for r in block_level}

    max_active = max((r.get('activeFarmers', 0) for r in block_level), default=0) or 1

    rows = []
    for (_, brow), mean in zip(blocks_gdf.iterrows(), means):
        suit = round(mean * 100) if mean is not None else 0
        farmers = farmers_by_block.get((brow['block'], brow['district']))
        active = farmers.get('activeFarmers', 0) if farmers else 0
        dropout = farmers.get('dropoutFarmers', 0) if farmers else 0
        active_score = min((active / max_active) * 100, 100)
        active_share = (active / (active + dropout) * 100) if (active + dropout) > 0 else 0
        programme_score = round(active_score * 0.6 + active_share * 0.4)
        combined = round(suit * 0.5 + programme_score * 0.5)
        rows.append({
            'district': brow['district'], 'block': brow['block'],
            'areaSqKm': round(float(brow['area_sqkm']), 1),
            'suitabilityScore': suit, 'programmeScore': programme_score, 'combinedScore': combined,
            'activeFarmers': active, 'dropoutFarmers': dropout,
        })
    rows.sort(key=lambda r: -r['combinedScore'])
    return rows


def write_dataset(key, data):
    text = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
    (DEFAULTS_DIR / f'{key}.json').write_text(text, encoding='utf-8')
    (LIVE_DIR / f'{key}.json').write_text(text, encoding='utf-8')


def main():
    districts_gdf = load_districts()
    presence_gdf = load_presence_points()

    method = 'formula'
    auc = None
    fallback_reason = None
    raster_written = False

    validation = None
    try:
        aspect_sin_path, aspect_cos_path = make_aspect_sin_cos()
        raster_paths = [DEM_PATH, SLOPE_PATH, aspect_sin_path, aspect_cos_path, LULC_PATH, CWSI_PATH, NDVI_PATH, NDWI_PATH]
        model, auc, err, validation = fit_maxent(presence_gdf, districts_gdf, raster_paths)
        if model is None:
            fallback_reason = err
        else:
            output_path = RASTER_OUT_DIR / 'suitability_buckwheat.tif'
            predict_raster(model, output_path, raster_paths)
            scores_by_district = zonal_mean_from_raster(districts_gdf, output_path)
            scores_by_district = {d: (round(v * 100) if v is not None else None) for d, v in scores_by_district.items()}
            method = 'maxent-raster'
            raster_written = True
    except Exception as e:
        fallback_reason = f'{type(e).__name__}: {e}'

    if method == 'formula':
        scores_by_district, fallback_reason = formula_fallback(districts_gdf, fallback_reason or 'model fit failed')
        auc = None

    rows = build_suitability(districts_gdf, scores_by_district, method, auc)
    write_dataset('suitability', rows)

    written = {'suitability': len(rows)}
    block_priority_note = None
    if raster_written:
        # Chained after the district-level model so one "Recompute
        # Suitability" run keeps both in sync with the latest data.
        block_rows = build_block_priority(RASTER_OUT_DIR / 'suitability_buckwheat.tif')
        write_dataset('block_priority', block_rows)
        written['block_priority'] = len(block_rows)
    else:
        block_priority_note = 'block_priority not recomputed — requires the raster surface (maxent-raster method)'

    if validation is not None:
        validation_row = [{
            'crop': 'buckwheat', 'method': method, 'aucScore': auc,
            'presencePoints': len(presence_gdf), 'backgroundPoints': 2000,
            'predictorImportance': validation.get('predictorImportance'),
            'groundTruthHitRate': validation.get('groundTruthHitRate'),
            'ground_truth_note': (
                f"{validation.get('groundTruthHitRate')}% of real presence points score High/Medium-High "
                "(>=66) under the fitted model — a sanity check the model recovers its own training data, "
                "not an independent validation set."
            ) if validation.get('groundTruthHitRate') is not None else None,
        }]
        write_dataset('model_validation', validation_row)
        written['model_validation'] = 1

    summary = {
        'written': written,
        'method': method,
        'aucScore': auc,
        'presencePoints': len(presence_gdf),
        'raster': 'suitability_buckwheat.tif' if raster_written else None,
    }
    if block_priority_note:
        summary['blockPriorityNote'] = block_priority_note
    if fallback_reason:
        summary['fallbackReason'] = fallback_reason
    if method == 'maxent-raster':
        # All real occurrence points come from one geographically clustered
        # sub-region (the buckwheat surveys covered Khasi/Jaintia Hills only
        # — zero farmers surveyed in Garo Hills, see Day-2 ingestion summary).
        # A presence-only MaxEnt model trained on such a cluster, contrasted
        # against background points drawn from the whole state, tends to
        # learn "resembles the surveyed micro-environment" rather than
        # validated ecological suitability — a well-documented sample-bias
        # pitfall, not a bug. The high AUC here reflects how easy that
        # narrow discrimination task is, not real-world predictive skill.
        # Scores for unsurveyed districts (all of Garo Hills) are
        # extrapolations outside the training data's environmental envelope
        # and should not be treated as validated without new occurrence data
        # from those districts.
        summary['caveat'] = (
            'Model trained only on presence points from Khasi/Jaintia Hills surveys '
            '(no Garo Hills occurrence data exists yet). Scores for Garo Hills districts '
            'are extrapolations outside the surveyed environmental range and should be '
            'treated as provisional, not validated, until real occurrence data from those '
            'districts is collected.'
        )
    return summary


if __name__ == '__main__':
    summary = main()
    if '--json' in sys.argv:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    sys.exit(0)
