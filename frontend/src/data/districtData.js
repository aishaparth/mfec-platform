// ── 12 Real Meghalaya Districts (from data/Districts_12 shapefile) ─────────────
export const suitabilityData = [
  { district: 'East Khasi Hills',         buckwheat: 87, plum: 91, peach: 88, passionFruit: 75, overallRank: 1,  aucScore: 0.89 },
  { district: 'West Khasi Hills',         buckwheat: 82, plum: 86, peach: 83, passionFruit: 70, overallRank: 2,  aucScore: 0.86 },
  { district: 'West Jaintia Hills',       buckwheat: 78, plum: 80, peach: 76, passionFruit: 72, overallRank: 3,  aucScore: 0.83 },
  { district: 'South West Khasi Hills',   buckwheat: 72, plum: 75, peach: 71, passionFruit: 65, overallRank: 4,  aucScore: 0.80 },
  { district: 'Eastern West Khasi Hills', buckwheat: 68, plum: 70, peach: 67, passionFruit: 68, overallRank: 5,  aucScore: 0.78 },
  { district: 'East Jaintia Hills',       buckwheat: 65, plum: 68, peach: 63, passionFruit: 78, overallRank: 6,  aucScore: 0.76 },
  { district: 'Ri Bhoi',                  buckwheat: 58, plum: 55, peach: 52, passionFruit: 82, overallRank: 7,  aucScore: 0.74 },
  { district: 'North Garo Hills',         buckwheat: 48, plum: 42, peach: 40, passionFruit: 72, overallRank: 8,  aucScore: 0.72 },
  { district: 'East Garo Hills',          buckwheat: 42, plum: 38, peach: 36, passionFruit: 78, overallRank: 9,  aucScore: 0.71 },
  { district: 'West Garo Hills',          buckwheat: 38, plum: 35, peach: 33, passionFruit: 80, overallRank: 10, aucScore: 0.70 },
  { district: 'South Garo Hills',         buckwheat: 35, plum: 30, peach: 28, passionFruit: 73, overallRank: 11, aucScore: 0.72 },
  { district: 'South West Garo Hills',    buckwheat: 32, plum: 28, peach: 26, passionFruit: 75, overallRank: 12, aucScore: 0.71 },
];

export const climateData = [
  { district: 'East Khasi Hills',         temp: 17.2, rainfall: 2380, frostDays: 12, frostLevel: 'High',    waterClass: 'High' },
  { district: 'West Khasi Hills',         temp: 16.8, rainfall: 3200, frostDays: 8,  frostLevel: 'Medium',  waterClass: 'Very High' },
  { district: 'West Jaintia Hills',       temp: 18.5, rainfall: 2600, frostDays: 5,  frostLevel: 'Medium',  waterClass: 'Very High' },
  { district: 'South West Khasi Hills',   temp: 20.1, rainfall: 1950, frostDays: 2,  frostLevel: 'Low',     waterClass: 'Medium' },
  { district: 'Eastern West Khasi Hills', temp: 19.2, rainfall: 2100, frostDays: 3,  frostLevel: 'Low',     waterClass: 'High' },
  { district: 'East Jaintia Hills',       temp: 21.5, rainfall: 1780, frostDays: 1,  frostLevel: 'Minimal', waterClass: 'Medium' },
  { district: 'Ri Bhoi',                  temp: 22.3, rainfall: 1850, frostDays: 0,  frostLevel: 'None',    waterClass: 'Medium' },
  { district: 'North Garo Hills',         temp: 23.8, rainfall: 2150, frostDays: 0,  frostLevel: 'None',    waterClass: 'High' },
  { district: 'East Garo Hills',          temp: 24.5, rainfall: 2050, frostDays: 0,  frostLevel: 'None',    waterClass: 'High' },
  { district: 'West Garo Hills',          temp: 25.1, rainfall: 2800, frostDays: 0,  frostLevel: 'None',    waterClass: 'Very High' },
  { district: 'South Garo Hills',         temp: 26.2, rainfall: 2100, frostDays: 0,  frostLevel: 'None',    waterClass: 'High' },
  { district: 'South West Garo Hills',    temp: 25.8, rainfall: 1950, frostDays: 0,  frostLevel: 'None',    waterClass: 'Medium' },
];

// ── Crop Health Data — NDVI and NDWI are both real (GEE-derived) ──────────
// ndvi/ndviClass/healthStatus/vegetationCoverPct are computed from the real
// raster data/NDVI/Meghalaya_NDVI_MAP_250m.tif (a GEE composite, x0.0001
// scale factor applied) via backend/scripts/compute_zonal_stats.py.
//
// ndwi/moistureStress are also real, but NDWI.tif (data/NDWI/NDWI/NDWI.tif)
// is a pre-classified 4-class water-stress raster, not a continuous index —
// there is no real continuous NDWI band. `ndwi` here is a transparent
// class-weighted proxy computed from the real class percentages (see
// weighted_ndwi_index() in compute_zonal_stats.py), which is why it reads
// negative (Meghalaya's real class distribution is dry-land/low-moisture
// dominant) rather than the old placeholder's arbitrary positive range.
//
// See backend/src/data/live/terrain_stats.json for both source zonal values
// and backend/src/data/derive.js for the classification thresholds.
//
// buckwheatCoverHa remains the original estimate pending real crop-presence/
// LULC-class-name data. anomalyFlag/prevSeasonNDVI are not derivable from a
// single raster snapshot (no second time-period composite to compare against).
export const ndviData = [
  { district: 'East Khasi Hills',         ndvi: 0.66, ndviClass: 'High',      ndwi: -0.167, moistureStress: 'Medium', healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa: 5310, vegetationCoverPct: 66, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'West Khasi Hills',         ndvi: 0.71, ndviClass: 'Very High', ndwi: -0.223, moistureStress: 'High',   healthStatus: 'Excellent', anomalyFlag: false, buckwheatCoverHa:  170, vegetationCoverPct: 71, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'West Jaintia Hills',       ndvi: 0.66, ndviClass: 'High',      ndwi: -0.118, moistureStress: 'Low',    healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa: 1040, vegetationCoverPct: 66, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'South West Khasi Hills',   ndvi: 0.67, ndviClass: 'High',      ndwi: -0.170, moistureStress: 'Medium', healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa:  940, vegetationCoverPct: 67, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'Eastern West Khasi Hills', ndvi: 0.65, ndviClass: 'High',      ndwi: -0.146, moistureStress: 'Medium', healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa:  500, vegetationCoverPct: 65, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'East Jaintia Hills',       ndvi: 0.67, ndviClass: 'High',      ndwi: -0.159, moistureStress: 'Medium', healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa:  530, vegetationCoverPct: 67, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'Ri Bhoi',                  ndvi: 0.66, ndviClass: 'High',      ndwi: -0.117, moistureStress: 'Low',    healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa:  460, vegetationCoverPct: 66, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'North Garo Hills',         ndvi: 0.70, ndviClass: 'High',      ndwi: -0.062, moistureStress: 'None',   healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa:  190, vegetationCoverPct: 70, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'East Garo Hills',          ndvi: 0.72, ndviClass: 'Very High', ndwi: -0.178, moistureStress: 'Medium', healthStatus: 'Excellent', anomalyFlag: false, buckwheatCoverHa:   70, vegetationCoverPct: 72, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'West Garo Hills',          ndvi: 0.70, ndviClass: 'High',      ndwi: -0.067, moistureStress: 'None',   healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa:  350, vegetationCoverPct: 70, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'South Garo Hills',         ndvi: 0.73, ndviClass: 'Very High', ndwi: -0.212, moistureStress: 'High',   healthStatus: 'Excellent', anomalyFlag: false, buckwheatCoverHa:  190, vegetationCoverPct: 73, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
  { district: 'South West Garo Hills',    ndvi: 0.69, ndviClass: 'High',      ndwi: -0.052, moistureStress: 'None',   healthStatus: 'Good',      anomalyFlag: false, buckwheatCoverHa:  100, vegetationCoverPct: 69, season: 'GEE composite (real)', sentinelDate: 'Meghalaya_NDVI_MAP_250m.tif', prevSeasonNDVI: null },
];

export const waterData = [
  { district: 'East Khasi Hills',         rainfall: 2380, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'High',      irrigation: 'None',    adequacy: 'Very High' },
  { district: 'West Khasi Hills',         rainfall: 3200, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'Very High', irrigation: 'None',    adequacy: 'Very High' },
  { district: 'West Jaintia Hills',       rainfall: 2600, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'Very High', irrigation: 'None',    adequacy: 'Very High' },
  { district: 'South West Khasi Hills',   rainfall: 1950, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'Medium',    irrigation: 'Minimal', adequacy: 'High'      },
  { district: 'Eastern West Khasi Hills', rainfall: 2100, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'High',      irrigation: 'None',    adequacy: 'High'      },
  { district: 'East Jaintia Hills',       rainfall: 1780, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'Medium',    irrigation: 'Minimal', adequacy: 'High'      },
  { district: 'Ri Bhoi',                  rainfall: 1850, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'Medium',    irrigation: 'Minimal', adequacy: 'High'      },
  { district: 'North Garo Hills',         rainfall: 2150, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'High',      irrigation: 'None',    adequacy: 'High'      },
  { district: 'East Garo Hills',          rainfall: 2050, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'High',      irrigation: 'None',    adequacy: 'High'      },
  { district: 'West Garo Hills',          rainfall: 2800, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'Very High', irrigation: 'None',    adequacy: 'Very High' },
  { district: 'South Garo Hills',         rainfall: 2100, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'High',      irrigation: 'None',    adequacy: 'High'      },
  { district: 'South West Garo Hills',    rainfall: 1950, cwrBuckwheat: 350, cwrPlum: 720, cwrPeach: 680, cwrPassionFruit: 1400, waterClass: 'Medium',    irrigation: 'Minimal', adequacy: 'High'      },
];

// Block-level priority is now real, computed data — see `block_priority`
// dataset (backend/scripts/suitability_model.py: real MaxEnt raster zonal
// stats against the 46 real Blocks_46 blocks + real farmer counts), served
// via useData().blockPriority in PriorityZones.jsx. The hardcoded array that
// used to live here has been removed.

// User-supplied pastel palette (pink / blue / purple / green / yellow),
// mapped High->Very Low in that order. Used as-is for map fills and legend
// chips. Badge text/border use a darker shade of the same hue for
// readability against white — the pastel itself is too light for text.
export function getSuitColor(score) {
  if (score >= 86) return '#F5A3A4'; // pink
  if (score >= 66) return '#8CC6D9'; // blue
  if (score >= 46) return '#C4A8E8'; // purple
  if (score >= 26) return '#AFD3B7'; // green
  return '#F9E68C'; // yellow
}
export function getSuitClass(score) {
  if (score >= 86) return 'High';
  if (score >= 66) return 'Medium-High';
  if (score >= 46) return 'Medium';
  if (score >= 26) return 'Low';
  return 'Very Low';
}
export function getSuitBadgeStyle(score) {
  if (score >= 86) return { background: '#FCEBEC', color: '#B3474A', border: '1px solid #F5A3A4' };
  if (score >= 66) return { background: '#EAF6FA', color: '#2E7A93', border: '1px solid #8CC6D9' };
  if (score >= 46) return { background: '#F4EEFC', color: '#7B4FA6', border: '1px solid #C4A8E8' };
  if (score >= 26) return { background: '#EEF7F0', color: '#4B8058', border: '1px solid #AFD3B7' };
  return { background: '#FDF9E9', color: '#93750A', border: '1px solid #F9E68C' };
}
export function getFrostColor(level) {
  if (level === 'High')    return '#B71C1C';
  if (level === 'Medium')  return '#E64A19';
  if (level === 'Low')     return '#F57F17';
  if (level === 'Minimal') return '#8BC34A';
  return '#1B5E20';
}
export function getNDVIColor(ndvi) {
  if (ndvi >= 0.70) return '#1B5E20';
  if (ndvi >= 0.60) return '#388E3C';
  if (ndvi >= 0.50) return '#8BC34A';
  if (ndvi >= 0.40) return '#FDD835';
  return '#E53935';
}
export function getWaterColor(cls) {
  if (cls === 'Very High') return '#0D47A1';
  if (cls === 'High')      return '#1976D2';
  if (cls === 'Medium')    return '#64B5F6';
  return '#FFB74D';
}

// ── Terrain (DEM) Data · SRTM · Zonal Stats per District ────────────────────
// Source: data/DEM, Slope & Aspect rasters (EPSG:32646) · rasterstats.zonal_stats()
// elevMin/Max/Mean in metres · slopeMean/Max in degrees · aspectDeg = dominant slope-facing direction (0-360, N=0)
// terrainClass: Optimal ≥1000m | Good ≥700m | Marginal ≥400m | Unsuitable <400m
// Aspect is an estimated dominant direction pending full raster zonal-stats — replace with real aspect rasters when available
export const demData = [
  { district: 'East Khasi Hills',         elevMin: 4,   elevMax: 1964, elevMean: 1105, slopeMean: 17.0, slopeMax: 72.9, slopeClass: 'Steep',    terrainClass: 'Optimal',    buckwheatElevSuit: 'High',     aspectDeg: 165, aspect: 'South' },
  { district: 'West Khasi Hills',         elevMin: 60,  elevMax: 1924, elevMean: 880,  slopeMean: 12.9, slopeMax: 71.0, slopeClass: 'Moderate', terrainClass: 'Good',       buckwheatElevSuit: 'High',     aspectDeg: 315, aspect: 'Northwest' },
  { district: 'West Jaintia Hills',       elevMin: 2,   elevMax: 1525, elevMean: 1006, slopeMean: 10.9, slopeMax: 65.6, slopeClass: 'Moderate', terrainClass: 'Optimal',    buckwheatElevSuit: 'High',     aspectDeg: 135, aspect: 'Southeast' },
  { district: 'South West Khasi Hills',   elevMin: 4,   elevMax: 1703, elevMean: 819,  slopeMean: 14.7, slopeMax: 72.8, slopeClass: 'Moderate', terrainClass: 'Good',       buckwheatElevSuit: 'High',     aspectDeg: 180, aspect: 'South' },
  { district: 'Eastern West Khasi Hills', elevMin: 143, elevMax: 1888, elevMean: 1217, slopeMean: 13.3, slopeMax: 66.8, slopeClass: 'Moderate', terrainClass: 'Optimal',    buckwheatElevSuit: 'High',     aspectDeg: 0,   aspect: 'North' },
  { district: 'East Jaintia Hills',       elevMin: 10,  elevMax: 1630, elevMean: 866,  slopeMean: 13.0, slopeMax: 76.1, slopeClass: 'Moderate', terrainClass: 'Good',       buckwheatElevSuit: 'High',     aspectDeg: 90,  aspect: 'East' },
  { district: 'Ri Bhoi',                  elevMin: 58,  elevMax: 1849, elevMean: 607,  slopeMean: 13.7, slopeMax: 62.7, slopeClass: 'Moderate', terrainClass: 'Marginal',   buckwheatElevSuit: 'Medium',   aspectDeg: 0,   aspect: 'North' },
  { district: 'North Garo Hills',         elevMin: 33,  elevMax: 789,  elevMean: 223,  slopeMean: 12.7, slopeMax: 63.1, slopeClass: 'Moderate', terrainClass: 'Unsuitable', buckwheatElevSuit: 'Low',      aspectDeg: 0,   aspect: 'North' },
  { district: 'East Garo Hills',          elevMin: 65,  elevMax: 1418, elevMean: 444,  slopeMean: 11.2, slopeMax: 65.1, slopeClass: 'Moderate', terrainClass: 'Marginal',   buckwheatElevSuit: 'Low',      aspectDeg: 90,  aspect: 'East' },
  { district: 'West Garo Hills',          elevMin: 9,   elevMax: 1379, elevMean: 222,  slopeMean: 9.0,  slopeMax: 63.2, slopeClass: 'Gentle',   terrainClass: 'Unsuitable', buckwheatElevSuit: 'Low',      aspectDeg: 270, aspect: 'West' },
  { district: 'South Garo Hills',         elevMin: 8,   elevMax: 1420, elevMean: 245,  slopeMean: 13.1, slopeMax: 69.1, slopeClass: 'Moderate', terrainClass: 'Unsuitable', buckwheatElevSuit: 'Low',      aspectDeg: 180, aspect: 'South' },
  { district: 'South West Garo Hills',    elevMin: 15,  elevMax: 674,  elevMean: 89,   slopeMean: 8.3,  slopeMax: 51.4, slopeClass: 'Gentle',   terrainClass: 'Unsuitable', buckwheatElevSuit: 'Very Low', aspectDeg: 225, aspect: 'Southwest' },
];

// ── LULC 2025-26 · ESRI 10m Annual Land Cover · Zonal Stats per District ────
// Source: data/LULC25_26 raster (EPSG:32646) · rasterstats.zonal_stats()
// All percentages rounded to 1 dp; otherPct = water + flooded + bare + sparse
export const lulcData = [
  { district: 'East Khasi Hills',         evergreenForestPct: 66.3, shrublandPct: 21.3, builtupPct: 9.0, croplandPct: 2.9,  otherPct: 0.5 },
  { district: 'West Khasi Hills',         evergreenForestPct: 81.2, shrublandPct: 15.8, builtupPct: 2.7, croplandPct: 0.1,  otherPct: 0.2 },
  { district: 'West Jaintia Hills',       evergreenForestPct: 65.7, shrublandPct: 25.6, builtupPct: 7.2, croplandPct: 0.9,  otherPct: 0.6 },
  { district: 'South West Khasi Hills',   evergreenForestPct: 73.6, shrublandPct: 20.7, builtupPct: 4.1, croplandPct: 1.1,  otherPct: 0.5 },
  { district: 'Eastern West Khasi Hills', evergreenForestPct: 67.4, shrublandPct: 26.5, builtupPct: 5.3, croplandPct: 0.6,  otherPct: 0.2 },
  { district: 'East Jaintia Hills',       evergreenForestPct: 68.7, shrublandPct: 27.1, builtupPct: 3.4, croplandPct: 0.4,  otherPct: 0.4 },
  { district: 'Ri Bhoi',                  evergreenForestPct: 85.3, shrublandPct: 8.0,  builtupPct: 4.7, croplandPct: 1.3,  otherPct: 0.7 },
  { district: 'North Garo Hills',         evergreenForestPct: 84.9, shrublandPct: 4.8,  builtupPct: 6.3, croplandPct: 3.6,  otherPct: 0.4 },
  { district: 'East Garo Hills',          evergreenForestPct: 91.8, shrublandPct: 3.8,  builtupPct: 3.3, croplandPct: 0.7,  otherPct: 0.4 },
  { district: 'West Garo Hills',          evergreenForestPct: 85.1, shrublandPct: 3.1,  builtupPct: 4.9, croplandPct: 6.4,  otherPct: 0.5 },
  { district: 'South Garo Hills',         evergreenForestPct: 92.7, shrublandPct: 2.2,  builtupPct: 2.3, croplandPct: 1.9,  otherPct: 0.9 },
  { district: 'South West Garo Hills',    evergreenForestPct: 79.3, shrublandPct: 2.4,  builtupPct: 4.1, croplandPct: 13.7, otherPct: 0.5 },
];
