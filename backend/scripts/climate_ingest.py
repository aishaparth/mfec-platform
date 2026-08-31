"""
Ingests real IMD-sourced rainfall and temperature data from data/Weather_data/
into rainfall_yearly / temperature_yearly, replacing the fabricated
placeholder values.

Rainfall: real daily district-level records (2010-2022, full calendar years)
aggregated to annual totals, for the 7 directly-covered districts. The 5
districts created by later splits of a covered district inherit their
parent's real values (dataQuality: 'inherited').

Temperature: real monthly station records exist for only 2 districts
(East Khasi Hills: Cherrapunjee + Shillong stations; Ri Bhoi: Barapani
station), 2010-2020. The other 10 districts get an elevation lapse-rate
estimate (standard 6.5 C/1000m) anchored to both real stations and each
district's real terrain_stats.elevation_m, averaged across both anchors
(dataQuality: 'lapse-rate-estimate'). Frost-risk days are estimated from
monthly-mean minimum temperature (no daily minimums available) via a
threshold-crossing proxy, documented inline.

Run standalone:
    python backend/scripts/climate_ingest.py [--json]
"""
import json
import sys
from pathlib import Path
from calendar import monthrange

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DATA = Path(__file__).resolve().parents[1] / 'src' / 'data'
DEFAULTS_DIR = BACKEND_DATA / 'defaults'
LIVE_DIR = BACKEND_DATA / 'live'
WEATHER_DIR = ROOT / 'data' / 'Weather_data'

RAINFALL_YEARS = range(2010, 2023)  # full calendar years available in the daily file
TEMPERATURE_YEARS = range(2010, 2021)  # full years available in the monthly station file

# Administrative lineage: which covered district each split-off district's
# real values are inherited from (documented assumption, see plan/report).
PARENT_DISTRICT = {
    'South West Khasi Hills': 'West Khasi Hills',
    'Eastern West Khasi Hills': 'West Khasi Hills',
    'West Jaintia Hills': 'East Jaintia Hills',
    'North Garo Hills': 'East Garo Hills',
    'South West Garo Hills': 'South Garo Hills',
}

LAPSE_RATE_C_PER_M = 0.0065  # standard environmental lapse rate


def load_rainfall_by_district():
    df = pd.read_csv(WEATHER_DIR / 'daily-rainfall-data-district-level.csv')
    df['year'] = df['date'].str[:4].astype(int)
    df = df[df['year'].isin(RAINFALL_YEARS)]
    annual = df.groupby(['district_name', 'year'])['actual'].sum().reset_index()
    out = {}
    for _, row in annual.iterrows():
        out.setdefault(row['district_name'], {})[int(row['year'])] = round(float(row['actual']), 1)
    return out


def load_temperature_by_district():
    df = pd.read_csv(WEATHER_DIR / 'temperature.csv')
    # The source encodes missing months as literal 0.0, not NaN — 0.0C is not
    # a plausible real reading for these stations in most months (confirmed:
    # every non-zero value in the dataset is >= ~4C), so treat it as missing.
    df = df[df['average_temperature'].notna() & (df['average_temperature'] != 0.0)].copy()
    df['year'] = df['date'].str[:4].astype(int)
    df['month'] = df['date'].str[5:7].astype(int)
    df['district_name'] = df['district_name'].str.title().str.replace('Ri-Bhoi', 'Ri Bhoi')
    df = df[df['year'].isin(TEMPERATURE_YEARS)]

    out = {}
    for district in df['district_name'].unique():
        sub = df[df['district_name'] == district]
        out[district] = {}
        for year in sorted(sub['year'].unique()):
            ysub = sub[sub['year'] == year]
            # average across stations (East Khasi Hills has 2) per month/parameter
            monthly_max = ysub[ysub['parameter'] == 'maximum temperature'].groupby('month')['average_temperature'].mean()
            monthly_min = ysub[ysub['parameter'] == 'minimum temperature'].groupby('month')['average_temperature'].mean()
            # Require most of the year present — a handful of real months
            # (e.g. only Jan-Jun) would bias the "annual" mean toward
            # whichever season happened to report, not represent the year.
            if len(monthly_max) < 10 or len(monthly_min) < 10:
                continue
            mean_temp = round(float(((monthly_max.mean() + monthly_min.mean()) / 2)), 1)
            max_temp = round(float(monthly_max.max()), 1)
            min_temp = round(float(monthly_min.min()), 1)
            frost_days = estimate_frost_days(monthly_min, year)
            out[district][int(year)] = {
                'meanTemperature': mean_temp, 'maxTemperature': max_temp,
                'minTemperature': min_temp, 'frostRiskDays': frost_days,
            }
    return out


def estimate_frost_days(monthly_min_series, year):
    """No daily minimums are available, only monthly means. Estimates frost
    days per month as (days in month) * max(0, (THRESHOLD - mean_min) /
    THRESHOLD) for months where the mean minimum is below THRESHOLD=8C — a
    proxy for 'some nights this month likely approached freezing', not an
    exact count. THRESHOLD chosen from the real data: no month's mean
    minimum across either real station drops below ~5C, so a literal 0C
    threshold would always yield zero — this proxy still surfaces relative
    cold-season risk instead of silently reporting no risk anywhere."""
    THRESHOLD = 8.0
    total = 0.0
    for month, mean_min in monthly_min_series.items():
        if mean_min < THRESHOLD:
            days_in_month = monthrange(year, int(month))[1]
            total += days_in_month * max(0.0, (THRESHOLD - mean_min) / THRESHOLD)
    return round(total)


def lapse_rate_estimate(anchors, target_elevation_m, year):
    """Averages the lapse-rate-adjusted prediction from each real anchor
    station for a target district/year. anchors: list of (elevation_m,
    temp_dict) tuples for whichever real districts have data for this year."""
    preds = []
    for elev, temps in anchors:
        if temps is None:
            continue
        delta = LAPSE_RATE_C_PER_M * (target_elevation_m - elev)
        preds.append({
            'meanTemperature': temps['meanTemperature'] - delta,
            'maxTemperature': temps['maxTemperature'] - delta,
            'minTemperature': temps['minTemperature'] - delta,
            'frostRiskDays': temps['frostRiskDays'],  # not elevation-adjustable from monthly means; inherits anchor average
        })
    if not preds:
        return None
    n = len(preds)
    return {
        'meanTemperature': round(sum(p['meanTemperature'] for p in preds) / n, 1),
        'maxTemperature': round(sum(p['maxTemperature'] for p in preds) / n, 1),
        'minTemperature': round(sum(p['minTemperature'] for p in preds) / n, 1),
        'frostRiskDays': round(sum(p['frostRiskDays'] for p in preds) / n),
    }


def rainfall_adequacy(mm):
    # Recalibrated to the real observed range (879-10019mm/year across 12
    # districts, 2010-2022) — Meghalaya's real rainfall is far higher and
    # more variable than the old placeholder's 1780-3200mm range.
    if mm < 2200:
        return 'Deficient'
    if mm < 4400:
        return 'Adequate'
    return 'Abundant'


def frost_risk_level(days):
    if days <= 0:
        return 'None'
    if days <= 5:
        return 'Minimal'
    if days <= 20:
        return 'Low'
    if days <= 45:
        return 'Medium'
    return 'High'


def build_rainfall_yearly(canonical_districts):
    real = load_rainfall_by_district()
    rows = []
    for district in canonical_districts:
        source_district = PARENT_DISTRICT.get(district, district)
        quality = 'inherited' if source_district != district else 'station'
        series = real.get(source_district, {})
        for year, mm in sorted(series.items()):
            rows.append({
                'district': district, 'year': year, 'annualRainfallMm': mm,
                'rainfallAdequacy': rainfall_adequacy(mm), 'dataQuality': quality,
            })
    return rows


def build_temperature_yearly(canonical_districts, elevations):
    real = load_temperature_by_district()
    anchor_districts = list(real.keys())  # 'East Khasi Hills', 'Ri Bhoi'
    all_years = sorted({y for d in real.values() for y in d.keys()})

    rows = []
    for district in canonical_districts:
        if district in real:
            for year, t in sorted(real[district].items()):
                rows.append({
                    'district': district, 'year': year, **t,
                    'frostRiskLevel': frost_risk_level(t['frostRiskDays']),
                    'dataQuality': 'station',
                })
        else:
            target_elev = elevations.get(district)
            if target_elev is None:
                continue
            for year in all_years:
                anchors = [(elevations[a], real[a].get(year)) for a in anchor_districts if a in elevations]
                est = lapse_rate_estimate(anchors, target_elev, year)
                if est is None:
                    continue
                rows.append({
                    'district': district, 'year': year, **est,
                    'frostRiskLevel': frost_risk_level(est['frostRiskDays']),
                    'dataQuality': 'lapse-rate-estimate',
                })
    return rows


def write_dataset(key, data):
    text = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
    (DEFAULTS_DIR / f'{key}.json').write_text(text, encoding='utf-8')
    (LIVE_DIR / f'{key}.json').write_text(text, encoding='utf-8')


def main():
    terrain = json.loads((LIVE_DIR / 'terrain_stats.json').read_text(encoding='utf-8'))
    elevations = {r['district']: r['elevation_m'] for r in terrain if r.get('elevation_m') is not None}
    canonical_districts = [r['district'] for r in terrain]

    rainfall_rows = build_rainfall_yearly(canonical_districts)
    temperature_rows = build_temperature_yearly(canonical_districts, elevations)

    write_dataset('rainfall_yearly', rainfall_rows)
    write_dataset('temperature_yearly', temperature_rows)

    summary = {
        'written': {'rainfall_yearly': len(rainfall_rows), 'temperature_yearly': len(temperature_rows)},
        'rainfall_years': f'{min(RAINFALL_YEARS)}-{max(RAINFALL_YEARS)}',
        'temperature_years': f'{min(TEMPERATURE_YEARS)}-{max(TEMPERATURE_YEARS)}',
        'rainfall_station_districts': 7,
        'rainfall_inherited_districts': len(PARENT_DISTRICT),
        'temperature_station_districts': 2,
        'temperature_lapse_rate_districts': len(canonical_districts) - 2,
    }
    return summary


if __name__ == '__main__':
    summary = main()
    if '--json' in sys.argv:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    sys.exit(0)
