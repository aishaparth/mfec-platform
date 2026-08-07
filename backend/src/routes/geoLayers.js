const express = require('express');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const multer = require('multer');
const router = express.Router();
const { requireAuth } = require('../middleware/auth');
const { liveFile, readJSON, writeJSON, stampMeta } = require('../data/jsonStore');

const KEY = 'geo_layers';
const LAYER_TYPES = new Set(['river', 'lake', 'ndvi', 'ndwi', 'lulc']);
const UPLOADS_DIR = path.join(__dirname, '..', 'data', 'uploads', 'geojson');
fs.mkdirSync(UPLOADS_DIR, { recursive: true });

// Map layer types that also feed a tabular yearly dataset: uploading one of
// these GeoJSON layers extracts these exact feature-property names (fixed
// convention, same as the CSV-upload convention used elsewhere in the admin
// panel) and upserts one row per district into the matching dataset.
const TABULAR_TARGETS = {
  ndvi: {
    key: 'ndvi_yearly',
    required: ['ndvi'],
    fields: ['ndvi', 'ndviClass', 'healthStatus', 'vegetationCoverPct', 'season', 'anomalyFlag', 'prevSeasonNDVI', 'sentinelDate'],
  },
  ndwi: {
    key: 'ndwi_yearly',
    required: ['ndwi'],
    fields: ['ndwi', 'moistureStress'],
  },
  lulc: {
    key: 'lulc_yearly',
    required: [],
    fields: ['evergreenForestPct', 'shrublandPct', 'builtupPct', 'croplandPct', 'otherPct', 'buckwheatCoverHa'],
  },
};

function canonicalDistricts() {
  try { return readJSON(liveFile('suitability')).map(d => d.district); } catch { return []; }
}

function featuresOf(geojson) {
  if (geojson.type === 'FeatureCollection') return Array.isArray(geojson.features) ? geojson.features : [];
  if (geojson.type === 'Feature') return [geojson];
  return [];
}

// Extracts district-keyed rows from the uploaded GeoJSON's feature properties
// and upserts them (by district+year) into the target tabular dataset.
function syncTabularDataset(layerType, geojson, year) {
  const target = TABULAR_TARGETS[layerType];
  if (!target || !Number.isFinite(year)) return null;

  const districts = new Set(canonicalDistricts());
  const rows = readJSON(liveFile(target.key));
  let matched = 0;
  let skipped = 0;

  for (const feature of featuresOf(geojson)) {
    const props = feature.properties || {};
    const district = props.district;
    if (!district || !districts.has(district)) { skipped++; continue; }
    if (target.required.some(f => props[f] === undefined || props[f] === null || props[f] === '')) { skipped++; continue; }

    const row = { district, year };
    for (const f of target.fields) {
      if (props[f] !== undefined) row[f] = props[f];
    }

    const idx = rows.findIndex(r => r.district === district && r.year === year);
    if (idx >= 0) rows[idx] = { ...rows[idx], ...row };
    else rows.push(row);
    matched++;
  }

  writeJSON(liveFile(target.key), rows);
  stampMeta(target.key, new Date().toISOString());
  return { key: target.key, year, matched, skipped };
}

const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 20 * 1024 * 1024 },
});

const GEOJSON_TYPES = new Set([
  'FeatureCollection', 'Feature', 'GeometryCollection',
  'Point', 'MultiPoint', 'LineString', 'MultiLineString', 'Polygon', 'MultiPolygon',
]);

function readManifest() { return readJSON(liveFile(KEY)); }
function writeManifest(list) { writeJSON(liveFile(KEY), list); }

router.get('/', requireAuth(), (req, res) => {
  const { type } = req.query;
  const list = readManifest();
  res.json(type ? list.filter(l => l.type === type) : list);
});

// Public (no auth): rendered via a plain fetch() in the shared useGeoJSON map
// hook, same as every other bundled GeoJSON layer, which also carries no auth.
router.get('/:id/file', (req, res) => {
  const entry = readManifest().find(l => l.id === req.params.id);
  if (!entry) return res.status(404).json({ error: 'Layer not found' });
  const filePath = path.join(UPLOADS_DIR, entry.filename);
  try {
    res.json(readJSON(filePath));
  } catch {
    res.status(404).json({ error: 'Layer file missing' });
  }
});

router.post('/', requireAuth('admin'), upload.single('file'), (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file uploaded' });
  const { type, label, year } = req.body || {};
  if (!LAYER_TYPES.has(type)) return res.status(400).json({ error: `type must be one of: ${[...LAYER_TYPES].join(', ')}` });

  let parsed;
  try {
    parsed = JSON.parse(req.file.buffer.toString('utf8'));
  } catch {
    return res.status(400).json({ error: 'File is not valid JSON' });
  }
  if (!parsed || !GEOJSON_TYPES.has(parsed.type)) {
    return res.status(400).json({ error: 'File does not look like GeoJSON (missing/unrecognized "type")' });
  }

  const id = `${Date.now()}-${crypto.randomBytes(4).toString('hex')}`;
  const filename = `${id}.json`;
  fs.writeFileSync(path.join(UPLOADS_DIR, filename), JSON.stringify(parsed));

  const entry = {
    id,
    type,
    label: (label || '').trim() || req.file.originalname || 'Untitled layer',
    filename,
    uploadedAt: new Date().toISOString(),
    uploadedBy: req.user.username,
    sizeKb: Math.round(req.file.size / 1024),
  };
  const list = readManifest();
  list.push(entry);
  writeManifest(list);
  stampMeta(KEY, entry.uploadedAt);

  const importSummary = syncTabularDataset(type, parsed, parseInt(year, 10));
  res.json({ layers: list, importSummary });
});

router.delete('/:id', requireAuth('admin'), (req, res) => {
  const list = readManifest();
  const entry = list.find(l => l.id === req.params.id);
  if (!entry) return res.status(404).json({ error: 'Layer not found' });
  try { fs.unlinkSync(path.join(UPLOADS_DIR, entry.filename)); } catch {}
  const next = list.filter(l => l.id !== req.params.id);
  writeManifest(next);
  stampMeta(KEY, new Date().toISOString());
  res.json(next);
});

module.exports = router;
