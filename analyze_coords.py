#!/usr/bin/env python3
"""
Coordinate Accuracy Analysis Script
Analyzes incidents.js for coordinate distribution, clusters, and precision issues.
"""

import re
import json
from collections import defaultdict
from math import isnan

def parse_incidents(filepath):
    """Parse incidents.js file and extract incident records."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Extract the JavaScript object array
    incidents = []
    
    # Find all incident objects using regex
    # Pattern: { name: "...", ... }
    pattern = r'\{\s*name:\s*"([^"]+)",\s*date:\s*"([^"]+)",\s*lat:\s*(-?[\d.]+),\s*lon:\s*(-?[\d.]+),\s*cls:\s*"([^"]+)",\s*deaths:\s*"([^"]+)"|([^"]+),\s*sea:\s*"([^"]+)",\s*precision:\s*"([^"]+)",\s*desc:\s*"([^"]+)",\s*src:\s*\[([^\]]*)\]\s*\}'
    
    # Better approach: parse as we would read it
    # Find all object literals
    obj_pattern = r'\{[^{}]*name:\s*"([^"]+)"[^{}]*\}'
    matches = re.findall(obj_pattern, content, re.DOTALL)
    
    # More robust parsing
    records = []
    
    # Split by top-level objects
    record_pattern = r'\{\s*\n\s*name:\s*"([^"]+)",\s*\n\s*date:\s*"([^"]+)",\s*\n\s*lat:\s*(-?[\d.]+),\s*\n\s*lon:\s*(-?[\d.]+),\s*\n\s*cls:\s*"([^"]+)",\s*\n\s*deaths:\s*"([^"]+)",\s*\n\s*sea:\s*"([^"]+)",\s*\n\s*precision:\s*"([^"]+)",\s*\n\s*desc:\s*"((?:[^"\\]|\\.)*)",\s*\n\s*src:\s*\[([\s\S]*?)\]\s*\}'
    
    for match in re.finditer(record_pattern, content):
        name = match.group(1)
        date = match.group(2)
        lat = float(match.group(3))
        lon = float(match.group(4))
        cls = match.group(5)
        deaths = match.group(6)
        sea = match.group(7)
        precision = match.group(8)
        desc = match.group(9)
        src_raw = match.group(10)
        
        incident = {
            'name': name,
            'date': date,
            'lat': lat,
            'lon': lon,
            'cls': cls,
            'deaths': deaths,
            'sea': sea,
            'precision': precision,
            'desc': desc,
            'src': src_raw
        }
        records.append(incident)
    
    return records

def count_decimal_places(value):
    """Count decimal places in a float."""
    s = str(value)
    if '.' in s:
        return len(s.split('.')[1])
    return 0

def find_clusters(records, min_shared=2):
    """Find coordinate positions shared by multiple records."""
    coord_to_records = defaultdict(list)
    
    for record in records:
        key = (round(record['lat'], 6), round(record['lon'], 6))
        coord_to_records[key].append(record)
    
    clusters = {k: v for k, v in coord_to_records.items() if len(v) >= min_shared}
    return clusters

def check_precision_vs_coordinates(records):
    """Check if precision field matches actual coordinate precision."""
    issues = []
    for record in records:
        lat_decimals = count_decimal_places(record['lat'])
        lon_decimals = count_decimal_places(record['lon'])
        max_decimals = max(lat_decimals, lon_decimals)
        
        if record['precision'] == 'exact':
            # Exact coordinates should have sufficient precision
            if max_decimals < 4:
                issues.append({
                    'name': record['name'],
                    'lat': record['lat'],
                    'lon': record['lon'],
                    'decimal_places': max_decimals,
                    'issue': f"precision='exact' but only {max_decimals} decimal places"
                })
        elif record['precision'] == 'approx':
            if max_decimals >= 4:
                issues.append({
                    'name': record['name'],
                    'lat': record['lat'],
                    'lon': record['lon'],
                    'decimal_places': max_decimals,
                    'issue': f"precision='approx' but {max_decimals} decimal places"
                })
    
    return issues

def find_scottish_records(records):
    """Find records with 'Scottish' in description but far from Scotland."""
    scottish_records = []
    for record in records:
        if 'scottish' in record['desc'].lower() or 'scotland' in record['desc'].lower():
            # Rough check: Scotland is roughly 55-61°N, -10 to 0°W
            # 500km = ~4.5° latitude or ~4.5° longitude at mid-latitudes
            if record['lat'] < 50 or record['lat'] > 65 or record['lon'] < -15 or record['lon'] > 5:
                scottish_records.append(record)
    return scottish_records

def check_null_island(records):
    """Check for (0,0) coordinates."""
    null_island = []
    for record in records:
        if record['lat'] == 0 and record['lon'] == 0:
            null_island.append(record)
    return null_island

def check_bounds(records):
    """Check if all coordinates are within valid bounds."""
    invalid = []
    for record in records:
        if record['lat'] < -90 or record['lat'] > 90:
            invalid.append({**record, 'issue': 'lat out of bounds'})
        if record['lon'] < -180 or record['lon'] > 180:
            invalid.append({**record, 'issue': 'lon out of bounds'})
    return invalid

def main():
    filepath = "data/incidents.js"
    
    print("Parsing incidents.js...")
    records = parse_incidents(filepath)
    print(f"Parsed {len(records)} records\n")
    
    # Basic stats
    approx_count = sum(1 for r in records if r['precision'] == 'approx')
    exact_count = sum(1 for r in records if r['precision'] == 'exact')
    print(f"Precision stats: {approx_count} 'approx', {exact_count} 'exact'\n")
    
    # Find clusters
    print("Finding coordinate clusters (positions shared by 2+ records)...")
    clusters = find_clusters(records, min_shared=2)
    print(f"Found {len(clusters)} clusters\n")
    
    # Find the 64-record cluster (shared by 8,815 records means ~0.76 records per position avg)
    # So we need clusters of significant size
    sorted_clusters = sorted(clusters.items(), key=lambda x: len(x[1]), reverse=True)
    
    print("Top 20 largest clusters:")
    for (lat, lon), recs in sorted_clusters[:20]:
        names = [r['name'] for r in recs]
        print(f"  ({lat}, {lon}): {len(recs)} records")
        print(f"    Names: {', '.join(names[:10])}{'...' if len(names) > 10 else ''}")
        sources = set()
        for r in recs:
            for src in r['src'].split(','):
                src = src.strip().strip('"').strip("'")
                if src:
                    sources.add(src)
        print(f"    Sources: {len(sources)} unique")
        print()
    
    # Check precision vs coordinates
    print("Checking precision vs actual coordinate precision...")
    precision_issues = check_precision_vs_coordinates(records)
    print(f"Found {len(precision_issues)} precision mismatches\n")
    
    # Find Scottish records >500km from Scotland
    print("Checking Scottish descriptions >500km from Scotland...")
    scottish_far = find_scottish_records(records)
    print(f"Found {len(scottish_far)} records with Scottish description far from Scotland")
    for r in scottish_far[:10]:
        print(f"  {r['name']}: lat={r['lat']}, lon={r['lon']}, desc={r['desc'][:60]}...")
    if len(scottish_far) > 10:
        print(f"  ... and {len(scottish_far) - 10} more")
    print()
    
    # Check null island
    print("Checking for null island (0,0)...")
    null_island = check_null_island(records)
    print(f"Found {len(null_island)} records at (0,0)\n")
    
    # Check bounds
    print("Checking coordinate bounds...")
    invalid = check_bounds(records)
    print(f"Found {len(invalid)} records with invalid bounds\n")
    
    return {
        'total_records': len(records),
        'approx_count': approx_count,
        'exact_count': exact_count,
        'clusters': clusters,
        'precision_issues': precision_issues,
        'scottish_far': scottish_far,
        'null_island': null_island,
        'invalid_bounds': invalid
    }

if __name__ == "__main__":
    main()