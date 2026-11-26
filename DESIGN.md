# Bahr — Visual identity

Bahr is a scholarly, editorial bookstore identity. Retain the original ivory, sand, olive, charcoal and gold palette; introduce deep brick red for emphasis, not as a replacement for the existing identity.

| Token | Hex | Intended use | Approximate share |
|---|---|---|---:|
| Ivory | #F5F1E8 | Main background | 55% |
| Sand | #E5DCCC | Secondary surfaces, borders | 20% |
| Charcoal | #262923 | Primary typography, navigation | 10% |
| Olive | #626D53 | Secondary identity, supporting text | 8% |
| Brick red | #831402 | Primary actions, active navigation, selected filters, key links | 5% |
| Gold | #B49A65 | Decorative details, fine rules | 2% |

These are approximate visual proportions rather than rigid coverage targets. All six values are established as global CSS custom properties. Headings use Georgia/Times New Roman with system sans-serif body text; Arabic uses the system Arabic-capable font stack. The final layout uses editorial serif headings, system sans-serif body text and Arabic-capable system fonts, preserving RTL support.

## Final homepage concept

**Bahr** — THE ISLAMIC BOOKSTORE

**Knowledge across generations.**

Discover original works, distinguished scholars and carefully classified editions.

Primary action: Explore the catalogue. Secondary action: Browse scholars (appropriate to the signed-in user's permissions).

Subject discovery: Tafsir, Hadith, Fiqh and Aqidah, linked to actual categories. Catalogue overview: live counts of original works, published editions and available volumes. Administrator-only analytics links remain authorization-protected.

Use exclusively ocean-focused imagery on reflective pages, with original or appropriately licensed assets. The Revealed website is inspiration for spacious, calm visual composition, not a source of assets to copy. The landing and sign-in pages may use a restrained ocean scene and a verified Qur’anic verse, with accurate Uthmani text, translation and verse reference. Al-Kahf 18:109 and Luqman 31:27 describe the inexhaustibility of Allah’s words using the sea as ink; avoid describing the Qur’an itself as literally an ocean. Keep verses separate from transactional controls and dense administrative pages. Use the brand Bahr (بَحْرٌ, sea).

## Visual refinement scope

After all functional modules and reports are complete, implement the editorial homepage, polish catalogue and dashboard layouts, add appropriately licensed imagery, refine responsive and RTL layouts, and test contrast, keyboard access, error states and regression behavior. Do not change the database or authorization rules merely for appearance.


## Implemented visual identity

The public landing page, split login panel and farewell page use a locally bundled original ocean illustration, with a restrained wave mark and a separate, referenced Qur’anic reflection (Al-Kahf 18:109). The catalogue, contributor directory, analytics and administrative modules use the same ivory/sand/olive palette with brick-red actions and gold dividers. The subject cards use actual category records; the catalogue overview counts are calculated from the database after authentication. Responsive grids, scrollable navigation, focus indicators, a skip link and reduced-motion preferences are supported. The visual inspiration is independent of the Revealed website’s assets.

## Photographic landing experience

The homepage uses the supplied ocean photograph as a continuous full-viewport background behind the header and hero. The complete Al-Kahf 18:109 passage and its reference appear before the Bahr identity and the headline **An ocean of knowledge**. The translation is presented in English mode. The shared ivory, sand, charcoal, olive, gold and brick-red palette remains on operational pages. Login and farewell use separate local photographic assets, documented in OCEAN-PHOTOS.md.
