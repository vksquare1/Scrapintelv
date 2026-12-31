# ScrapIntel V15 — approved-design restoration
31 December 2026 | Local functional fixture / hosted static preview | Product owner visual sign-off pending.

## Change control
V13 is the visual baseline. Preserve its approved layout, typography, images, palette, page hierarchy and role navigation. Future engineering changes must not replace the approved design without founder approval; document any necessary exception and compare against the baseline. V14 remains the functional baseline. Restore V13 presentation, not legacy inline JS, iframe, unsafe data behaviour or simulated security. No new media.

| Area | Decision | Evidence |
|---|---|---|
| Website | Adapt V13's original gradient, header, navigation, hero geometry, original headline, 5-item trust bar, split corridor/metal section, three cards, distinct page heroes, workflow timeline, footer | Source inspection and actual desktop V13/V15 screenshots compared in browser. Original hero and three home metal photos identified by SHA-256; original files retained. |
| Platform | Adapt V13 sidebar, role selector, icons, role-specific titles and KPI/checklist panels, two-column listing cards; retain functional V14 actions | Seller, buyer, inspector and admin browser workflows tested. No duplicate legacy iframe, no fake global undo buttons; draft undo/redo remains record-specific. |
| Domain/API/DB | Retain V14; only the domain version constant/comment updated | Server and providers byte-identical to V14. Same local SQLite schema, browser storage keys, service fees and action payloads. |
| Preferences | Adapt common V14 dictionary with all new UI keys in EN/DE/HI; restore shared global settings dialog | Browser German, Hindi, INR, dark and reset verified; all locale pages rendered by automated stub test. |
| Hosted experience | Static fixture only, independent of local HTTP backend | No real API, payments or provider activation. |

## QA results
Node 24.24.0: 14/14 automated tests passed (including HTTP/SQLite, negative ownership/validation, report immutability, local fixture persistence, reset, entitlement, CSV/XLSX, EN/DE/HI DOM-stub render). npm run check and npm run build passed. Added UI markup regression assertions for V13-style hero, trust strip, metal split, footer, sidebar, dashboard and preset registration/settings dialog.

Actual desktop Chrome (local static preview, disposable fixture): created and published QA Copper from seller; found by buyer search; contact request and seller acceptance; consented contact details visible; booked €500 simulated service; successful simulated payment; admin assigned available local inspector; inspector accepted and submitted conformity report; buyer opened immutable report with declared/observed data; shared settings German/INR/dark, website pricing INR 45,000 and 4,500, Hindi website; complete reset restored three lots, zero contact requests/reports, English/EUR/light buyer defaults. No app-origin console errors observed in captured error log; browser extension logged unrelated metadata errors. The last cosmetic adjustments to hero line break/footer and legal access were subjected to automated recheck.

## Limits
Visual restoration is not pixel-identical: V15 uses a single application shell, role/account selection, persistent V14 state, translated labels, clarified demo disclosures and stronger workflow cards. Some V13 long-form text remains condensed; V13 is kept separately. Real browser full matrix for mobile/tablet, keyboard/accessibility, new photo upload, spreadsheet opening, print PDF, video playback and all language routes remains unverified. No new market research or regulatory verification. Production G2–G7, G9 and G10 remain as in V14. G8 desktop evidence advanced, not fully passed. G1 GitHub update and owner visual approval required; CI execution unverified until remote run confirms. No production go-live.
