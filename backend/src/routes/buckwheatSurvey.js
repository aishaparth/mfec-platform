const express = require('express');
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const multer = require('multer');
const { execFile } = require('child_process');
const router = express.Router();
const { requireAuth } = require('../middleware/auth');
const { stampMeta } = require('../data/jsonStore');

const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 20 * 1024 * 1024 },
});

const SURVEY_TYPES = new Set(['main', 'dropout']);
const SCRIPT_PATH = path.join(__dirname, '..', '..', 'scripts', 'buckwheat_parser.py');
const PYTHON_BIN = process.env.PYTHON_BIN || 'python';

// Reuses buckwheat_parser.py — the same module the one-off Day-2 ingestion
// run used — so upload and script-based ingestion never drift apart. The
// uploaded xlsx is processed from a temp file and deleted immediately after
// (unlike geoLayers.js, which retains uploads for re-serving as GeoJSON —
// survey files carry farmer PII, so no extra copy is kept beyond FromKerlang).
router.post('/upload', requireAuth('admin'), upload.single('file'), (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file uploaded' });
  const { surveyType } = req.body || {};
  if (!SURVEY_TYPES.has(surveyType)) {
    return res.status(400).json({ error: `surveyType must be one of: ${[...SURVEY_TYPES].join(', ')}` });
  }

  const tmpPath = path.join(os.tmpdir(), `buckwheat-${surveyType}-${Date.now()}-${crypto.randomBytes(4).toString('hex')}.xlsx`);
  fs.writeFileSync(tmpPath, req.file.buffer);

  const flag = surveyType === 'main' ? '--main' : '--dropout';
  execFile(
    PYTHON_BIN,
    [SCRIPT_PATH, flag, tmpPath, '--json'],
    { env: { ...process.env, PYTHONIOENCODING: 'utf-8' }, maxBuffer: 10 * 1024 * 1024 },
    (err, stdout, stderr) => {
      fs.unlink(tmpPath, () => {});
      if (err) {
        return res.status(422).json({ error: 'Ingestion failed', details: (stderr || err.message || '').slice(0, 2000) });
      }
      let summary;
      try {
        summary = JSON.parse(stdout.trim().split('\n').pop());
      } catch {
        return res.status(500).json({ error: 'Ingestion script returned unparseable output', details: stdout.slice(0, 2000) });
      }
      const updatedAt = new Date().toISOString();
      Object.keys(summary.written || {}).forEach((key) => stampMeta(key, updatedAt));
      res.json({ summary, updatedAt });
    }
  );
});

module.exports = router;
