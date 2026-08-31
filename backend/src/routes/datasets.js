const express = require('express');
const path = require('path');
const { execFile } = require('child_process');
const router = express.Router();
const { requireAuth } = require('../middleware/auth');
const { KEYS } = require('../data/datasetsRegistry');
const { liveFile, defaultFile, readJSON, writeJSON, readMeta, stampMeta } = require('../data/jsonStore');
const { deriveDataset } = require('../data/derive');

const PYTHON_BIN = process.env.PYTHON_BIN || 'python';
const SCRIPTS_DIR = path.join(__dirname, '..', '..', 'scripts');

// Datasets that can be recomputed from source rasters/models rather than
// hand-edited. Each script writes its own defaults/live JSON and prints a
// {"written": {key: rowCount, ...}} summary to stdout with --json.
const RECOMPUTE_SCRIPTS = {
  terrain_stats: { script: 'compute_zonal_stats.py', args: [] },
  suitability: { script: 'suitability_model.py', args: [] },
  // Virtual key — climate_ingest.py writes both rainfall_yearly and
  // temperature_yearly in one run, so it isn't tied to a single dataset key.
  climate_data: { script: 'climate_ingest.py', args: [] },
};

const RASTERS_DIR = path.join(__dirname, '..', 'data', 'uploads', 'rasters');
const RASTER_FILES = { buckwheat: 'suitability_buckwheat.tif' };

router.get('/', requireAuth(), (req, res) => {
  const data = {};
  for (const key of KEYS) data[key] = readJSON(liveFile(key));
  res.json({ data, meta: readMeta() });
});

router.put('/:key', requireAuth('admin'), (req, res) => {
  const { key } = req.params;
  if (!KEYS.includes(key)) return res.status(404).json({ error: 'Unknown dataset' });
  const data = deriveDataset(key, req.body);
  writeJSON(liveFile(key), data);
  const updatedAt = new Date().toISOString();
  stampMeta(key, updatedAt);
  res.json({ data, updatedAt });
});

router.post('/:key/reset', requireAuth('admin'), (req, res) => {
  const { key } = req.params;
  if (!KEYS.includes(key)) return res.status(404).json({ error: 'Unknown dataset' });
  const data = readJSON(defaultFile(key));
  writeJSON(liveFile(key), data);
  stampMeta(key, null);
  res.json({ data });
});

router.post('/:key/recompute', requireAuth('admin'), (req, res) => {
  const { key } = req.params;
  const job = RECOMPUTE_SCRIPTS[key];
  if (!job) return res.status(404).json({ error: `No recompute job registered for "${key}"` });

  const scriptPath = path.join(SCRIPTS_DIR, job.script);
  execFile(
    PYTHON_BIN,
    [scriptPath, ...job.args, '--json'],
    { env: { ...process.env, PYTHONIOENCODING: 'utf-8' }, maxBuffer: 10 * 1024 * 1024, timeout: 5 * 60 * 1000 },
    (err, stdout, stderr) => {
      if (err) {
        return res.status(422).json({ error: 'Recompute failed', details: (stderr || err.message || '').slice(0, 4000) });
      }
      let summary;
      try {
        summary = JSON.parse(stdout.trim().split('\n').pop());
      } catch {
        return res.status(500).json({ error: 'Recompute script returned unparseable output', details: stdout.slice(0, 2000) });
      }
      const updatedAt = new Date().toISOString();
      Object.keys(summary.written || {}).forEach((k) => stampMeta(k, updatedAt));
      res.json({ summary, updatedAt });
    }
  );
});

// Public (no auth) — same precedent as GET /api/geo-layers/:id/file, serves
// the raw predicted-suitability GeoTIFF for download/GIS use. Not yet
// rendered as an in-browser map overlay (would need a raster-tile viewer
// library on the frontend — out of scope for this pass; see plan).
router.get('/suitability-raster/:crop', (req, res) => {
  const filename = RASTER_FILES[req.params.crop];
  if (!filename) return res.status(404).json({ error: 'No raster available for this crop' });
  res.sendFile(path.join(RASTERS_DIR, filename), (err) => {
    if (err && !res.headersSent) res.status(404).json({ error: 'Raster file not found — run a recompute first' });
  });
});

module.exports = router;
