const fs = require('fs');
const path = require('path');

// Helper to evaluate JS files that define constants
function loadJS(filepath, constantName) {
    const code = fs.readFileSync(filepath, 'utf8');
    // Simple way to get the constant value
    // This assumes the file is "const NAME = [...];"
    const context = {};
    try {
        // Use eval but wrap it to return the constant
        return eval(code + `; ${constantName};`);
    } catch (e) {
        console.error(`Error loading ${filepath}:`, e);
        return [];
    }
}

// Load data
console.log("Loading incidents.js...");
const incidents = loadJS('data/incidents.js', 'INCIDENTS');
console.log(`Loaded ${incidents.length} incidents.`);

console.log("Loading emodnet_all.json...");
const emodnetAll = JSON.parse(fs.readFileSync('data/emodnet_all.json', 'utf8'));
console.log(`Loaded ${emodnetAll.length} EMODnet records.`);

// 1. Cluster analysis
console.log("\n--- Cluster Analysis ---");
const clusters = new Map();
incidents.forEach(inc => {
    const key = `${inc.lat.toFixed(6)},${inc.lon.toFixed(6)}`;
    if (!clusters.has(key)) {
        clusters.set(key, []);
    }
    clusters.get(key).push(inc);
});

const sharedClusters = Array.from(clusters.entries())
    .filter(([key, list]) => list.length >= 2)
    .sort((a, b) => b[1].length - a[1].length);

console.log(`Total shared coordinate positions: ${sharedClusters.length}`);
const totalSharedRecords = sharedClusters.reduce((sum, [key, list]) => sum + list.length, 0);
console.log(`Total records sharing coordinates: ${totalSharedRecords}`);

const topClusters = sharedClusters.slice(0, 10);
topClusters.forEach(([key, list]) => {
    console.log(`Cluster ${key}: ${list.length} records`);
    console.log(`  Names: ${list.slice(0, 5).map(i => i.name).join(', ')}${list.length > 5 ? '...' : ''}`);
});

// 2. Precision field vs actual precision
console.log("\n--- Precision Analysis ---");
let approxCount = 0;
let exactCount = 0;
let mismatches = [];

incidents.forEach(inc => {
    if (inc.precision === 'approx') approxCount++;
    if (inc.precision === 'exact') exactCount++;

    const latStr = inc.lat.toString();
    const lonStr = inc.lon.toString();
    const getDecimals = (s) => s.includes('.') ? s.split('.')[1].length : 0;
    const maxDecimals = Math.max(getDecimals(latStr), getDecimals(lonStr));

    // Heuristic: "exact" should usually have 4+ decimals
    // "approx" usually has fewer, OR it's rounded to .0, .25, .5, etc.
    if (inc.precision === 'exact' && maxDecimals < 3) {
        mismatches.push({ name: inc.name, lat: inc.lat, lon: inc.lon, precision: inc.precision, decimals: maxDecimals, issue: "exact but rounded" });
    }
    
    // Check for "exact" but highly rounded values like integers
    if (inc.precision === 'exact' && Number.isInteger(inc.lat) && Number.isInteger(inc.lon)) {
        // Integer coordinates are rarely "exact" for shipwrecks unless they are at (0,0) or similar
        mismatches.push({ name: inc.name, lat: inc.lat, lon: inc.lon, precision: inc.precision, decimals: 0, issue: "exact but integer" });
    }
});

console.log(`Approx: ${approxCount}, Exact: ${exactCount}`);
console.log(`Potential precision mismatches (exact but low decimals): ${mismatches.length}`);

// 3. Scottish description conflicts
console.log("\n--- Scottish Conflicts ---");
const canmoreRecords = incidents.filter(inc => inc.name.includes("Canmore") || inc.desc.includes("Scottish coast"));
console.log(`Total Canmore/Scottish coast records: ${canmoreRecords.length}`);

const scotlandCenter = { lat: 57.5, lon: -4.0 };
function getDistanceKm(lat1, lon1, lat2, lon2) {
    const R = 6371; // km
    const dLat = (lat2 - lat1) * Math.PI / 180;
    const dLon = (lon2 - lon1) * Math.PI / 180;
    const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
              Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
              Math.sin(dLon/2) * Math.sin(dLon/2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
    return R * c;
}

const scottishConflicts = canmoreRecords.filter(inc => {
    const dist = getDistanceKm(inc.lat, inc.lon, scotlandCenter.lat, scotlandCenter.lon);
    return dist > 500;
});

console.log(`Canmore/Scottish records >500km from Scotland: ${scottishConflicts.length}`);
scottishConflicts.slice(0, 10).forEach(inc => {
    const dist = getDistanceKm(inc.lat, inc.lon, scotlandCenter.lat, scotlandCenter.lon);
    console.log(`  ${inc.name} (${inc.lat}, ${inc.lon}): Dist=${dist.toFixed(0)}km`);
});

// 4. Null Island check
console.log("\n--- Null Island Check ---");
const nullIsland = incidents.filter(inc => inc.lat === 0 && inc.lon === 0);
console.log(`Records at (0,0): ${nullIsland.length}`);

// 5. Cross-reference with EMODnet
console.log("\n--- EMODnet Cross-reference ---");
// Matches by name (simplified)
const emodnetNames = new Set(emodnetAll.map(e => e.name.toLowerCase()));
const overlaps = incidents.filter(inc => emodnetNames.has(inc.name.toLowerCase()));
console.log(`Incidents overlapping with EMODnet by name: ${overlaps.length}`);

// Check coordinate differences for overlaps
overlaps.slice(0, 10).forEach(inc => {
    const match = emodnetAll.find(e => e.name.toLowerCase() === inc.name.toLowerCase());
    const dist = Math.sqrt(Math.pow(inc.lat - match.lat, 2) + Math.pow(inc.lon - match.lon, 2));
    if (dist > 0.01) {
        console.log(`  Mismatch for ${inc.name}: Inc(${inc.lat}, ${inc.lon}) vs EMODnet(${match.lat}, ${match.lon}), dist=${dist.toFixed(4)}`);
    }
});

// Output report data to a JSON for the MD generation
const reportData = {
    totalRecords: incidents.length,
    approxCount,
    exactCount,
    sharedClusters: sharedClusters.length,
    totalSharedRecords,
    topClusters: topClusters.map(([key, list]) => ({
        coords: key,
        count: list.length,
        names: list.slice(0, 10).map(i => i.name),
        sources: Array.from(new Set(list.flatMap(i => i.src || [])))
    })),
    precisionMismatches: mismatches.length,
    scottishConflicts: scottishConflicts.length,
    scottishConflictSamples: scottishConflicts.slice(0, 20).map(i => ({ name: i.name, lat: i.lat, lon: i.lon, desc: i.desc })),
    nullIslandCount: nullIsland.length,
    emodnetOverlaps: overlaps.length
};

fs.writeFileSync('coordinate_report_data.json', JSON.stringify(reportData, null, 2));
console.log("\nAnalysis complete. Data saved to coordinate_report_data.json");
