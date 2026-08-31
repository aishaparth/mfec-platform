import React, { createContext, useContext, useState, useCallback, useMemo, useEffect } from 'react';
import client from '../api/client';
import { useAuth } from './AuthContext';

const DataContext = createContext(null);

// Context field name -> backend dataset key
const FIELD_TO_KEY = {
  suitabilityData:    'suitability',
  dropoutReasons:      'dropout_reasons',
  returnConditions:    'return_conds',
  yieldBands:          'yield_bands',
  seedSources:         'seed_sources',
  cropSubstitution:    'crop_sub',
  districtStats:       'district_stats',
  blockLevel:          'block_level',
  winemakers:          'winemakers',
  scenarioScores:      'scenario_scores',
  activeFarmers:       'active_farmers',
  dropoutFarmers:      'dropout_farmers',
  groundwaterStations: 'groundwater_stations',
  groundwaterReadings: 'groundwater_readings',
  rainfallYearly:      'rainfall_yearly',
  temperatureYearly:   'temperature_yearly',
  climateOtherYearly:  'climate_other_yearly',
  ndviYearly:          'ndvi_yearly',
  ndwiYearly:          'ndwi_yearly',
  lulcYearly:          'lulc_yearly',
  landOtherYearly:     'land_other_yearly',
  terrainStats:        'terrain_stats',
  blockPriority:       'block_priority',
};

const EMPTY_STATE = {
  suitabilityData: [], dropoutReasons: [], returnConditions: [], yieldBands: [],
  seedSources: [], cropSubstitution: [], districtStats: [], blockLevel: [],
  winemakers: [], scenarioScores: { baseline: {}, ssp126: {}, ssp585: {} },
  activeFarmers: [], dropoutFarmers: [], groundwaterStations: [],
  groundwaterReadings: [], rainfallYearly: [], temperatureYearly: [],
  climateOtherYearly: [], ndviYearly: [], ndwiYearly: [], lulcYearly: [],
  landOtherYearly: [], terrainStats: [], blockPriority: [],
};

export function DataProvider({ children }) {
  const { session } = useAuth();
  const [state, setState] = useState(EMPTY_STATE);
  const [lastUpdated, setLastUpdated] = useState({});
  const [loading, setLoading] = useState(true);

  // isStale lets a caller discard a response that arrives after its effect
  // was cleaned up (e.g. React 18 StrictMode's dev-only double-invoke of
  // effects on mount, or a fast session change mid-request).
  const fetchAll = useCallback((isStale = () => false) => {
    return client.get('/api/datasets').then(res => {
      if (isStale()) return;
      const byField = { ...EMPTY_STATE };
      Object.entries(FIELD_TO_KEY).forEach(([field, key]) => {
        if (res.data.data[key] !== undefined) byField[field] = res.data.data[key];
      });
      setState(byField);
      setLastUpdated(res.data.meta?.lastUpdated || {});
    });
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (!session?.token) {
      setState(EMPTY_STATE);
      setLastUpdated({});
      setLoading(false);
      return undefined;
    }
    setLoading(true);
    fetchAll(() => cancelled).catch(() => {}).finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [session?.token, fetchAll]);

  // Re-fetches all datasets — needed after a side-channel write that bypasses
  // update()/reset(), e.g. an NDVI/NDWI/LULC GeoJSON upload syncing its
  // matching tabular dataset on the backend.
  const refreshDatasets = useCallback(() => fetchAll().catch(() => {}), [fetchAll]);

  const update = useCallback(async (field, data) => {
    const key = FIELD_TO_KEY[field];
    const res = await client.put(`/api/datasets/${key}`, data);
    setState(prev => ({ ...prev, [field]: res.data.data }));
    setLastUpdated(prev => ({ ...prev, [key]: res.data.updatedAt }));
  }, []);

  const reset = useCallback(async (field) => {
    const key = FIELD_TO_KEY[field];
    const res = await client.post(`/api/datasets/${key}/reset`);
    setState(prev => ({ ...prev, [field]: res.data.data }));
    setLastUpdated(prev => { const next = { ...prev }; delete next[key]; return next; });
  }, []);

  const { districtStats, dropoutReasons, returnConditions, activeFarmers } = state;

  // Derived: programme totals from districtStats (reactive)
  const PROGRAMME_TOTALS = useMemo(() => {
    const ds = Array.isArray(districtStats) ? districtStats : [];
    const dr = Array.isArray(dropoutReasons) ? dropoutReasons : [];
    const rc = Array.isArray(returnConditions) ? returnConditions : [];
    const active   = ds.reduce((s, d) => s + (d.activeFarmers || 0), 0);
    const dropout  = ds.reduce((s, d) => s + (d.dropoutFarmers || 0), 0);
    const revival  = ds.reduce((s, d) => s + (d.revivalWilling || 0), 0);
    const total    = active + dropout;
    const noGuidance = dr.find(r => r.reason?.toLowerCase().includes('guidance'))?.count || 141;
    const procSupport = rc.find(r => r.condition?.toLowerCase().includes('processing'))?.count || 151;
    return {
      totalRespondents: total,
      activeFarmers: active,
      dropoutFarmers: dropout,
      dropoutRate: total > 0 ? +((dropout / total) * 100).toFixed(1) : 76.6,
      revivalWilling: revival,
      revivalRate: dropout > 0 ? +((revival / dropout) * 100).toFixed(1) : 85.0,
      medianHarvest_kg: 12,
      noGuidanceCount: noGuidance,
      processingSupport: procSupport,
      surveyYear: '2021–2023',
      dataSource: 'KoboToolbox field survey',
      reportVersion: 'v9.0 · 22 Jun 2026',
    };
  }, [districtStats, dropoutReasons, returnConditions]);

  // Derived: harvest/productivity summary from activeFarmers' real yield_kg
  // values (reactive — recomputes whenever admin edits/re-ingests survey data).
  const PRODUCTIVITY_SUMMARY = useMemo(() => {
    const af = Array.isArray(activeFarmers) ? activeFarmers : [];
    const yields = af.map(f => f.yield_kg).filter(y => typeof y === 'number');
    const mean = (arr) => arr.length ? arr.reduce((s, v) => s + v, 0) / arr.length : 0;
    const median = (arr) => {
      if (!arr.length) return 0;
      const sorted = [...arr].sort((a, b) => a - b);
      const mid = Math.floor(sorted.length / 2);
      return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
    };
    const viableThreshold_kg = 30; // policy threshold, not derived from survey data
    const aboveViable = yields.filter(y => y >= viableThreshold_kg);
    const improvedSeed = af.filter(f => f.seedSource === 'Government agencies' || f.seedSource === 'NGO / MFEC / Project support')
      .map(f => f.yield_kg).filter(y => typeof y === 'number');
    const ownSeed = af.filter(f => f.seedSource === 'Own saved seed')
      .map(f => f.yield_kg).filter(y => typeof y === 'number');
    return {
      medianYield_kg: Math.round(median(yields)),
      meanYield_kg: +mean(yields).toFixed(1),
      viableThreshold_kg,
      farmersAboveViable: aboveViable.length,
      pctAboveViable: yields.length ? +((aboveViable.length / yields.length) * 100).toFixed(1) : 0,
      improvedSeedYield_kg: improvedSeed.length ? Math.round(mean(improvedSeed)) : null,
      ownSeedYield_kg: ownSeed.length ? Math.round(mean(ownSeed)) : null,
      sampleSize: yields.length,
    };
  }, [activeFarmers]);

  // Derived: which conditions revival-ready dropout farmers most need, from
  // the real return_conds dataset (reactive).
  const REVIVAL_INSIGHT = useMemo(() => {
    const rc = Array.isArray(returnConditions) ? [...returnConditions] : [];
    rc.sort((a, b) => (b.count || 0) - (a.count || 0));
    const topThree = rc.slice(0, 3).map(r => r.condition);
    const top = rc[0];
    return {
      topThree,
      revivalWilling: PROGRAMME_TOTALS.revivalWilling,
      topConditionPct: top?.pct ?? 0,
      message: top
        ? `${top.pct}% of revival-ready farmers cite "${top.condition}" as a condition to return — this should be the first intervention.`
        : 'No return-conditions data available yet.',
    };
  }, [returnConditions, PROGRAMME_TOTALS]);

  const ctx = {
    ...state,
    PROGRAMME_TOTALS,
    PRODUCTIVITY_SUMMARY,
    REVIVAL_INSIGHT,
    lastUpdated,
    loading,
    refreshDatasets,

    setSuitabilityData:  (d) => update('suitabilityData', d),
    setDropoutReasons:   (d) => update('dropoutReasons', d),
    setReturnConditions: (d) => update('returnConditions', d),
    setYieldBands:       (d) => update('yieldBands', d),
    setSeedSources:      (d) => update('seedSources', d),
    setCropSubstitution: (d) => update('cropSubstitution', d),
    setDistrictStats:    (d) => update('districtStats', d),
    setBlockLevel:       (d) => update('blockLevel', d),
    setWinemakers:       (d) => update('winemakers', d),
    setScenarioScores:   (d) => update('scenarioScores', d),
    setActiveFarmers:    (d) => update('activeFarmers', d),
    setDropoutFarmers:   (d) => update('dropoutFarmers', d),
    setGroundwaterStations: (d) => update('groundwaterStations', d),
    setGroundwaterReadings: (d) => update('groundwaterReadings', d),
    setRainfallYearly:      (d) => update('rainfallYearly', d),
    setTemperatureYearly:   (d) => update('temperatureYearly', d),
    setClimateOtherYearly:  (d) => update('climateOtherYearly', d),
    setNdviYearly:          (d) => update('ndviYearly', d),
    setNdwiYearly:          (d) => update('ndwiYearly', d),
    setLulcYearly:          (d) => update('lulcYearly', d),
    setLandOtherYearly:     (d) => update('landOtherYearly', d),
    setTerrainStats:        (d) => update('terrainStats', d),
    setBlockPriority:       (d) => update('blockPriority', d),

    resetSuitabilityData:  () => reset('suitabilityData'),
    resetDropoutReasons:   () => reset('dropoutReasons'),
    resetReturnConditions: () => reset('returnConditions'),
    resetYieldBands:       () => reset('yieldBands'),
    resetSeedSources:      () => reset('seedSources'),
    resetCropSubstitution: () => reset('cropSubstitution'),
    resetDistrictStats:    () => reset('districtStats'),
    resetBlockLevel:       () => reset('blockLevel'),
    resetWinemakers:       () => reset('winemakers'),
    resetScenarioScores:   () => reset('scenarioScores'),
    resetActiveFarmers:    () => reset('activeFarmers'),
    resetDropoutFarmers:   () => reset('dropoutFarmers'),
    resetGroundwaterStations: () => reset('groundwaterStations'),
    resetGroundwaterReadings: () => reset('groundwaterReadings'),
    resetRainfallYearly:      () => reset('rainfallYearly'),
    resetTemperatureYearly:   () => reset('temperatureYearly'),
    resetClimateOtherYearly:  () => reset('climateOtherYearly'),
    resetNdviYearly:          () => reset('ndviYearly'),
    resetNdwiYearly:          () => reset('ndwiYearly'),
    resetLulcYearly:          () => reset('lulcYearly'),
    resetLandOtherYearly:     () => reset('landOtherYearly'),
    resetTerrainStats:        () => reset('terrainStats'),
    resetBlockPriority:       () => reset('blockPriority'),
  };

  return <DataContext.Provider value={ctx}>{children}</DataContext.Provider>;
}

export function useData() {
  return useContext(DataContext);
}

// Yearly-history helpers — every "yearly" dataset is a flat array of
// { district, year, ...fields }; public pages want "the current value",
// which is just the highest-year row for that district.
export function latestByDistrict(rows, district) {
  const matches = (Array.isArray(rows) ? rows : []).filter(r => r.district === district);
  if (!matches.length) return null;
  return matches.reduce((a, b) => (b.year > a.year ? b : a));
}

export function latestYearRows(rows) {
  const byDistrict = {};
  (Array.isArray(rows) ? rows : []).forEach(r => {
    if (!byDistrict[r.district] || r.year > byDistrict[r.district].year) byDistrict[r.district] = r;
  });
  return Object.values(byDistrict);
}

// CSV helpers exported for AdminDashboard
export function parseCSV(text) {
  const lines = text.trim().split('\n').filter(l => l.trim());
  if (lines.length < 2) return [];
  const headers = lines[0].split(',').map(h => h.trim().replace(/^"|"$/g, ''));
  return lines.slice(1).map(line => {
    const vals = [];
    let cur = '', inQ = false;
    for (const ch of line) {
      if (ch === '"') { inQ = !inQ; continue; }
      if (ch === ',' && !inQ) { vals.push(cur); cur = ''; continue; }
      cur += ch;
    }
    vals.push(cur);
    const obj = {};
    headers.forEach((h, i) => {
      const v = (vals[i] || '').trim();
      if (v === '') { obj[h] = v; return; }
      if (v === 'true')  { obj[h] = true;  return; }
      if (v === 'false') { obj[h] = false; return; }
      const n = Number(v);
      obj[h] = isNaN(n) ? v : n;
    });
    return obj;
  });
}

export function toCSV(data) {
  if (!data || !data.length) return '';
  const keys = Object.keys(data[0]);
  const esc  = v => { const s = String(v ?? ''); return s.includes(',') || s.includes('"') ? `"${s.replace(/"/g, '""')}"` : s; };
  return [keys.join(','), ...data.map(r => keys.map(k => esc(r[k])).join(','))].join('\n');
}
