"""
Parses the real buckwheat survey source files (FromKerlang/) into the JSON
shapes already used by the app's dataset registry, replacing the synthetic
placeholder data. Run standalone (one-off ingestion):

    python backend/scripts/buckwheat_parser.py

Writes to backend/src/data/defaults/*.json and mirrors to
backend/src/data/live/*.json for: active_farmers, dropout_farmers,
district_stats, dropout_reasons, return_conds, yield_bands, seed_sources,
block_level. Prints a summary for manual review before trusting the output.

Also importable as a module (parse_main_survey / parse_dropout_survey /
build_datasets) so the Day-3 admin upload endpoint can reuse the same
parsing logic instead of duplicating it.
"""
import json
import re
import statistics
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DATA = Path(__file__).resolve().parents[1] / 'src' / 'data'
DEFAULTS_DIR = BACKEND_DATA / 'defaults'
LIVE_DIR = BACKEND_DATA / 'live'

MAIN_SURVEY_FILE = ROOT / 'FromKerlang' / 'Buckwheat_Quantitative_Survey_-_all_versions_-_labels_-_2026-05-17-09-58-41.xlsx'
DROPOUT_SURVEY_FILE = ROOT / 'FromKerlang' / 'Add-on_Survey_Module_For_Buckwheat_Dropouts_-_all_versions_-_labels_-_2026-05-17-09-59-49.xlsx'

CANONICAL_DISTRICTS = [
    'East Khasi Hills', 'West Khasi Hills', 'West Jaintia Hills', 'South West Khasi Hills',
    'Eastern West Khasi Hills', 'East Jaintia Hills', 'Ri Bhoi', 'North Garo Hills',
    'East Garo Hills', 'West Garo Hills', 'South Garo Hills', 'South West Garo Hills',
]

# Maps lowercased/trimmed raw survey values to a canonical district name.
# Built from the actual distinct values observed in both source files.
DISTRICT_ALIASES = {d.lower(): d for d in CANONICAL_DISTRICTS}
DISTRICT_ALIASES.update({
    'west khasi hills': 'West Khasi Hills',
    'west khasi hills ': 'West Khasi Hills',
    'east khasi hills': 'East Khasi Hills',
    'east khasi hills ': 'East Khasi Hills',
    'west jaintia hills': 'West Jaintia Hills',
    'west jaintia hills ': 'West Jaintia Hills',
    'east jaintia hills': 'East Jaintia Hills',
    'eastern west khasi hills': 'Eastern West Khasi Hills',
    'south west khasi hills': 'South West Khasi Hills',
    'ri bhoi': 'Ri Bhoi',
})


def normalize_district(raw):
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    key = str(raw).strip().lower()
    return DISTRICT_ALIASES.get(key)


def parse_band_number(text, default=None):
    """'Less than 500 kg' -> 250, '500-1,000 kg' -> 750, 'More than 40 per kg' -> 1.25x lower bound."""
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return default
    s = str(text).replace(',', '').replace('₹', '')
    nums = [float(n) for n in re.findall(r'\d+(?:\.\d+)?', s)]
    if not nums:
        return default
    low = s.lower()
    if 'less than' in low or 'below' in low:
        return nums[0] / 2
    if 'more than' in low or 'above' in low:
        return nums[0] * 1.25
    if len(nums) >= 2:
        return (nums[0] + nums[1]) / 2
    return nums[0]


def parse_area_ha(text):
    acres = parse_band_number(text)
    return round(acres * 0.404686, 3) if acres is not None else None


def first_true_column(row, columns):
    """Given a list of (label, exploded_boolean_column_name) pairs, return the
    label of the first one that's truthy for this row, else None."""
    for label, col in columns:
        if col in row and bool(row[col]) and not pd.isna(row[col]):
            return label
    return None


SEED_SOURCE_COLS = [
    ('Own saved seed', 'What is your main source of buckwheat seed? (tick all that apply)/Own saved seed'),
    ('Other farmers', 'What is your main source of buckwheat seed? (tick all that apply)/Other farmers'),
    ('Farmer groups / SHGs', 'What is your main source of buckwheat seed? (tick all that apply)/Farmer groups / SHGs'),
    ('Government agencies', 'What is your main source of buckwheat seed? (tick all that apply)/Government agencies (KVK/ATMA/DAO)'),
    ('NGO / MFEC / Project support', 'What is your main source of buckwheat seed? (tick all that apply)/NGO / MFEC / Project support'),
    ('Purchased from market', 'What is your main source of buckwheat seed? (tick all that apply)/Purchased from market'),
]

DROPOUT_REASON_PREFIX = '3.1 What were the main reasons you stopped cultivating buckwheat? (Tick all that apply)/'
RETURN_CONDITION_PREFIX = '5.2 If Yes/Maybe: Under what conditions would you return? (Tick all that apply)/'

REASON_CATEGORY_KEYWORDS = {
    'market': ['price', 'buyer', 'market'],
    'support': ['guidance', 'guidance', 'technical', 'labour'],
    'climate': ['climate', 'weather', 'pest', 'disease', 'wildlife'],
    'inputs': ['seed'],
    'land': ['land', 'irrigation', 'water'],
    'substitution': ['alternative'],
}


def classify_reason(reason_label):
    low = reason_label.lower()
    for category, keywords in REASON_CATEGORY_KEYWORDS.items():
        if any(kw in low for kw in keywords):
            return category
    return 'other'


PALETTE = ['#DC2626', '#D97706', '#F59E0B', '#7C3AED', '#0891B2', '#059669', '#BE185D', '#92400E', '#4E342E', '#37474F']


def parse_main_survey(path=MAIN_SURVEY_FILE):
    xl = pd.ExcelFile(path)
    sheet = [s for s in xl.sheet_names if 'quantitative survey' in s.lower()][-1]
    df = pd.read_excel(xl, sheet)

    active_farmers = []
    unmatched_districts = {}
    seed_source_counts = {}

    for i, row in df.iterrows():
        district = normalize_district(row.get('District'))
        if district is None:
            raw = str(row.get('District'))
            unmatched_districts[raw] = unmatched_districts.get(raw, 0) + 1
            continue

        lat = row.get('_GPS location of buckwheat cultivation site (capture at field, if feasible)_latitude')
        lon = row.get('_GPS location of buckwheat cultivation site (capture at field, if feasible)_longitude')
        area_ha = parse_area_ha(row.get('Area under buckwheat cultivation'))
        yield_kg = parse_band_number(row.get('What is the average yield you received per season?'))
        seed_source = first_true_column(row, SEED_SOURCE_COLS) or 'Unknown'
        seed_source_counts[seed_source] = seed_source_counts.get(seed_source, 0) + 1
        has_guidance = str(row.get('Have you received any training on buckwheat farming technologies?')).strip().lower() == 'yes'
        sells_mfec = str(row.get('Do you sell buckwheat to MFEC?')).strip().lower() == 'yes'
        price = parse_band_number(row.get('If yes, at what price do you sell to MFEC?')) if sells_mfec else None
        if price is None:
            price = parse_band_number(row.get('At what price do you sell your harvest (non-MFEC)?'))

        active_farmers.append({
            'id': f'AF-{len(active_farmers) + 1:03d}',
            'district': district,
            'block': str(row.get('Block')).strip() if pd.notna(row.get('Block')) else None,
            'lat': round(float(lat), 6) if pd.notna(lat) else None,
            'lon': round(float(lon), 6) if pd.notna(lon) else None,
            'area_ha': area_ha,
            'yield_kg': round(yield_kg) if yield_kg is not None else None,
            'seedSource': seed_source,
            'hasGuidance': has_guidance,
            'sellsTo': 'MFEC' if sells_mfec else 'Market',
            'pricePerKg': round(price) if price is not None else None,
        })

    total = len(df)
    seed_sources = [
        {
            'source': label,
            'farmersPct': round(count / total * 100, 1),
            'color': PALETTE[i % len(PALETTE)],
            'risk': 'high' if label == 'Own saved seed' else ('low' if 'MFEC' in label or 'Government' in label else 'medium'),
            'riskNote': 'Derived from Buckwheat Quantitative Survey (real farmer responses).',
        }
        for i, (label, count) in enumerate(sorted(seed_source_counts.items(), key=lambda kv: -kv[1]))
    ]

    yield_band_counts = df['What is the average yield you received per season?'].dropna().value_counts()
    yield_bands = [
        {
            'band': str(band),
            'farmers': int(count),
            'pct': round(count / total * 100, 1),
            'label': str(band),
            'color': PALETTE[i % len(PALETTE)],
        }
        for i, (band, count) in enumerate(yield_band_counts.items())
    ]

    return {
        'active_farmers': active_farmers,
        'seed_sources': seed_sources,
        'yield_bands': yield_bands,
        'unmatched_districts': unmatched_districts,
        'total_rows': total,
    }


def parse_dropout_survey(path=DROPOUT_SURVEY_FILE, district_centroids=None):
    xl = pd.ExcelFile(path)
    sheet = [s for s in xl.sheet_names if 'add-on survey module' in s.lower()][-1]
    df = pd.read_excel(xl, sheet)

    dropout_farmers = []
    unmatched_districts = {}
    reason_cols = [c for c in df.columns if c.startswith(DROPOUT_REASON_PREFIX)]
    return_cols = [c for c in df.columns if c.startswith(RETURN_CONDITION_PREFIX)]
    reason_counts = {}
    return_counts = {}

    jitter_seed = 0
    for i, row in df.iterrows():
        district = normalize_district(row.get('District'))
        if district is None:
            raw = str(row.get('District'))
            unmatched_districts[raw] = unmatched_districts.get(raw, 0) + 1
            continue

        for c in reason_cols:
            if bool(row.get(c)) and not pd.isna(row.get(c)):
                label = c[len(DROPOUT_REASON_PREFIX):]
                reason_counts[label] = reason_counts.get(label, 0) + 1
        for c in return_cols:
            if bool(row.get(c)) and not pd.isna(row.get(c)):
                label = c[len(RETURN_CONDITION_PREFIX):]
                return_counts[label] = return_counts.get(label, 0) + 1

        stop_when = str(row.get('1.1 When did you stop cultivating buckwheat?', ''))
        year_match = re.search(r'(20\d{2})', stop_when)
        dropout_year = int(year_match.group(1)) if year_match else None

        would_return = str(row.get('5.1 Would you consider cultivating buckwheat again?', '')).strip().lower()
        revival_willing = would_return in ('yes', 'maybe')

        centroid = (district_centroids or {}).get(district, (None, None))
        jitter_seed += 1
        jitter = ((jitter_seed % 7) - 3) * 0.01
        lat = round(centroid[0] + jitter, 6) if centroid[0] is not None else None
        lon = round(centroid[1] - jitter, 6) if centroid[1] is not None else None

        dropout_farmers.append({
            'id': f'DF-{len(dropout_farmers) + 1:03d}',
            'district': district,
            'block': str(row.get('5. Block:')).strip() if pd.notna(row.get('5. Block:')) else None,
            'lat': lat,
            'lon': lon,
            'dropoutYear': dropout_year,
            'primaryReason': row.get('3.2 Among the above, what was the SINGLE biggest reason?') if pd.notna(row.get('3.2 Among the above, what was the SINGLE biggest reason?')) else None,
            'revivalWilling': revival_willing,
            'lastYield_kg': None,  # no corresponding question in this survey
        })

    total = len(df)
    dropout_reasons = [
        {
            'reason': label,
            'count': int(count),
            'pct': round(count / total * 100, 1),
            'category': classify_reason(label),
            'color': PALETTE[i % len(PALETTE)],
            'actionable': True,
            'action': f'Address: {label}',
        }
        for i, (label, count) in enumerate(sorted(reason_counts.items(), key=lambda kv: -kv[1]))
    ]
    return_conds = [
        {
            'condition': label,
            'count': int(count),
            'pct': round(count / total * 100, 1),
            'color': PALETTE[i % len(PALETTE)],
            'priority': 1 if i < 3 else (2 if i < 6 else 3),
        }
        for i, (label, count) in enumerate(sorted(return_counts.items(), key=lambda kv: -kv[1]))
    ]

    return {
        'dropout_farmers': dropout_farmers,
        'dropout_reasons': dropout_reasons,
        'return_conds': return_conds,
        'unmatched_districts': unmatched_districts,
        'total_rows': total,
    }


def compute_district_centroids():
    import geopandas as gpd
    gdf = gpd.read_file(str(ROOT / 'frontend' / 'public' / 'geojson' / 'districts.json'))
    name_col = 'district' if 'district' in gdf.columns else 'name'
    centroids = {}
    for _, row in gdf.iterrows():
        c = row.geometry.centroid
        centroids[row[name_col]] = (c.y, c.x)
    return centroids


def build_district_stats(main_result, dropout_result):
    active_by_district = {}
    for f in main_result['active_farmers']:
        active_by_district.setdefault(f['district'], []).append(f)
    dropout_by_district = {}
    for f in dropout_result['dropout_farmers']:
        dropout_by_district.setdefault(f['district'], []).append(f)

    rows = []
    for district in CANONICAL_DISTRICTS:
        active = active_by_district.get(district, [])
        dropout = dropout_by_district.get(district, [])
        yields = [f['yield_kg'] for f in active if f['yield_kg'] is not None]
        areas = [f['area_ha'] for f in active if f['area_ha'] is not None]
        reasons = [f['primaryReason'] for f in dropout if f['primaryReason']]
        top_reason = max(set(reasons), key=reasons.count) if reasons else None
        rows.append({
            'district': district,
            'activeFarmers': len(active),
            'dropoutFarmers': len(dropout),
            'totalFarmers': len(active) + len(dropout),
            'revivalWilling': sum(1 for f in dropout if f['revivalWilling']),
            'medianYield_kg': round(statistics.median(yields)) if yields else 0,
            'avgArea_ha': round(sum(areas) / len(areas), 2) if areas else 0,
            'primaryDropoutReason': top_reason,
            'interventionPriority': None,  # filled below
        })

    # Priority tier by dropout-farmer count, terciled across the 12 districts.
    ranked = sorted(rows, key=lambda r: -r['dropoutFarmers'])
    for idx, r in enumerate(ranked):
        r['interventionPriority'] = 1 if idx < 4 else (2 if idx < 8 else 3)

    return rows


def build_block_level(main_result, dropout_result):
    counts = {}
    for f in main_result['active_farmers']:
        if not f['block']:
            continue
        key = (f['block'], f['district'])
        counts.setdefault(key, {'activeFarmers': 0, 'dropoutFarmers': 0})
        counts[key]['activeFarmers'] += 1
    for f in dropout_result['dropout_farmers']:
        if not f['block']:
            continue
        key = (f['block'], f['district'])
        counts.setdefault(key, {'activeFarmers': 0, 'dropoutFarmers': 0})
        counts[key]['dropoutFarmers'] += 1

    return [
        {'block': block, 'district': district, 'activeFarmers': c['activeFarmers'], 'dropoutFarmers': c['dropoutFarmers'], 'bricHub': None}
        for (block, district), c in sorted(counts.items(), key=lambda kv: (-kv[1]['activeFarmers'] - kv[1]['dropoutFarmers']))
    ]


def read_live(key, default):
    try:
        return json.loads((LIVE_DIR / f'{key}.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        return default


def build_datasets(main_path=None, dropout_path=None):
    """Either path may be omitted (e.g. an admin upload only replaces one
    survey at a time) — the omitted side's data is reloaded from the current
    live/*.json instead of re-parsed. district_stats and block_level always
    recompute since they combine both sides."""
    summary = {}

    if main_path:
        main_result = parse_main_survey(main_path)
        active_farmers = main_result['active_farmers']
        seed_sources = main_result['seed_sources']
        yield_bands = main_result['yield_bands']
        summary['main_total_rows'] = main_result['total_rows']
        summary['main_matched'] = len(active_farmers)
        summary['main_unmatched_districts'] = main_result['unmatched_districts']
    else:
        active_farmers = read_live('active_farmers', [])
        seed_sources = read_live('seed_sources', [])
        yield_bands = read_live('yield_bands', [])

    if dropout_path:
        centroids = compute_district_centroids()
        dropout_result = parse_dropout_survey(dropout_path, district_centroids=centroids)
        dropout_farmers = dropout_result['dropout_farmers']
        dropout_reasons = dropout_result['dropout_reasons']
        return_conds = dropout_result['return_conds']
        summary['dropout_total_rows'] = dropout_result['total_rows']
        summary['dropout_matched'] = len(dropout_farmers)
        summary['dropout_unmatched_districts'] = dropout_result['unmatched_districts']
    else:
        dropout_farmers = read_live('dropout_farmers', [])
        dropout_reasons = read_live('dropout_reasons', [])
        return_conds = read_live('return_conds', [])

    district_stats = build_district_stats(
        {'active_farmers': active_farmers}, {'dropout_farmers': dropout_farmers}
    )
    block_level = build_block_level(
        {'active_farmers': active_farmers}, {'dropout_farmers': dropout_farmers}
    )

    datasets = {'district_stats': district_stats, 'block_level': block_level}
    if main_path:
        datasets.update({'active_farmers': active_farmers, 'seed_sources': seed_sources, 'yield_bands': yield_bands})
    if dropout_path:
        datasets.update({'dropout_farmers': dropout_farmers, 'dropout_reasons': dropout_reasons, 'return_conds': return_conds})

    return datasets, summary


def write_dataset(key, data):
    text = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
    (DEFAULTS_DIR / f'{key}.json').write_text(text, encoding='utf-8')
    (LIVE_DIR / f'{key}.json').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Ingest buckwheat survey source files into the app datasets.')
    parser.add_argument('--main', type=str, default=None, help='Path to the main quantitative survey xlsx')
    parser.add_argument('--dropout', type=str, default=None, help='Path to the dropout add-on survey xlsx')
    parser.add_argument('--json', action='store_true', help='Print a machine-readable JSON summary instead of human text')
    args = parser.parse_args()

    main_path = Path(args.main) if args.main else (MAIN_SURVEY_FILE if not args.dropout else None)
    dropout_path = Path(args.dropout) if args.dropout else (DROPOUT_SURVEY_FILE if not args.main else None)

    datasets, summary = build_datasets(main_path, dropout_path)
    for key, data in datasets.items():
        write_dataset(key, data)
    summary['written'] = {key: len(data) for key, data in datasets.items()}

    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print('=== Buckwheat ingestion summary ===')
        if 'main_matched' in summary:
            print(f"Main survey: {summary['main_matched']}/{summary['main_total_rows']} rows matched to a canonical district")
            if summary['main_unmatched_districts']:
                print('  Unmatched district values (main survey):', summary['main_unmatched_districts'])
        if 'dropout_matched' in summary:
            print(f"Dropout survey: {summary['dropout_matched']}/{summary['dropout_total_rows']} rows matched to a canonical district")
            if summary['dropout_unmatched_districts']:
                print('  Unmatched district values (dropout survey):', summary['dropout_unmatched_districts'])
        print()
        for key, count in summary['written'].items():
            print(f'  {key}: {count} rows written')
    sys.exit(0)
