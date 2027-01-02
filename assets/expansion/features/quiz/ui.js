/**
 * T7 Knowledge Challenge UI. One question at a time, four tap targets,
 * instant sourced feedback, local best score, shareable result URL.
 */

import { deathsKind, getBySlug, normalizeIndex } from "../../data.js";
import { safeUrl } from "../../escape.js";
import {
  buildQuiz,
  knownIntegerDeaths,
  setQuizBank,
  verifyQuestionAgainstIndex,
} from "./query.js";
import { COPY } from "./copy.js";
import {
  freshSeed,
  parseDifficulty,
  readBestScores,
  readQuizSearch,
  shareUrl,
  writeBestScore,
  writeQuizSearch,
} from "./url.js";

export const STORY_SLUGS = Object.freeze([
  "titanic",
  "wilhelm-gustloff",
  "lusitania",
  "estonia",
  "dona-paz",
]);

/** Flip when T3 publishes /stories/<slug>/. Until then wreck pages stay the source. */
export const STORIES_LIVE = false;

const ROUND = 10;

function kit() {
  return globalThis.WreckshipUI || null;
}

function reducedMotion() {
  const ui = kit();
  if (ui && typeof ui.prefersReducedMotion === "function") return ui.prefersReducedMotion();
  return globalThis.matchMedia && globalThis.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function storage() {
  try {
    return globalThis.localStorage || null;
  } catch {
    return null;
  }
}

/**
 * @param {string} slug
 * @returns {string}
 */
export function factHref(slug) {
  if (STORIES_LIVE && STORY_SLUGS.includes(slug)) return `/stories/${slug}/`;
  return `/wreck/${slug}/`;
}

function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

function el(tag, attrs, children) {
  const ui = kit();
  if (ui && typeof ui.el === "function") return ui.el(tag, attrs, children);
  const node = document.createElement(tag);
  if (attrs) {
    for (const [key, val] of Object.entries(attrs)) {
      if (val == null || val === false) continue;
      if (key === "class") node.setAttribute("class", String(val));
      else if (key === "text") node.textContent = String(val);
      else if (val === true) node.setAttribute(key, "");
      else node.setAttribute(key, String(val));
    }
  }
  const list = children == null ? [] : Array.isArray(children) ? children : [children];
  for (const child of list) {
    if (child == null || child === false) continue;
    node.appendChild(typeof child === "object" ? child : document.createTextNode(String(child)));
  }
  return node;
}

function setLive(node, text) {
  if (!node) return;
  node.textContent = text;
}

function factLine(index, fact) {
  const row = getBySlug(index, fact.slug);
  const name = row && row.name ? row.name : fact.slug;
  const field = fact.field === "region" ? COPY.derivedRegion : fact.field;
  let value = fact.value;
  if (fact.field === "deaths" && row && deathsKind(row) === "integer" && knownIntegerDeaths(row) === 0) {
    value = `${fact.value} (${COPY.recordedZero})`;
  }
  return `${name}: ${field} = ${value}`;
}

function sourceLine(question) {
  if (question.citation && question.citation.quote) {
    return `${COPY.citation}: ${question.citation.source || COPY.sourceBank}. “${question.citation.quote}”`;
  }
  return COPY.sourceIndex;
}

/**
 * @param {HTMLElement} root
 * @param {{ index?: object, bank?: object, error?: string }} payload
 */
export function mountQuiz(root, payload) {
  if (!root) return;
  clear(root);

  const live = document.getElementById("quiz-live");
  const state = {
    index: null,
    bank: payload && payload.bank,
    difficulty: "medium",
    seed: "",
    questions: [],
    cursor: 0,
    score: 0,
    locked: false,
    picked: null,
  };

  if (payload && payload.error) {
    root.appendChild(el("p", { class: "quiz-meta", text: COPY.loadError }));
    setLive(live, COPY.loadError);
    publish(state);
    return;
  }

  try {
    state.index = payload.index && payload.index.rows
      ? payload.index
      : normalizeIndex(payload.index);
  } catch (error) {
    root.appendChild(el("p", { class: "quiz-meta", text: COPY.loadError }));
    setLive(live, COPY.loadError);
    publish(state);
    return;
  }

  if (state.bank) setQuizBank(state.bank);

  const search = readQuizSearch(globalThis.location ? globalThis.location.search : "");
  if (search.d) state.difficulty = search.d;

  const shell = el("div", { class: "quiz-shell" });
  root.appendChild(shell);

  function syncUrl(extra) {
    if (!globalThis.history || !globalThis.location) return;
    const next = writeQuizSearch({
      d: state.difficulty,
      seed: state.seed || undefined,
      score: extra && extra.score != null ? extra.score : undefined,
    });
    const path = `${globalThis.location.pathname}${next}`;
    globalThis.history.replaceState(null, "", path);
  }

  function startRound(seed, difficulty) {
    state.difficulty = parseDifficulty(difficulty) || "medium";
    state.seed = seed || freshSeed();
    const built = buildQuiz(state.index, state.difficulty, state.seed);
    state.questions = (built.questions || []).filter((question) => {
      const verified = verifyQuestionAgainstIndex(state.index, question);
      if (!verified.ok) return false;
      if (question.type === "deaths") {
        const fact = (question.facts || []).find((item) => item.field === "deaths");
        const row = fact ? getBySlug(state.index, fact.slug) : null;
        return Boolean(row && deathsKind(row) === "integer" && knownIntegerDeaths(row) != null);
      }
      return true;
    });
    state.cursor = 0;
    state.score = 0;
    state.locked = false;
    state.picked = null;
    syncUrl();
    if (!state.questions.length) {
      renderEmpty();
      return;
    }
    renderQuestion();
  }

  function renderPicker(shared) {
    clear(shell);
    const best = readBestScores(storage());
    const panel = el("section", { class: "quiz-stage", "aria-labelledby": "quiz-diff-heading" });
    panel.appendChild(el("h2", { id: "quiz-diff-heading", class: "wx-panel-title", text: COPY.pickDifficulty }));
    const group = el("div", { class: "quiz-diff", role: "group", "aria-label": COPY.pickDifficulty });
    for (const level of ["easy", "medium", "hard"]) {
      const btn = el("button", {
        type: "button",
        class: "quiz-diff-btn",
        "aria-pressed": state.difficulty === level ? "true" : "false",
        "data-difficulty": level,
      }, [
        el("strong", { text: COPY[level] }),
        el("span", { text: COPY[`${level}Hint`] }),
      ]);
      btn.addEventListener("click", () => {
        state.difficulty = level;
        renderPicker(shared);
      });
      group.appendChild(btn);
    }
    panel.appendChild(group);
    const bestText =
      best[state.difficulty] == null ? COPY.noBest : COPY.bestLine(best[state.difficulty]);
    panel.appendChild(el("p", { class: "quiz-best", text: bestText }));
    const actions = el("div", { class: "quiz-actions" });
    const start = el("button", { type: "button", class: "wx-btn wx-btn-primary", text: COPY.start });
    start.addEventListener("click", () => startRound(freshSeed(), state.difficulty));
    actions.appendChild(start);
    if (shared && shared.seed) {
      const replay = el("button", {
        type: "button",
        class: "wx-btn wx-btn-secondary",
        text: COPY.replayShared,
      });
      replay.addEventListener("click", () => startRound(shared.seed, shared.d || state.difficulty));
      actions.appendChild(replay);
    }
    panel.appendChild(actions);
    panel.appendChild(el("p", { class: "quiz-meta", text: COPY.keysHint }));
    shell.appendChild(panel);
    setLive(live, COPY.pickDifficulty);
    publish(state);
  }

  function renderEmpty() {
    clear(shell);
    shell.appendChild(el("p", { class: "quiz-meta", text: COPY.emptyPool }));
    const again = el("button", { type: "button", class: "wx-btn wx-btn-secondary", text: COPY.playAgain });
    again.addEventListener("click", () => renderPicker());
    shell.appendChild(again);
    setLive(live, COPY.emptyPool);
    publish(state);
  }

  function renderQuestion() {
    clear(shell);
    const question = state.questions[state.cursor];
    const total = state.questions.length;
    const wrap = el("div", { class: "wx-progress-wrap" });
    wrap.appendChild(
      el("div", { class: "wx-progress-label" }, [
        el("span", { id: "quiz-progress-label", text: COPY.progressLabel }),
        el("span", { text: COPY.questionOf(state.cursor + 1, total) }),
      ]),
    );
    const track = el("div", {
      class: "wx-progress-track",
      role: "progressbar",
      "aria-labelledby": "quiz-progress-label",
      "aria-valuemin": "0",
      "aria-valuemax": String(total),
      "aria-valuenow": String(state.cursor),
    }, [el("span", { class: "wx-progress-fill" })]);
    wrap.appendChild(track);
    shell.appendChild(wrap);
    const ui = kit();
    if (ui && typeof ui.setProgress === "function") ui.setProgress(track, state.cursor, total);

    const stage = el("section", {
      class: "quiz-stage",
      "data-question-id": question.id,
      "data-answer-index": String(question.answerIndex),
      "data-question-type": question.type || "",
    });
    stage.appendChild(el("h2", { class: "quiz-prompt", id: "quiz-prompt", text: question.prompt }));
    const choices = el("div", {
      class: "quiz-choices",
      role: "group",
      "aria-labelledby": "quiz-prompt",
    });
    question.choices.forEach((choice, idx) => {
      const label =
        question.type === "year" && typeof choice === "number"
          ? (choice < 0 ? `${Math.abs(choice)} BCE` : String(choice))
          : String(choice);
      const btn = el("button", {
        type: "button",
        class: reducedMotion() ? "quiz-choice" : "quiz-choice is-enter",
        "data-choice-index": String(idx),
        "data-choice-value": String(choice),
      }, [el("kbd", { text: String(idx + 1) }), el("span", { text: label })]);
      btn.addEventListener("click", () => choose(idx));
      choices.appendChild(btn);
    });
    stage.appendChild(choices);

    const feedback = el("div", {
      class: "quiz-feedback",
      id: "quiz-feedback",
      hidden: true,
    });
    stage.appendChild(feedback);
    shell.appendChild(stage);
    const first = choices.querySelector("button");
    if (first) first.focus();
    setLive(live, `${COPY.questionOf(state.cursor + 1, total)}. ${question.prompt}`);
    publish(state, question);
  }

  function choose(idx) {
    if (state.locked) return;
    const question = state.questions[state.cursor];
    if (!question) return;
    state.locked = true;
    state.picked = idx;
    const correct = idx === question.answerIndex;
    if (correct) state.score += 1;

    const buttons = root.querySelectorAll(".quiz-choice");
    buttons.forEach((btn, i) => {
      btn.disabled = true;
      if (i === question.answerIndex) btn.setAttribute("data-state", correct && i === idx ? "correct" : "answer");
      if (i === idx && !correct) btn.setAttribute("data-state", "wrong");
      if (i === idx && correct) btn.setAttribute("data-state", "correct");
    });

    const feedback = document.getElementById("quiz-feedback");
    if (feedback) {
      feedback.hidden = false;
      clear(feedback);
      feedback.appendChild(
        el("p", { class: "quiz-verdict", text: correct ? COPY.correct : COPY.incorrect }),
      );
      feedback.appendChild(el("p", { text: question.explanation }));
      feedback.appendChild(el("p", { class: "quiz-meta", text: `${COPY.factSource}: ${sourceLine(question)}` }));
      const facts = el("ul", { class: "quiz-facts" });
      for (const fact of question.facts || []) {
        facts.appendChild(el("li", { text: factLine(state.index, fact) }));
      }
      feedback.appendChild(el("p", { class: "quiz-meta", text: COPY.catalogueField }));
      feedback.appendChild(facts);
      const links = el("ul", { class: "quiz-links" });
      const slugs = [...new Set((question.facts || []).map((fact) => fact.slug).filter(Boolean))];
      for (const slug of slugs) {
        const href = safeUrl(factHref(slug));
        if (!href) continue;
        const item = el("li");
        item.appendChild(el("a", { href, text: `${COPY.wreckLink}: ${slug}` }));
        links.appendChild(item);
      }
      feedback.appendChild(links);
      if (!STORIES_LIVE && slugs.some((slug) => STORY_SLUGS.includes(slug))) {
        feedback.appendChild(el("p", { class: "quiz-meta", text: COPY.storyPending }));
      }
      const next = el("button", {
        type: "button",
        class: "wx-btn wx-btn-primary",
        id: "quiz-next",
        text: state.cursor + 1 >= state.questions.length ? COPY.seeScore : COPY.next,
      });
      next.addEventListener("click", advance);
      const actions = el("div", { class: "quiz-actions" }, [next]);
      feedback.appendChild(actions);
      next.focus();
      feedback.scrollIntoView({ block: "nearest", behavior: reducedMotion() ? "auto" : "smooth" });
    }

    const ui = kit();
    const track = root.querySelector(".wx-progress-track");
    if (ui && track) ui.setProgress(track, state.cursor + 1, state.questions.length);
    setLive(
      live,
      `${correct ? COPY.correct : COPY.incorrect} ${question.explanation}`,
    );
    publish(state, question);
  }

  function advance() {
    if (!state.locked) return;
    if (state.cursor + 1 >= state.questions.length) {
      finish();
      return;
    }
    state.cursor += 1;
    state.locked = false;
    state.picked = null;
    renderQuestion();
  }

  function finish(sharedScore) {
    const total = state.questions.length || ROUND;
    const score = sharedScore != null ? sharedScore : state.score;
    const best =
      sharedScore != null
        ? readBestScores(storage())
        : writeBestScore(storage(), state.difficulty, score);
    syncUrl({ score });
    clear(shell);
    const stage = el("section", {
      class: reducedMotion() ? "quiz-stage quiz-score" : "quiz-stage quiz-score is-celebrate",
      "aria-labelledby": "quiz-score-heading",
    });
    stage.appendChild(el("h2", { id: "quiz-score-heading", class: "wx-panel-title", text: COPY.scoreTitle }));
    stage.appendChild(el("p", { class: "quiz-score-num", text: COPY.scoreLine(score, total) }));
    stage.appendChild(
      el("p", {
        class: "quiz-best",
        text: best[state.difficulty] == null ? COPY.noBest : COPY.bestLine(best[state.difficulty]),
      }),
    );
    stage.appendChild(el("p", { class: "quiz-meta", text: COPY.shareHint }));
    const actions = el("div", { class: "quiz-actions" });
    const again = el("button", { type: "button", class: "wx-btn wx-btn-primary", text: COPY.playAgain });
    again.addEventListener("click", () => {
      state.seed = "";
      renderPicker();
    });
    const share = el("button", { type: "button", class: "wx-btn wx-btn-secondary", text: COPY.share });
    share.addEventListener("click", async () => {
      const url = shareUrl(
        { d: state.difficulty, seed: state.seed, score },
        globalThis.location ? globalThis.location.origin : "https://www.wreckship.me",
      );
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(url);
        }
        setLive(live, COPY.copied);
      } catch {
        setLive(live, url);
      }
    });
    actions.appendChild(again);
    actions.appendChild(share);
    stage.appendChild(actions);
    shell.appendChild(stage);
    again.focus();
    setLive(live, `${COPY.scoreTitle}. ${COPY.scoreLine(score, total)}`);
    publish(state);
  }

  function onKey(event) {
    if (event.defaultPrevented) return;
    const tag = event.target && event.target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (!state.questions.length) return;
    if (!state.locked && /^[1-4]$/.test(event.key)) {
      event.preventDefault();
      choose(Number(event.key) - 1);
      return;
    }
    if (state.locked && (event.key === "Enter" || event.key === " ")) {
      if (event.target && event.target.id === "quiz-next") return;
      if (tag === "BUTTON" || tag === "A") return;
      event.preventDefault();
      advance();
    }
  }

  document.addEventListener("keydown", onKey);

  if (search.d && search.seed && search.score != null) {
    state.difficulty = search.d;
    state.seed = search.seed;
    const built = buildQuiz(state.index, state.difficulty, state.seed);
    state.questions = built.questions || [];
    finish(search.score);
  } else if (search.d && search.seed) {
    startRound(search.seed, search.d);
  } else {
    renderPicker(search);
  }

  function publish(current, question) {
    globalThis.WreckshipQuiz = {
      difficulty: current.difficulty,
      seed: current.seed,
      score: current.score,
      cursor: current.cursor,
      questions: current.questions,
      question: question || current.questions[current.cursor] || null,
      indexN: current.index && current.index.n,
    };
  }
}
