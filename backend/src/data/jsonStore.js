const fs = require('fs');
const path = require('path');

const LIVE_DIR = path.join(__dirname, 'live');
const DEFAULTS_DIR = path.join(__dirname, 'defaults');
const META_FILE = path.join(LIVE_DIR, '_meta.json');

function liveFile(key) { return path.join(LIVE_DIR, `${key}.json`); }
function defaultFile(key) { return path.join(DEFAULTS_DIR, `${key}.json`); }

function readJSON(file) { return JSON.parse(fs.readFileSync(file, 'utf8')); }
function writeJSON(file, data) { fs.writeFileSync(file, JSON.stringify(data, null, 2) + '\n'); }

function readMeta() {
  try { return readJSON(META_FILE); } catch { return { lastUpdated: {} }; }
}
function stampMeta(key, iso) {
  const meta = readMeta();
  if (iso) meta.lastUpdated[key] = iso;
  else delete meta.lastUpdated[key];
  writeJSON(META_FILE, meta);
  return meta;
}

module.exports = { LIVE_DIR, DEFAULTS_DIR, META_FILE, liveFile, defaultFile, readJSON, writeJSON, readMeta, stampMeta };
