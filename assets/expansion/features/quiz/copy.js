/**
 * T7 Knowledge Challenge copy. Honest catalogue language only.
 * Unknown stays unknown. No country, cause, or conflict claims.
 */

export const COPY = {
  kicker: "Knowledge Challenge",
  title: "How well do you know the wreck catalogue?",
  lead:
    "Ten questions drawn from known Wreckship fields: year, named sea, vessel class, integer deaths, and a derived region. Unknown years and unknown casualties stay out of the round.",
  honesty:
    "A missing casualty figure is not zero. Range and text death figures are never used as quiz answers. Region labels are derived from the index, not a catalogue country.",
  pickDifficulty: "Choose a difficulty",
  easy: "Easy",
  easyHint: "Notable and deadliest wrecks",
  medium: "Medium",
  mediumHint: "The full catalogue index",
  hard: "Hard",
  hardHint: "Wrecks outside the notable lists",
  start: "Start round",
  loading: "Loading the catalogue index…",
  loadError: "The catalogue index could not be loaded. Try again in a moment.",
  emptyPool: "This difficulty could not fill an honest round from known fields.",
  questionOf: (n, total) => `Question ${n} of ${total}`,
  progressLabel: "Round progress",
  keysHint: "Keys 1–4 choose an answer. Enter or Space continues.",
  correct: "Correct.",
  incorrect: "Not this time.",
  explanation: "Explanation",
  factSource: "Fact source",
  catalogueField: "Catalogue field",
  citation: "Quoted source",
  wreckLink: "Open the wreck page",
  storyPending: "Story pages are not published yet, so this link opens the wreck record.",
  next: "Next question",
  seeScore: "See score",
  scoreTitle: "Round complete",
  scoreLine: (score, total) => `${score} of ${total} correct`,
  bestLine: (best) => `Best on this device: ${best}`,
  noBest: "No best score stored on this device yet.",
  playAgain: "Play again",
  share: "Copy result link",
  copied: "Result link copied. It holds difficulty, seed, and score only.",
  shareHint: "The link stores difficulty, seed, and score. No name or account.",
  sharedRound: "Shared round",
  replayShared: "Play this seed",
  difficultyLabel: {
    easy: "Easy",
    medium: "Medium",
    hard: "Hard",
  },
  sourceIndex: "Wreckship expansion index",
  sourceBank: "Curated quiz bank, checked against the index",
  derivedRegion: "Derived region",
  recordedZero: "Recorded zero deaths",
  internalHeading: "Keep exploring",
  noscript:
    "The Knowledge Challenge needs JavaScript to draw a seeded round from the catalogue index. The notes on this page still describe how questions are chosen.",
};

export const INTERNAL_LINKS = [
  { href: "/", label: "Home" },
  { href: "/globe/", label: "3D globe" },
  { href: "/explore/", label: "Collections" },
  { href: "/deadliest/", label: "Deadliest wrecks" },
  { href: "/wreck/titanic/", label: "RMS Titanic" },
  { href: "/wreck/lusitania/", label: "RMS Lusitania" },
  { href: "/wreck/wilhelm-gustloff/", label: "MV Wilhelm Gustloff" },
  { href: "/about/", label: "About the catalogue" },
  { href: "/attribution/", label: "Attribution" },
];
