/**
 * Honest WebPage / CollectionPage JSON-LD for /timeline/.
 * No Event markup and no auto-generated historical events.
 */

import { TIMELINE_COPY } from "./copy.js";

export const TIMELINE_CANONICAL = "https://www.wreckship.me/timeline/";

export function timelineJsonLd() {
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "WebPage",
        "@id": "https://www.wreckship.me/timeline/#page",
        url: TIMELINE_CANONICAL,
        name: TIMELINE_COPY.title,
        description: TIMELINE_COPY.description,
        isPartOf: {
          "@type": "WebSite",
          name: "Wreckship",
          url: "https://www.wreckship.me/",
        },
      },
      {
        "@type": "CollectionPage",
        "@id": "https://www.wreckship.me/timeline/#collection",
        url: TIMELINE_CANONICAL,
        name: TIMELINE_COPY.h1,
        description: TIMELINE_COPY.description,
        isPartOf: { "@id": "https://www.wreckship.me/timeline/#page" },
      },
      {
        "@type": "BreadcrumbList",
        itemListElement: [
          { "@type": "ListItem", position: 1, name: "Home", item: "https://www.wreckship.me/" },
          { "@type": "ListItem", position: 2, name: "Timeline", item: TIMELINE_CANONICAL },
        ],
      },
    ],
  };
}

export function timelineSeo() {
  return {
    title: TIMELINE_COPY.title,
    description: TIMELINE_COPY.description,
    canonical: TIMELINE_CANONICAL,
    jsonLd: timelineJsonLd(),
  };
}
