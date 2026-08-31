// Threshold bands calibrated to reproduce the existing seed data in
// defaults/{ndvi,ndwi,rainfall,temperature}_yearly.json — not a scientific
// standard, just a consistent rule so admin-entered raw values get a
// matching computed label instead of a manually typed one.

function ndviClass(ndvi) {
  if (ndvi >= 0.70) return 'Very High';
  if (ndvi >= 0.60) return 'High';
  if (ndvi >= 0.48) return 'Medium';
  return 'Low';
}

function healthStatus(ndvi) {
  if (ndvi >= 0.70) return 'Excellent';
  if (ndvi >= 0.60) return 'Good';
  if (ndvi >= 0.48) return 'Fair';
  return 'Poor';
}

// Calibrated to the real class-weighted NDWI index range across Meghalaya's
// 12 districts (~ -0.05 to -0.22 — see compute_zonal_stats.py), not the old
// placeholder's positive 0.07-0.30 range. NDWI.tif is a classified raster,
// so this weighted value is itself a derived proxy, not a literal band read.
function moistureStress(ndwi) {
  if (ndwi >= -0.09) return 'None';
  if (ndwi >= -0.14) return 'Low';
  if (ndwi >= -0.19) return 'Medium';
  return 'High';
}

// Calibrated to real IMD district-level rainfall, 2010-2022 (879-10019mm/yr
// observed) — see backend/scripts/climate_ingest.py rainfall_adequacy(),
// which this must stay in sync with. Meghalaya's real rainfall range is far
// higher/more variable than the old placeholder's 1780-3200mm.
function rainfallAdequacy(mm) {
  if (mm >= 4400) return 'Abundant';
  if (mm >= 2200) return 'Adequate';
  return 'Deficient';
}

// Calibrated to the real estimated frostRiskDays range, 2010-2019 (5-35 days
// observed) — see backend/scripts/climate_ingest.py frost_risk_level(),
// which this must stay in sync with.
function frostRiskLevel(days) {
  if (days <= 0) return 'None';
  if (days <= 5) return 'Minimal';
  if (days <= 20) return 'Low';
  if (days <= 45) return 'Medium';
  return 'High';
}

const DERIVERS = {
  ndvi_yearly: (row) => {
    if (typeof row.ndvi !== 'number') return row;
    return { ...row, ndviClass: ndviClass(row.ndvi), healthStatus: healthStatus(row.ndvi) };
  },
  ndwi_yearly: (row) => {
    if (typeof row.ndwi !== 'number') return row;
    return { ...row, moistureStress: moistureStress(row.ndwi) };
  },
  rainfall_yearly: (row) => {
    if (typeof row.annualRainfallMm !== 'number') return row;
    return { ...row, rainfallAdequacy: rainfallAdequacy(row.annualRainfallMm) };
  },
  temperature_yearly: (row) => {
    if (typeof row.frostRiskDays !== 'number') return row;
    return { ...row, frostRiskLevel: frostRiskLevel(row.frostRiskDays) };
  },
};

// Applies the matching deriver (if any) to every row of a dataset's array
// body. Datasets with no deriver, or bodies that aren't arrays (e.g.
// scenario_scores' object-of-objects shape), pass through unchanged.
function deriveDataset(key, data) {
  const deriver = DERIVERS[key];
  if (!deriver || !Array.isArray(data)) return data;
  return data.map(deriver);
}

module.exports = { deriveDataset };
