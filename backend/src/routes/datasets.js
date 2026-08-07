const express = require('express');
const router = express.Router();
const { requireAuth } = require('../middleware/auth');
const { KEYS } = require('../data/datasetsRegistry');
const { liveFile, defaultFile, readJSON, writeJSON, readMeta, stampMeta } = require('../data/jsonStore');

router.get('/', requireAuth(), (req, res) => {
  const data = {};
  for (const key of KEYS) data[key] = readJSON(liveFile(key));
  res.json({ data, meta: readMeta() });
});

router.put('/:key', requireAuth('admin'), (req, res) => {
  const { key } = req.params;
  if (!KEYS.includes(key)) return res.status(404).json({ error: 'Unknown dataset' });
  writeJSON(liveFile(key), req.body);
  const updatedAt = new Date().toISOString();
  stampMeta(key, updatedAt);
  res.json({ data: req.body, updatedAt });
});

router.post('/:key/reset', requireAuth('admin'), (req, res) => {
  const { key } = req.params;
  if (!KEYS.includes(key)) return res.status(404).json({ error: 'Unknown dataset' });
  const data = readJSON(defaultFile(key));
  writeJSON(liveFile(key), data);
  stampMeta(key, null);
  res.json({ data });
});

module.exports = router;
