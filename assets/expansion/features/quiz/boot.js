/**
 * Page boot for /quiz/. Load order is handled by index.html scripts.
 * This module fetches the index and bank, then mounts the UI.
 */

import { loadIndex } from "../../data.js";
import { applySeo } from "./seo.js";
import { mountQuiz } from "./ui.js";

const BANK_URL = "/data/expansion/quiz/bank.json";

async function loadBank() {
  const response = await fetch(BANK_URL, { credentials: "same-origin" });
  if (!response.ok) throw new Error(`HTTP ${response.status} for quiz bank`);
  return response.json();
}

async function boot() {
  applySeo(document);
  const root = document.getElementById("quiz-app");
  if (!root) return;
  try {
    const [index, bank] = await Promise.all([loadIndex(), loadBank()]);
    mountQuiz(root, { index, bank });
  } catch (error) {
    mountQuiz(root, { error: error instanceof Error ? error.message : String(error) });
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", boot);
} else {
  boot();
}
