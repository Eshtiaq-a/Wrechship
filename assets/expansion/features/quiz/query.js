/**
 * T7 Knowledge Challenge query module.
 * buildQuiz(index, difficulty, seed) -> { questions }
 *
 * Questions use known index fields only. Unknown year/deaths stay unused.
 * Region answers are derived from coordinates and labelled as derived.
 * Browser callers may setQuizBank(bank) so curated bank.json items can mix in.
 *
 * Index rows come from the shared `normalizeIndex` (columns-v1, `{ rows }`,
 * or `Row[]`). Casualty questions use `deathsKind(row) === "integer"` only.
 */

import {
  deathsKind,
  knownDeaths,
  normalizeIndex as expandSharedIndex,
  rowsOf,
} from "../../data.js";
import { formatYear } from "../../format.js";

export const QUIZ_LENGTH = 10;

export const QUESTION_TYPES = [
  "year",
  "sea",
  "cls",
  "deaths",
  "sankFirst",
  "region",
];

export const CLASS_LABELS = {
  ferry: "ferry",
  passenger_ferry: "ferry",
  military: "military",
  cargo: "cargo",
  cargo_merchant: "cargo_merchant",
  submarine: "submarine",
  submersible: "submarine",
  enviro: "enviro",
  environmental: "enviro",
  other: "other",
};

const CARGO_CLASSES = new Set(["cargo", "cargo_merchant"]);

const WEAK_SEA = new Set([
  "",
  "unknown",
  "international waters",
  "of europe",
  "of asia",
  "of africa",
  "of oceania",
  "of north america",
  "of south america",
  "africa",
  "asia",
  "europe",
  "oceania",
  "north america",
  "south america",
]);

const SEA_TOKEN =
  /\b(sea|ocean|gulf|strait|straits|bay|channel|sound|firth|lake|river|atlantic|pacific|mediterranean|caribbean|baltic|adriatic|aegean|biscay|harbour|harbor)\b/i;

/** Derived region boxes. Not a catalogue field. */
export const REGION_BOXES = [
  { id: "arctic", label: "Arctic", test: (lat) => lat >= 66.5 },
  { id: "southern-ocean", label: "Southern Ocean", test: (lat) => lat <= -60 },
  {
    id: "mediterranean-black-sea",
    label: "Mediterranean and Black Sea",
    test: (lat, lon) => lat >= 30 && lat <= 47 && lon >= -6 && lon <= 42,
  },
  {
    id: "caribbean-gulf",
    label: "Caribbean and Gulf of Mexico",
    test: (lat, lon) => lat >= 8 && lat <= 31 && lon >= -98 && lon <= -60,
  },
  {
    id: "north-atlantic",
    label: "North Atlantic",
    test: (lat, lon) => lat > 0 && lat < 66.5 && lon >= -80 && lon <= 20,
  },
  {
    id: "south-atlantic",
    label: "South Atlantic",
    test: (lat, lon) => lat > -60 && lat <= 0 && lon >= -70 && lon <= 20,
  },
  {
    id: "indian-ocean",
    label: "Indian Ocean",
    test: (lat, lon) => lat > -60 && lat < 30 && lon > 20 && lon <= 120,
  },
  {
    id: "north-pacific",
    label: "North Pacific",
    test: (lat, lon) =>
      lat > 0 && lat < 66.5 && (lon > 120 || lon < -80),
  },
  {
    id: "south-pacific",
    label: "South Pacific",
    test: (lat, lon) =>
      lat > -60 && lat <= 0 && (lon > 120 || lon < -70),
  },
];

const EMBEDDED_NOTABLE_SLUGS = ["a1", "a10", "a3", "aaron-ward", "abdiel", "abg-5", "aboukir", "abukuma", "acasta", "achates", "acheron", "achille-lauro", "acoa", "acteon", "admiral-graf-spee", "admiral-nakhimov", "admiral-nakhimov-2", "admiral-ushakov", "adolf-vinnen", "affray", "afridi", "agamemnon", "agano", "aikoku-maru", "airedale", "aiyo-maru", "akagi", "akagi-maru", "akaroa", "akatsuki", "akebono-maru", "aki", "akigumo", "akishimo", "akizuki", "al-munassir", "al-salam-boccaccio-98", "al-salam-boccaccio-98-2", "albacore", "alberni", "albert-gallatin", "alcoa-puritan", "aldenham", "aldersdale", "aleutian-2", "alexander-nevsky", "alfonso-xiii", "algerine-j213", "algoma-2", "alice", "alisma", "almeria-lykes", "almirante-ferrandiz", "almirante-oquendo", "alondra", "aludra", "amatsukaze", "america", "amiral-charner", "amiral-magon", "amoco-cadiz", "amphion", "andaman", "andrea-doria", "andrew-g-curtin", "anglo-saxon", "annapolis", "anne", "antikythera-wreck", "aotaka", "appomattox", "aqueity", "ara-general-belgrano", "ara-general-belgrano-2", "ara-isla-de-los-estados", "ara-san-juan", "arabia", "arandora-star", "arashi", "arethusa", "argonaut", "argyll", "ariadne", "ariel", "arisan-maru", "arizona", "arizona-1981", "arizona-memorial", "ark-royal", "armando-diaz", "armenia", "arno", "arromanches", "asahi", "asakaze", "asashimo", "ascension", "ascot", "association", "assurance", "astoria", "astraea", "astron", "atago-maru", "atalanta", "athenia", "athenienne", "athos", "atlanta", "atlanta-2", "atlantic-conveyor", "attack-1911", "audacious", "audacity", "aura-ii", "avenger", "avon-vale", "awa-maru", "ayrfield", "b2", "baden", "bahamas", "bajo-de-la-campana-shipwreck", "bajo-la-campana-phoenician-shipwreck", "baleares", "balfour", "barbel", "barham", "baron-gautsch", "bartolomeo-colleoni", "basaran-ii", "basilisk", "batavia", "bates", "bayano", "bayern", "bayesian", "beatrice", "beatty", "bedouin", "belitung-shipwreck", "bentley", "berkeley", "berwyn", "bicester", "bickerton", "big-bay-sloop", "birkenhead", "birkenhead-1852", "bismarck", "bismarck-sea", "bittern", "black-cat", "blackfish", "blackwood", "blankney", "blean", "blenheim-java", "blucher", "blucher-2", "blucher-3", "bluebell", "boadicea", "bonaventure", "bonefish", "bos-400-ship", "bounty", "bounty-2", "bourbon-dolphin", "bourbon-rhode", "bouvet", "boxer", "braak", "brahmaputra", "bramble", "branch", "brazen", "bremse", "brilliant", "britannia", "brother-jonathan", "browns-ferry-vessel", "brownson", "brummer", "bth-85234-ts", "bth-85945-ts", "buck", "buffalo", "bukoba", "bukoba-2", "bulgaria", "bullen", "bulwark", "burlington-bay-horse-ferry", "bush", "byard", "c-3", "c11", "cairo-2", "calcutta", "calgarian", "california", "california-2", "callaghan", "calpe", "calypso", "cameronia", "campania", "cap-arcona", "cap-trafalgar", "capel", "captain", "captayannis", "caribou", "carinthia", "carmania", "carnatic", "carpathia", "carrabulle", "carthaginian-ii", "caspian-shiva", "cassandra", "cemfjord", "cesare-rossarol", "chamois", "chang-xin-198", "chant-du-loup", "charlottetown", "charybdis", "chauncey", "cheerful", "cheng-xian-feng-168", "cheonan", "chesterfield", "chevalier", "chicago", "chikuma", "chitose", "chivalry", "choctaw", "christena", "christina-debora", "chub", "cisco", "city-of-chester", "city-of-johannesburg", "city-of-rio-de-janeiro", "city-of-venice", "clan-macarthur", "cleveland", "co-stillman", "cobra", "cochino", "codrington", "colhoun", "coln", "colossus", "comet", "conception", "conestoga", "conqueror", "console-generale-liuzzi", "conway", "cormoran", "cornwall", "cornwallis", "coronation", "corvina", "cossack", "costa-concordia", "courageous", "coventry", "coventry-2", "craigantlet", "crescent", "cressy", "cressy-aboukir-hogue", "crested-eagle", "cristobal-colon", "crusader", "crusader-2", "cse-prosperity-express", "css-alabama", "css-arkansas", "css-georgia", "css-neuse", "culloden", "cumberland", "curacoa", "curlew", "cycloon", "cyclops", "cynthia-olson", "d1", "dainty-h53", "dakar", "dalaro-wreck", "dalniy-vostok", "daniel-lyons", "dannebroge", "danton", "daring", "darter", "dartmouth", "deep-sea-matdrill", "deepwater-horizon", "defence", "defiant", "delight", "denbigh-castle", "dentuda", "derfflinger", "dettifoss", "deutschland", "devon-bay", "diamond", "dmitrii-donskoi", "don-igilio", "dona-paz", "donegal", "dong-fang-zhi-xing", "dongfang-zhi-xing-2", "dongfang-zhi-xing-3", "dorado", "dorchester", "doris", "dorsetshire", "dragon", "dragonet", "drake", "dresden", "drexler", "duchess-2", "duchess-of-york", "dulverton", "dundalk", "dundee", "dundee-2", "dunedin", "dunedin-star", "dunoon", "dunvegan-castle", "durbo", "e15", "e39", "e49", "eagle-2", "eastland", "echo", "eclipse", "edgar", "edinburgh", "edmond", "edmund-fitzgerald", "edsall", "egret", "ehime-maru", "el-faro", "elingamite", "empire-adur", "empire-barracuda", "empire-buffalo", "empire-byron", "empire-chaucer", "empire-cloud", "empire-cromwell", "empire-day", "empire-dunstan", "empire-eve", "empire-explorer", "empress-of-asia", "empress-of-britain", "empress-of-ireland", "endurance", "enterprise", "erika", "erika-2", "erinpura", "espagne", "espagne-1909", "essex-2", "estonia", "estonia-2", "ethel-von-brixham", "etruria-2", "ever-given", "eversole", "exeter", "exmoor", "exmouth", "explorer", "explorer-2", "express", "express-samina", "exxon-valdez", "f-t-barney", "f174", "faja-de-oro", "falls-of-halladale", "falmouth", "fancy", "fearless", "fechteler", "felicity-ace", "fener", "ferriby-boats", "fifi-ship-wreck", "fiji", "fiorello-and-skiff", "fitzgerald", "formidable", "fort-lee", "fowey", "foylebank", "franconia", "frauenlob", "frederick-griffings", "free-enterprise", "french-brig-mercure", "french-corvette-alysse", "french-cruiser-conde", "french-ship-superbe", "french-submarine-perle", "friedrich-der-grosse", "fso-safer", "fubuki", "fumizuki", "furieux", "furutaka", "g102", "g11", "gaetano-donizetti", "galatea", "galeka", "galileo-galilei", "gallia", "ganges", "gar", "gaulois", "general-bonaparte", "general-slocum", "general-von-steuben", "genesee", "george-f-elliott", "georges-philippar", "german-aircraft-carrier-graf-zeppelin", "german-cruiser-karlsruhe", "german-cruiser-prinz-eugen", "german-destroyer-zh1", "german-submarine-u-173", "german-submarine-u-204", "german-submarine-u-458", "german-submarine-u-64", "german-submarine-u-652", "german-submarine-u-715", "german-submarine-u-717", "german-submarine-u-731", "german-submarine-u-732", "german-submarine-u-852", "german-torpedo-boat-albatros", "german-torpedo-boat-iltis", "ghazi", "giovanni-delle-bande-nere", "glamorgan", "glatton", "glenartney", "glorious", "gloucester", "glowworm", "gneisenau", "golden-ray", "goliath", "good-hope", "goya", "grande-america", "grasshopper", "gray-ranger", "grayback", "greif", "grenadier", "guerriere", "gulflight", "gundersen", "gurkha", "gustaf-e-reuter", "guysborough", "h-l-hunley", "hakuyo-maru", "halifax", "hammann", "hampshire", "hanazuki", "hans-hedtoft", "hardy", "harriet-b", "hashidate", "hasty", "hatsukaze", "hatsuse", "hawaii-maru", "hdms-indf\u00f8dsretten", "hdms-niels-juel", "helianthus-iii", "heng-tong-77", "hennepin", "henry-chisholm", "heraklion", "heraklion-2", "herald-of-free-enterprise", "herald-of-free-enterprise-2", "hermione", "herring", "hesper", "hetty-taylor-shipwreck", "hiei", "hilma-hooker", "hindenburg", "hirano-maru-ship-1908", "hm-lst-429", "hmas-adelaide", "hmas-ae2", "hmas-australia", "hmas-canberra", "hmas-parramatta-shipwreck-and-memorials", "hmas-perth", "hmas-pioneer", "hmas-sydney", "hmas-vampire", "hmas-voyager", "hmas-waterhen", "hmhs-britannic", "hmhs-dover-castle", "hmhs-glenart-castle", "hmhs-llandovery-castle", "hmhs-melbourne-hmas-voyager", "hmt-bedfordshire", "hmt-empire-windrush", "hmt-force", "hmt-gulland", "hmt-juniper", "hmt-rohna", "hmt-warwick-deeping", "hnlms-k-xvi", "hnlms-o-14", "hnlms-o-15", "hnlms-o-22", "holigost", "hong-moh", "hood", "hopewell", "hornet", "hostile-h55", "hotham", "howick-hall", "hydrabad", "i-10", "i-12", "i-122", "i-123", "i-124", "i-13", "i-156", "i-157", "i-158", "i-16", "i-162", "i-165", "i-166", "i-168", "i-17", "i-171", "i-174", "i-175", "i-29", "i-32", "i-35", "i-351", "i-361", "i-362", "i-37", "i-371", "i-373", "i-39", "i-4", "i-5", "i-53", "i-64", "i-7", "i-70", "i-73", "i-9", "illyrian", "imo-6611461", "indefatigable", "indianapolis", "intergod-vii", "invincible", "iolaire", "irma", "iron-chieftain", "iron-crown", "irresistible", "isis", "island-city", "isokaze", "isuzu", "italian-battleship-roma", "ivanhoe", "ivernia", "iwate", "j3", "j7", "jackal", "jaguar", "james-b-stephens", "jan-heweliusz", "janga-siev-221", "janus", "japanese-aircraft-carrier-akitsu-maru", "japanese-aircraft-carrier-chitose", "japanese-aircraft-carrier-chiyoda", "japanese-aircraft-carrier-hiyo", "japanese-aircraft-carrier-zuikaku", "japanese-destroyer-asashio", "japanese-destroyer-kazagumo", "japanese-destroyer-tanikaze", "japanese-submarine-i-17", "japanese-submarine-ro-33", "japanese-submarine-ro-34", "jaseur", "jason", "jingyuan", "jintsu", "jm-allmendinger", "johanna-east-indiaman", "john-a-johnson", "john-barry", "john-s-mccain", "johnston", "joseph-s-fay", "jumna", "juneau", "juneau-2", "junyo-maru", "jupiter", "k-141-kursk", "k-141-kursk-2", "k-27", "k-278-komsomolets", "kabalega", "kaga", "kamakura-maru", "kamloops", "karlsruhe", "kashino", "kashmir", "kasuga", "kawachi", "keewaydin", "kh-90026-ts", "kiangya", "kinkaid", "kinu", "kipling", "kisaragi", "kishinami", "kite", "kleber", "konig", "konigin-luise", "koning-der-nederlanden", "kosei-maru", "kri-nanggala", "kronan", "kwinana", "la-bourgogne", "la-provence", "labuan", "laconia", "lady-shirley", "ladybird-1916", "laforey", "lagarto", "lake-albert-boat-disaster", "lakonia", "lamma-iv", "lamoriciere", "lancastria", "laurentic", "le-joola", "lefort", "lenin", "leon-gambetta", "lexington", "lightning", "lily-jean", "little", "lively", "liverpool", "lusitania", "lusitania-3", "m-sophia", "m2", "m24-japanese-midget-submarine-wreck-site", "m28", "m68", "maeander", "maheno", "mahratta", "maikaze", "maine", "manchester-15", "marchioness", "marinera", "mary-d-hume", "mary-rose", "matabele", "matsukaze", "matsushima", "may-flower-shipwreck", "maya", "mayasan-maru", "mccalla", "mediterranean-migrant-shipwreck-18-apr-2015", "medusa", "medway", "melville-e-stone", "mendi", "merrill", "merrimac", "milwaukee", "moero", "mogami", "mohawk", "mol-comfort", "molasses-reef-wreck", "moldavia", "moltke", "monagas", "monarch", "mont-blanc", "morro-castle", "moskva", "msc-napoli", "mt-haven", "mt-tasman-spirit", "musashi", "mutsu", "na-70670-ts", "nazreen-1", "niagara", "nikkin-maru", "northampton", "northumberland", "norwich-city", "nottingham", "nowaki", "nt-91241-ts", "nuestra-senora-de-atocha", "nurnberg", "nyerere", "oaxaca", "ocean", "ocean-ranger", "oceanic", "oceanos", "oceanos-2", "odin", "okinoshima", "oklahoma", "olina", "oria", "orsova", "otus-n92", "panagiotis", "pandanan-shipwreck", "pecos", "pegasus", "pegasus-1897", "pelorus", "penelope-2", "penola", "penshurst", "pentalina-b", "penylan", "penzance", "perch", "pere-marquette-18", "petrella", "pewabic", "phoenician-shipwrecks-of-mazarron", "phoenix-1810-ship", "plassy", "porpoise", "port-napier", "poseidon", "president-hoover", "prestige", "prestige-2", "prince-george", "prince-of-wales", "prince-of-wales-2", "princess-alice", "princess-ashika", "princess-of-the-orient", "princess-of-the-stars", "principe-umberto", "principessa-mafalda", "puritan", "q35926", "qendil", "quail", "quantum", "queen-annes-revenge", "queen-charlotte", "queen-mary", "quentin", "quillback", "quincy", "quynh-dam-ngu-08888", "r-12", "rabaul-queen", "rena", "rena-2", "repulse", "repulse-2", "restoration", "reuben-james", "revoljucija", "reynard", "rhone", "rigel", "river-afton", "rj-hackett", "ro-100", "ro-101", "ro-105", "ro-35", "ro-39", "ro-40", "ro-41", "ro-42", "ro-43", "ro-44", "rockingham", "rona", "rooswijk", "rottnest-island-shipwrecks", "rouse-simmons", "royal-oak", "rozi", "russell", "s-24", "s-26", "s-27", "s-28", "s-4", "s-7", "s32", "s50", "salem-express", "salem-express-2", "salem-express1991", "samuel-b-roberts", "san-jose-y-las-animas", "san-juan-3", "san-telmo", "sanchi-mt-sanchi", "sant-anna", "santa-anna-maria", "santa-elisa", "santa-rosa", "sas-president-kruger-f150", "satterlee", "satyr", "scabbardfish", "sceptre-1781", "scharnhorst", "scharnhorst-2", "schiedam", "scorpion", "sea-diamond", "sealloyd-arc", "seawise-giant-knock-nevis", "selma", "senator-2", "senopati-nusantara", "sewol", "sewol-2", "shalimar", "shariatpur-1", "shark", "shark-1912", "shark-2", "shark-54s", "shawinigan", "sheffield", "sheffield-2", "shinano", "shockwave", "shuntien-1934", "silver-dorado", "sindhurakshak", "sindhuratna", "sinfra", "sinking-of-mv-trisha-kerstin-3", "sm-u-11", "sm-u-16", "sm-u-48", "sm-u-8", "sm-ub-107", "sm-ub-116", "sm-uc-13", "sm-uc-70", "spanish-submarine-c-3", "spice-islander-i", "squalus", "st-george", "st-lawrence", "starfish", "statesman", "ste-marie-1", "stella-daisy", "stellar-banner", "stirling-castle", "stockton", "stoic", "stratagem", "struma", "sub-marine-explorer", "sultana", "sultana-2", "superferry-14", "szent-istvan", "taigang-13205", "takanami", "tally-ho", "tamatsu-maru", "tambor", "tampomas-ii", "tanatside", "tanda-dam-boat", "tango-maru", "tantivy", "tarpon-2", "teiyo-maru", "tek-sing", "tempest", "temple-hall", "terra-nova", "terror", "terror-i03", "texanita", "texas-lady", "thetis", "thielbek", "thistlegorm", "thomas-friant", "thomas-t-tucker", "thomas-wilson", "thor", "thresher", "thrush", "titan-submersible", "titanic", "titanic-2", "tjisalak", "tokiwa", "torrey-canyon", "toya-maru", "toyama-maru", "transylvania", "treasure-oil-spill", "trentonian", "tribune", "tricolor", "triumph", "trout", "tsms-lakonia", "tuaikaepau", "tullaghmurray-lass", "tuxpam", "u-1", "u-1020", "u-1051", "u-11", "u-12", "u-1206", "u-1222", "u-1232", "u-1274", "u-130", "u-153", "u-159", "u-16", "u-161", "u-212", "u-214", "u-236", "u-249", "u-25", "u-251", "u-2513", "u-253", "u-259", "u-26", "u-275", "u-282", "u-286", "u-287", "u-288", "u-289", "u-292", "u-293", "u-301", "u-309", "u-314", "u-316", "u-319", "u-323", "u-327", "u-331", "u-335", "u-339", "u-344", "u-347", "u-35", "u-3519", "u-354", "u-359", "u-360", "u-361", "u-371", "u-374", "u-39", "u-40", "u-408", "u-412", "u-415", "u-416", "u-423", "u-425", "u-442", "u-443", "u-457", "u-472", "u-476", "u-477", "u-478", "u-5", "u-502", "u-528", "u-533", "u-557", "u-583", "u-585", "u-589", "u-600", "u-601", "u-605", "u-606", "u-63", "u-644", "u-654", "u-655", "u-671", "u-672", "u-678", "u-7", "u-711", "u-713", "u-715", "u-74", "u-75", "u-77", "u-79", "u-848", "u-85", "u-854", "u-859", "u-864", "u-94", "u-95", "u-973", "u-988", "u-990", "ub-4", "ub-52", "ub-53", "ub-54", "ub-59", "uckermark", "uluburun-shipwreck", "umbria", "umikaze", "underhill", "undine", "union", "untamed", "urakaze", "ural-maru", "uscgc-acacia", "uscgc-alexander-hamilton", "utopia", "valencia", "vanguard", "vanguard-2", "vasa", "verulam", "vervain", "vestal", "vestris", "veteran", "viceroy-of-india", "victoria", "victory", "volo", "volunteer", "von-der-tann", "vortigern", "vulkan", "wafra", "wakashio", "wasp", "wheel-wreck", "white-line", "wiesbaden", "wilhelm-gustloff", "wilhelm-gustloff-2", "wilhelm-gustloff-3", "william-b-woods", "windflower", "wisconsin", "wivern", "wolfe", "wreck-of-the-ephraim-williams", "wreck-of-the-rms-titanic", "wyola", "x-press-pearl", "xantho", "yamato", "yorktown", "yoshida-maru-no1", "zara", "zealous", "zebra", "zhiyuan", "zinnia", "zuikaku", "zulu"];
const EMBEDDED_DEADLIEST_SLUGS = ["wilhelm-gustloff", "goya", "junyo-maru", "toyama-maru", "general-von-steuben", "dona-paz", "oria", "lancastria", "mayasan-maru", "nikkin-maru", "tango-maru", "kiangya", "thielbek", "moero", "petrella", "yoshida-maru-no1", "rigel", "lenin", "yamato", "hawaii-maru", "sinfra", "bismarck", "kamakura-maru", "awa-maru", "mont-blanc"];

let attachedBank = null;

export function setQuizBank(bank) {
  attachedBank = bank && typeof bank === "object" ? bank : null;
  return attachedBank;
}

export function getQuizBank() {
  return attachedBank;
}

export function normalizeIndex(index) {
  if (!index) return [];
  if (Array.isArray(index)) return index.filter(Boolean);
  if (typeof index !== "object") return [];
  if (index.format === "columns-v1") {
    try {
      return rowsOf(expandSharedIndex(index)).filter(Boolean);
    } catch {
      return [];
    }
  }
  if (Array.isArray(index.rows) || Array.isArray(index.index)) {
    try {
      return rowsOf(expandSharedIndex(index)).filter(Boolean);
    } catch {
      const rows = Array.isArray(index.rows) ? index.rows : index.index;
      return rows.filter(Boolean);
    }
  }
  if (Array.isArray(index.wrecks)) return index.wrecks.filter(Boolean);
  return [];
}

export function rowBySlug(index, slug) {
  const rows = normalizeIndex(index);
  return rows.find((row) => row && row.slug === slug) || null;
}

function hashSeed(seed) {
  const text = String(seed ?? "0");
  let h = 2166136261;
  for (let i = 0; i < text.length; i += 1) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function mulberry32(a) {
  let t = a >>> 0;
  return function rand() {
    t += 0x6d2b79f5;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

function shuffle(list, rand) {
  const out = list.slice();
  for (let i = out.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rand() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

function pick(list, rand) {
  if (!list.length) return null;
  return list[Math.floor(rand() * list.length)];
}

export function knownYear(row) {
  if (!row) return null;
  if (row.yearApprox === true || row.yearApprox === 1) return null;
  const from = row.yearFrom;
  const to = row.yearTo;
  if (
    typeof from === "number" &&
    typeof to === "number" &&
    Number.isFinite(from) &&
    Number.isFinite(to) &&
    from !== to
  ) {
    return null;
  }
  const year = row.year;
  if (typeof year === "number" && Number.isFinite(year)) return year;
  if (typeof year === "string" && /^-?\d+$/.test(year.trim())) {
    return Number(year.trim());
  }
  return null;
}

export function knownIntegerDeaths(row) {
  if (!row) return null;
  if (deathsKind(row) !== "integer") return null;
  const deaths = knownDeaths(row);
  if (deaths == null || !Number.isInteger(deaths)) return null;
  return deaths;
}

export function seaValue(row) {
  if (!row) return null;
  const raw = row.sea != null && row.sea !== "" ? row.sea : row.seaId;
  if (raw == null) return null;
  const text = String(raw).replace(/[-_]+/g, " ").trim();
  return text || null;
}

export function isNamedSea(value) {
  if (value == null) return false;
  const text = String(value).replace(/[-_]+/g, " ").trim();
  if (!text) return false;
  if (WEAK_SEA.has(text.toLowerCase())) return false;
  return SEA_TOKEN.test(text);
}

export function classValue(row) {
  if (!row || row.cls == null || row.cls === "") return null;
  const raw = String(row.cls).trim().toLowerCase();
  return CLASS_LABELS[raw] || raw;
}

export function deriveRegion(row) {
  if (!row) return null;
  if (row.regionId != null && String(row.regionId).trim() !== "") {
    const id = String(row.regionId).trim();
    if (!/^unknown$/i.test(id)) {
      const box = REGION_BOXES.find((item) => item.id === id);
      return {
        id,
        label: box ? box.label : id.replace(/[-_]+/g, " "),
        derived: !box,
        source: "regionId",
      };
    }
  }
  const lat = Number(row.lat);
  const lon = Number(row.lon);
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
  for (const box of REGION_BOXES) {
    if (box.test(lat, lon)) {
      return { id: box.id, label: box.label, derived: true, source: "latlon" };
    }
  }
  return null;
}

function notableSets(bank) {
  const src = bank || attachedBank || {};
  return {
    notable: new Set(src.notableSlugs || EMBEDDED_NOTABLE_SLUGS),
    deadliest: new Set(src.deadliestSlugs || EMBEDDED_DEADLIEST_SLUGS),
  };
}

export function isNotableRow(row, bank) {
  if (!row || !row.slug) return false;
  const sets = notableSets(bank);
  if (sets.notable.has(row.slug) || sets.deadliest.has(row.slug)) return true;
  if (row.notable === true || row.deadliest === true) return true;
  return false;
}

export function difficultyPool(index, difficulty, bank) {
  const rows = normalizeIndex(index);
  const level = String(difficulty || "medium").toLowerCase();
  if (level === "easy") {
    const famous = rows.filter((row) => isNotableRow(row, bank));
    return famous.length ? famous : rows;
  }
  if (level === "hard") {
    return rows.filter((row) => !isNotableRow(row, bank));
  }
  return rows;
}

function uniqueValues(rows, getter) {
  const seen = new Set();
  const out = [];
  for (const row of rows) {
    const value = getter(row);
    if (value == null || value === "") continue;
    const key = String(value);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(value);
  }
  return out;
}

function distractors(values, correct, rand, n = 3) {
  const pool = values.filter((value) => String(value) !== String(correct));
  if (pool.length < n) return null;
  return shuffle(pool, rand).slice(0, n);
}

function wreckLink(slug) {
  return `/wreck/${slug}/`;
}

function finishQuestion(partial, rand) {
  const choices = partial.choices.map((choice) => String(choice));
  const answer = String(partial.answer);
  const unique = [];
  for (const choice of choices) {
    if (!unique.includes(choice)) unique.push(choice);
  }
  if (unique.length !== 4) return null;
  if (!unique.includes(answer)) return null;
  const shuffled = shuffle(unique, rand);
  return {
    id: partial.id,
    type: partial.type,
    prompt: partial.prompt,
    choices: shuffled,
    answerIndex: shuffled.indexOf(answer),
    explanation: partial.explanation,
    facts: partial.facts,
    links: partial.links,
    citation: partial.citation || null,
  };
}

function yearQuestion(row, pool, rand) {
  const year = knownYear(row);
  if (year == null) return null;
  const years = uniqueValues(pool, knownYear);
  const wrong = distractors(years, year, rand);
  if (!wrong) return null;
  const dateBit = row.date ? ` (date ${row.date})` : "";
  return finishQuestion(
    {
      id: `year:${row.slug}`,
      type: "year",
      prompt: `In which year did ${row.name} sink?`,
      choices: [year, ...wrong],
      answer: year,
      explanation: `The catalogue year for ${row.name} is ${formatYear(year)}${dateBit}. Undated, approximate, and range years are not used.`,
      facts: [{ field: "year", value: year, slug: row.slug }],
      links: [wreckLink(row.slug)],
    },
    rand,
  );
}

function seaQuestion(row, pool, rand) {
  const sea = seaValue(row);
  if (!isNamedSea(sea)) return null;
  const seas = uniqueValues(pool, (item) => {
    const value = seaValue(item);
    return isNamedSea(value) ? value : null;
  });
  const wrong = distractors(seas, sea, rand);
  if (!wrong) return null;
  return finishQuestion(
    {
      id: `sea:${row.slug}`,
      type: "sea",
      prompt: `In which named waters does the catalogue place ${row.name}?`,
      choices: [sea, ...wrong],
      answer: sea,
      explanation: `The catalogue sea value for ${row.name} is ${sea}. "international waters" and unnamed fragments are excluded.`,
      facts: [{ field: "sea", value: sea, slug: row.slug }],
      links: [wreckLink(row.slug)],
    },
    rand,
  );
}

function classQuestion(row, pool, rand) {
  const cls = classValue(row);
  if (!cls || CARGO_CLASSES.has(cls)) return null;
  const classes = uniqueValues(pool, classValue);
  const wrong = distractors(classes, cls, rand);
  if (!wrong) return null;
  return finishQuestion(
    {
      id: `cls:${row.slug}`,
      type: "cls",
      prompt: `Which catalogue vessel class is recorded for ${row.name}?`,
      choices: [cls, ...wrong],
      answer: cls,
      explanation: `The catalogue class for ${row.name} is ${cls}. Majority cargo answers are not used as the correct choice.`,
      facts: [{ field: "cls", value: cls, slug: row.slug }],
      links: [wreckLink(row.slug)],
    },
    rand,
  );
}

function deathsQuestion(row, pool, rand) {
  const deaths = knownIntegerDeaths(row);
  if (deaths == null) return null;
  const values = uniqueValues(pool, knownIntegerDeaths);
  const wrong = distractors(values, deaths, rand);
  if (!wrong) return null;
  return finishQuestion(
    {
      id: `deaths:${row.slug}`,
      type: "deaths",
      prompt: `How many deaths does the catalogue record for ${row.name}?`,
      choices: [deaths, ...wrong],
      answer: deaths,
      explanation: `The catalogue records ${deaths} deaths for ${row.name}. Unknown casualties are not treated as zero, and range values are excluded.`,
      facts: [{ field: "deaths", value: deaths, slug: row.slug }],
      links: [wreckLink(row.slug)],
    },
    rand,
  );
}

function regionQuestion(row, pool, rand) {
  const region = deriveRegion(row);
  if (!region) return null;
  const labels = uniqueValues(pool, (item) => {
    const found = deriveRegion(item);
    return found ? found.label : null;
  });
  const wrong = distractors(labels, region.label, rand);
  if (!wrong) return null;
  const derivedNote =
    region.source === "regionId"
      ? `Region comes from the index regionId "${region.id}".`
      : `Region is derived from catalogue coordinates (lat ${row.lat}, lon ${row.lon}) using labelled boxes.`;
  return finishQuestion(
    {
      id: `region:${row.slug}`,
      type: "region",
      prompt: `Which derived region contains ${row.name}?`,
      choices: [region.label, ...wrong],
      answer: region.label,
      explanation: `${derivedNote} This is a derived location label, not a catalogue country or cause field. ${row.name} maps to ${region.label}.`,
      facts: [
        { field: "region", value: region.label, slug: row.slug },
        { field: "lat", value: row.lat, slug: row.slug },
        { field: "lon", value: row.lon, slug: row.slug },
      ],
      links: [wreckLink(row.slug)],
    },
    rand,
  );
}

function sankFirstQuestion(pool, rand) {
  const dated = pool.filter((row) => knownYear(row) != null && row.name && row.slug);
  const byYear = new Map();
  for (const row of dated) {
    const year = knownYear(row);
    if (!byYear.has(year)) byYear.set(year, []);
    byYear.get(year).push(row);
  }
  const years = [...byYear.keys()];
  if (years.length < 4) return null;
  const chosenYears = shuffle(years, rand).slice(0, 4);
  const picked = chosenYears.map((year) => pick(byYear.get(year), rand));
  if (picked.some((row) => !row)) return null;
  const earliest = picked.reduce((best, row) =>
    knownYear(row) < knownYear(best) ? row : best,
  );
  const names = picked.map((row) => row.name);
  if (new Set(names).size !== 4) return null;
  const ordered = picked
    .slice()
    .sort((a, b) => knownYear(a) - knownYear(b))
    .map((row) => `${row.name} (${formatYear(knownYear(row))})`)
    .join(", ");
  return finishQuestion(
    {
      id: `sankFirst:${picked
        .map((row) => row.slug)
        .sort()
        .join("+")}`,
      type: "sankFirst",
      prompt: "Which of these wrecks sank first?",
      choices: names,
      answer: earliest.name,
      explanation: `All four catalogue years are known: ${ordered}. ${earliest.name} is the earliest.`,
      facts: picked.map((row) => ({
        field: "year",
        value: knownYear(row),
        slug: row.slug,
      })),
      links: picked.map((row) => wreckLink(row.slug)),
    },
    rand,
  );
}

const BUILDERS = {
  year: (pool, rand) => {
    const eligible = pool.filter((row) => knownYear(row) != null);
    return yearQuestion(pick(shuffle(eligible, rand), rand) || {}, pool, rand);
  },
  sea: (pool, rand) => {
    const eligible = pool.filter((row) => isNamedSea(seaValue(row)));
    return seaQuestion(pick(shuffle(eligible, rand), rand) || {}, pool, rand);
  },
  cls: (pool, rand) => {
    const eligible = pool.filter((row) => {
      const cls = classValue(row);
      return cls && !CARGO_CLASSES.has(cls);
    });
    return classQuestion(pick(shuffle(eligible, rand), rand) || {}, pool, rand);
  },
  deaths: (pool, rand) => {
    const eligible = pool.filter((row) => knownIntegerDeaths(row) != null);
    return deathsQuestion(pick(shuffle(eligible, rand), rand) || {}, pool, rand);
  },
  region: (pool, rand) => {
    const eligible = pool.filter((row) => deriveRegion(row));
    return regionQuestion(pick(shuffle(eligible, rand), rand) || {}, pool, rand);
  },
  sankFirst: (pool, rand) => sankFirstQuestion(pool, rand),
};

function factMatchesRow(row, fact) {
  if (!row || !fact) return false;
  if (fact.field === "year") return knownYear(row) === Number(fact.value);
  if (fact.field === "deaths") return knownIntegerDeaths(row) === Number(fact.value);
  if (fact.field === "cls") return classValue(row) === String(fact.value);
  if (fact.field === "sea") return seaValue(row) === String(fact.value);
  if (fact.field === "region") {
    const region = deriveRegion(row);
    return Boolean(region && region.label === String(fact.value));
  }
  if (fact.field === "lat") return Number(row.lat) === Number(fact.value);
  if (fact.field === "lon") return Number(row.lon) === Number(fact.value);
  if (fact.field === "name") return String(row.name) === String(fact.value);
  return false;
}

export function verifyQuestionAgainstIndex(index, question) {
  const errors = [];
  if (!question || !Array.isArray(question.choices) || question.choices.length !== 4) {
    errors.push("choices must contain 4 values");
    return { ok: false, errors };
  }
  const unique = new Set(question.choices.map(String));
  if (unique.size !== 4) errors.push("duplicate choices");
  if (
    typeof question.answerIndex !== "number" ||
    question.answerIndex < 0 ||
    question.answerIndex > 3
  ) {
    errors.push("answerIndex out of range");
  }
  const answer = question.choices[question.answerIndex];
  if (!Array.isArray(question.facts) || !question.facts.length) {
    errors.push("missing facts");
  }
  for (const fact of question.facts || []) {
    const row = rowBySlug(index, fact.slug);
    if (!row) {
      errors.push(`missing slug ${fact.slug}`);
      continue;
    }
    if (!factMatchesRow(row, fact)) {
      errors.push(`fact mismatch ${fact.slug} ${fact.field}`);
    }
  }
  if (question.type === "year") {
    const fact = (question.facts || []).find((item) => item.field === "year");
    if (!fact || String(fact.value) !== String(answer)) {
      errors.push("year answer does not match fact");
    }
    const sameYear = normalizeIndex(index).filter(
      (row) =>
        knownYear(row) === Number(answer) &&
        question.facts.some((factItem) => factItem.slug === row.slug),
    );
    if (!sameYear.length) errors.push("year answer not on subject row");
  }
  if (question.type === "sankFirst") {
    const years = (question.facts || [])
      .filter((fact) => fact.field === "year")
      .map((fact) => ({ slug: fact.slug, year: Number(fact.value) }));
    if (years.length !== 4) errors.push("sankFirst needs 4 year facts");
    const earliest = years.reduce(
      (best, item) => (item.year < best.year ? item : best),
      years[0] || { year: Infinity },
    );
    const earliestRow = rowBySlug(index, earliest.slug);
    if (!earliestRow || earliestRow.name !== answer) {
      errors.push("sankFirst answer is not the earliest year");
    }
    const yearSet = new Set(years.map((item) => item.year));
    if (yearSet.size !== 4) errors.push("sankFirst years must be distinct");
  }
  if (question.type === "deaths") {
    const fact = (question.facts || []).find((item) => item.field === "deaths");
    if (!fact || String(fact.value) !== String(answer)) {
      errors.push("deaths answer does not match fact");
    }
    const row = fact ? rowBySlug(index, fact.slug) : null;
    if (!row || deathsKind(row) !== "integer" || knownIntegerDeaths(row) == null) {
      errors.push("deaths question requires integer deathsKind");
    }
    if (!/^-?\d+$/.test(String(answer))) {
      errors.push("deaths answer is not an integer");
    }
  }
  if (question.type === "sea") {
    if (!isNamedSea(answer)) errors.push("sea answer is not a named sea");
    const fact = (question.facts || []).find((item) => item.field === "sea");
    if (!fact || String(fact.value) !== String(answer)) {
      errors.push("sea answer does not match fact");
    }
  }
  if (question.type === "cls") {
    if (CARGO_CLASSES.has(String(answer))) {
      errors.push("cargo majority class used as answer");
    }
    const fact = (question.facts || []).find((item) => item.field === "cls");
    if (!fact || String(fact.value) !== String(answer)) {
      errors.push("cls answer does not match fact");
    }
  }
  if (question.type === "region") {
    const fact = (question.facts || []).find((item) => item.field === "region");
    if (!fact || String(fact.value) !== String(answer)) {
      errors.push("region answer does not match fact");
    }
    if (!/derived/i.test(question.explanation || "")) {
      errors.push("region explanation must say derived");
    }
  }
  const alsoCorrect = question.choices.filter((choice, idx) => {
    if (idx === question.answerIndex) return false;
    if (question.type === "sankFirst") {
      const years = (question.facts || []).filter((fact) => fact.field === "year");
      const named = years
        .map((fact) => rowBySlug(index, fact.slug))
        .filter(Boolean);
      const earliest = named.reduce(
        (best, row) => (knownYear(row) < knownYear(best) ? row : best),
        named[0],
      );
      return earliest && choice === earliest.name;
    }
    return String(choice) === String(answer);
  });
  if (alsoCorrect.length) errors.push("duplicate correct choices");
  if (!Array.isArray(question.links) || !question.links.length) {
    errors.push("missing wreck links");
  }
  return { ok: errors.length === 0, errors };
}

function curatedToQuestion(item, index, rand) {
  if (!item || !Array.isArray(item.choices) || item.choices.length !== 4) {
    return null;
  }
  for (const fact of item.facts || []) {
    const row = rowBySlug(index, fact.slug);
    if (!row || !factMatchesRow(row, fact)) return null;
  }
  const question = finishQuestion(
    {
      id: item.id,
      type: item.type,
      prompt: item.prompt,
      choices: item.choices,
      answer: item.answer,
      explanation: item.explanation,
      facts: item.facts,
      links: item.links,
      citation: item.citation || null,
    },
    rand,
  );
  if (!question) return null;
  const verified = verifyQuestionAgainstIndex(index, question);
  return verified.ok ? question : null;
}

function curatedPool(index, difficulty, bank, rand) {
  const src = bank || attachedBank;
  if (!src || !Array.isArray(src.questions)) return [];
  const level = String(difficulty || "medium").toLowerCase();
  const out = [];
  for (const item of src.questions) {
    const levels = item.difficulty || ["easy", "medium", "hard"];
    if (!levels.includes(level)) continue;
    const question = curatedToQuestion(item, index, rand);
    if (question) out.push(question);
  }
  return out;
}

export function countAvailable(index, difficulty, bank) {
  const pool = difficultyPool(index, difficulty, bank);
  const years = uniqueValues(pool, knownYear);
  const seas = uniqueValues(pool, (row) => (isNamedSea(seaValue(row)) ? seaValue(row) : null));
  const classes = uniqueValues(pool, classValue);
  const deaths = uniqueValues(pool, knownIntegerDeaths);
  const regions = uniqueValues(pool, (row) => {
    const region = deriveRegion(row);
    return region ? region.label : null;
  });
  const yearRows = pool.filter((row) => knownYear(row) != null).length;
  const seaRows = pool.filter((row) => isNamedSea(seaValue(row))).length;
  const clsRows = pool.filter((row) => {
    const cls = classValue(row);
    return cls && !CARGO_CLASSES.has(cls);
  }).length;
  const deathRows = pool.filter((row) => knownIntegerDeaths(row) != null).length;
  const regionRows = pool.filter((row) => deriveRegion(row)).length;
  return {
    pool: pool.length,
    year: years.length >= 4 ? yearRows : 0,
    sea: seas.length >= 4 ? seaRows : 0,
    cls: classes.length >= 4 ? clsRows : 0,
    deaths: deaths.length >= 4 ? deathRows : 0,
    sankFirst: years.length >= 4 ? yearRows : 0,
    region: regions.length >= 4 ? regionRows : 0,
  };
}

/**
 * @param {object|array} index expansion index or row array
 * @param {string} difficulty easy | medium | hard
 * @param {string|number} seed
 * @returns {{ questions: object[] }}
 */
export function buildQuiz(index, difficulty, seed) {
  const rand = mulberry32(hashSeed(`${difficulty}::${seed}`));
  const pool = difficultyPool(index, difficulty, attachedBank);
  const questions = [];
  const used = new Set();

  const curated = shuffle(curatedPool(index, difficulty, attachedBank, rand), rand);
  const curatedTake = String(difficulty).toLowerCase() === "hard" ? 0 : Math.min(2, curated.length);
  for (const question of curated.slice(0, curatedTake)) {
    if (used.has(question.id)) continue;
    questions.push(question);
    used.add(question.id);
  }

  const typeOrder = shuffle(QUESTION_TYPES, rand);
  let guard = 0;
  while (questions.length < QUIZ_LENGTH && guard < 80) {
    guard += 1;
    const type = typeOrder[(questions.length + guard) % typeOrder.length];
    const built = BUILDERS[type](pool, rand);
    if (!built || used.has(built.id)) continue;
    const verified = verifyQuestionAgainstIndex(index, built);
    if (!verified.ok) continue;
    questions.push(built);
    used.add(built.id);
  }

  return { questions };
}
