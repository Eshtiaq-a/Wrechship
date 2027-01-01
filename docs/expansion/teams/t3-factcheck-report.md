# T3 fact-check report

Independent check of historian research for `titanic`, `wilhelm-gustloff`, `lusitania`, `estonia`, and `dona-paz`. Every cited URL was fetched (curl, or WebFetch when curl received HTTP 403). Catalogue fields were compared with `data/incidents.js` and `data/notable_histories.json`. Historian files were not edited.

Access date: 2027-01-01. Research files remain `factCheck.status: pending`.

## Totals

| Story | Items | Pass | Fix | Fail | Unverifiable |
|---|---:|---:|---:|---:|---:|
| titanic | 30 | 25 | 5 | 0 | 0 |
| wilhelm-gustloff | 26 | 21 | 5 | 0 | 0 |
| lusitania | 27 | 22 | 5 | 0 | 0 |
| estonia | 25 | 22 | 3 | 0 | 0 |
| dona-paz | 21 | 16 | 5 | 0 | 0 |
| **All** | **129** | **106** | **23** | **0** | **0** |

Per-item verdicts: `data/expansion/stories/verification/<slug>.json`.

## Catalogue links

| Story | Catalogue name | incidents.js index | Deaths | Match |
|---|---|---:|---:|---|
| titanic | RMS Titanic | 0 | 1500 | exact |
| wilhelm-gustloff | MV Wilhelm Gustloff | 2 | 9343 | exact |
| lusitania | RMS Lusitania | 127 | 1198 | exact |
| estonia | MS Estonia | 87 | 852 | exact |
| dona-paz | MV Doña Paz | 82 | 4386 | exact |

Estonia: the story links to slug `estonia` / live page **MS Estonia** (index 87: date `1994-09-28`, ferry, `59.38, 21.69`, sea `Baltic Sea, between Estonia and Sweden`). A second catalogue record is name **Estonia** (index 548, live slug `estonia-2`: date `28 September 1994`, cargo, `59.383, 21.7`, sea `international waters`). Both list deaths 852. The historian identified the canonical row correctly and listed the duplicate as related.

Casualty conflicts are written as attributed ranges in the research files (Titanic 1,490 / 1,500 / 1,517; Gustloff 9,000 / 9,343 / duplicate 9,400; Doña Paz 1,600 / 1,840 / 2,000+ / 4,363 / catalogue 4,386). Lusitania Americans: catalogue and Britannica 128 vs Mersey 124 American passengers perished.

## Top issues

1. **Doña Paz BMI quotes are reconstructed.** The PCG list PDF contains 1,827 / 13 / 1,840 dead or missing and 24 / 2 / 26 survivors, BMI-653-87, 20 Dec. 1987, 22 Mar 1988, and Tablas Strait. The historian quotes join those cells with `|`. That string is not on the PDF. Verdict `fix` on `dona-casualties-range`, `dona-geo`, and `dona-ev-bmi`.
2. **Quotes that do not support the claim, while the same page does.** Gustloff departure (`gustloff-ev-depart`) cites the torpedo sentence, not the Gotenhafen–Kiel sentence. Titanic collision (`titanic-ev-collision`) states findings 11.45 p.m. without quoting that time. Titanic Carpathia event (`titanic-ev-carpathia`) states 4.10 without quoting it. Lusitania flag (`lusitania-flag`) cites the torpedo-cause sentence, not the Liverpool heading. Lusitania blame (`lusitania-int-blame`) quotes finding 20 only; finding 21 clears the owners. Estonia cause (`estonia-int-cause`) quotes lock failure only; the findings page also has ramp opening and car-deck flooding. Estonia geo (`estonia-geo`) states 85 m / 74 m without a quote.
3. **Wrong sentence attached.** `gustloff-int-warcrime` cites a Britannica survivors sentence; the war-crime sentence is on the same page. `gustloff-int-deadliest` cites an NDR deaths sentence; the ranking sentence is on the same page. `dona-operator` cites a UPI Vector-fault sentence; ownership is in a later UPI sentence and in the Lawphil quote. `dona-int-deadliest` cites the catalogue blurb, which does not contain the ranking; `incidents.js` desc does.
4. **Related-item claims go beyond the wreck-page blurb.** Several related catalogue rows exist and match, but the claim adds inquiry, Britannica, NDR, or JAIC statements that are not in the cited quote (`titanic-rel-carpathia`, `titanic-rel-hmhs-britannic`, `titanic-rel-empress-of-ireland`, `wilhelm-gustloff-rel-general-von-steuben`, `wilhelm-gustloff-rel-thielbek`, `lusitania-rel-carpathia`, `lusitania-rel-empress-of-ireland`, `estonia-rel-herald-of-free-enterprise`). `lusitania-sub-unidentified` correctly notes the Mersey finding that the submarine was not identified; the U-20 name is in the catalogue description, not in the cited wreck blurb.
5. **Fetch blocks.** curl HTTP 403: Britannica Titanic and Lusitania, Britannica Kids Titanic and Gustloff, Deutsche Digitale Bibliothek, UPI. WebFetch retrieved those pages, so the quotes were checked and not marked unverifiable.

No item was marked `fail`. No fabricated death toll was found in the sourced casualty items. Interpretation items are labelled `kind: interpretation` with `held_by`.

## Fetch notes

- Inquiry transcripts (`titanicinquiry.org`), JAIC (`onse.fi`), SHK, NOAA, GOV.UK, IMO, National Archives, Senate, NDR, MDR, Lawphil, LA Times, Wikipedia Doña Paz, Irish Lusitania PDF, GMA BMI PDF, and wreckship.me pages returned HTTP 200 to curl.
- NDR fact-box labels use `Bauwerft: Blohm + Voss` without spaces around the colon. Historian quotes inserted spaces. Treated as trivial punctuation; those items pass.
