/**
 * Discover page SEO constants and JSON-LD. Canonical host is wreckship.me.
 * CollectionPage describes the catalogue browser; it does not invent fields.
 *
 * @module assets/expansion/features/discover/seo
 */

export const CANONICAL = "https://www.wreckship.me/discover/";
export const TITLE = "Discover shipwrecks — filter 20,938 catalogue records | Wreckship";
export const DESCRIPTION =
  "Search and filter 20,938 documented shipwrecks by name, year, period, vessel class, recorded casualties, sea, region, and ocean. Unknown stays Unknown.";

export const INTERNAL_LINKS = Object.freeze([
  { href: "/globe/", label: "Interactive 3D globe" },
  { href: "/year/", label: "Browse by year" },
  { href: "/category/", label: "Browse by category" },
  { href: "/places/", label: "Browse by place" },
  { href: "/explore/", label: "Explore collections" },
  { href: "/compare/", label: "Compare wrecks" },
]);

/**
 * Honest CollectionPage JSON-LD for /discover/.
 *
 * @param {number} [n]
 * @returns {object}
 */
export function collectionJsonLd(n = 20938) {
  return {
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    "@id": CANONICAL + "#page",
    url: CANONICAL,
    name: TITLE,
    description: DESCRIPTION,
    isPartOf: {
      "@type": "WebSite",
      "@id": "https://www.wreckship.me/#site",
      name: "Wreckship",
      url: "https://www.wreckship.me/",
    },
    about: {
      "@type": "Thing",
      name: "Shipwreck catalogue",
      description:
        "Filterable index of documented shipwrecks. Cause, conflict, and disaster category are not catalogue fields.",
    },
    mainEntity: {
      "@type": "ItemList",
      numberOfItems: n,
      itemListOrder: "https://schema.org/ItemListUnordered",
    },
  };
}

/**
 * Apply title, description, and canonical on a document. Safe if nodes exist.
 *
 * @param {Document} doc
 */
export function applyDiscoverSeo(doc) {
  if (!doc) return;
  doc.title = TITLE;
  const desc = doc.querySelector('meta[name="description"]');
  if (desc) desc.setAttribute("content", DESCRIPTION);
  let canonical = doc.querySelector('link[rel="canonical"]');
  if (!canonical) {
    canonical = doc.createElement("link");
    canonical.setAttribute("rel", "canonical");
    doc.head.appendChild(canonical);
  }
  canonical.setAttribute("href", CANONICAL);
}
