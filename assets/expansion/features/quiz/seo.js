/**
 * Honest Quiz / WebPage JSON-LD for /quiz/. No invented ratings or player counts.
 */

import { CANONICAL } from "./url.js";
import { COPY } from "./copy.js";

export const PAGE_TITLE = "Knowledge Challenge — Wreckship shipwreck quiz";
export const PAGE_DESCRIPTION =
  "Ten-question shipwreck quiz from known Wreckship catalogue fields. Easy, medium, or hard. Unknown casualties stay unknown. No account required.";

/**
 * @returns {object}
 */
export function quizJsonLd() {
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "WebPage",
        "@id": `${CANONICAL}#page`,
        url: CANONICAL,
        name: PAGE_TITLE,
        description: PAGE_DESCRIPTION,
        isPartOf: { "@id": "https://www.wreckship.me/#site" },
        about: { "@id": `${CANONICAL}#quiz` },
        breadcrumb: { "@id": `${CANONICAL}#breadcrumb` },
      },
      {
        "@type": "Quiz",
        "@id": `${CANONICAL}#quiz`,
        name: "Wreckship Knowledge Challenge",
        url: CANONICAL,
        description: COPY.lead,
        educationalLevel: "easy, medium, hard",
        learningResourceType: "Quiz",
        isAccessibleForFree: true,
        inLanguage: "en",
        publisher: { "@id": "https://www.wreckship.me/#org" },
        about: {
          "@type": "Dataset",
          name: "Wreckship shipwreck catalogue",
          url: "https://www.wreckship.me/",
        },
      },
      {
        "@type": "BreadcrumbList",
        "@id": `${CANONICAL}#breadcrumb`,
        itemListElement: [
          { "@type": "ListItem", position: 1, name: "Home", item: "https://www.wreckship.me/" },
          { "@type": "ListItem", position: 2, name: "Knowledge Challenge", item: CANONICAL },
        ],
      },
      {
        "@type": "Organization",
        "@id": "https://www.wreckship.me/#org",
        name: "Wreckship",
        url: "https://www.wreckship.me/",
      },
    ],
  };
}

/**
 * Apply document title and description when the module boots.
 *
 * @param {Document} [doc]
 */
export function applySeo(doc = document) {
  if (!doc) return;
  doc.title = PAGE_TITLE;
  const desc = doc.querySelector('meta[name="description"]');
  if (desc) desc.setAttribute("content", PAGE_DESCRIPTION);
  const canonical = doc.querySelector('link[rel="canonical"]');
  if (canonical) canonical.setAttribute("href", CANONICAL);
}
