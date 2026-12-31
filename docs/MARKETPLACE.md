# Marketplace rules

## Lots
| Topic | Rule |
|---|---|
| States | Draft and published can switch both ways. Withdrawn is final. |
| Amounts | Stored as whole numbers: quantity in kg, price in EUR cents per tonne. |
| HS code | Follows from the metal, for which administrators set it, so it can't be wrong or missing. |
| Versions | Every change adds a version and keeps the old content. Saving needs the version you opened; otherwise the save is refused. |
| Undo and redo | Drafts only, up to 20 saves back. Publishing clears them. |
| Visibility | Buyers see published lots of active sellers. A seller can only reach their own lots. |
| Order | "Newest" uses the first publication date, so editing a lot doesn't move it to the top. |

## Search
Every word must match somewhere in the metal (English, German or Hindi), HS code, grade, city or company. The text is stored with the lot in `search_text` when it is saved.

## Photos
- JPEG, PNG or WebP, up to 5 MB and 40 megapixels; one per lot, optional.
- Every upload is decoded and saved again as a JPEG of at most 1600 pixels. This removes location data and anything hidden in the file.
- The seller can always open it. Approved buyers can open it only while a published lot uses it.
- Uploads that no lot ever used are deleted after a day, at the seller's next upload.

## Contact requests
1. A buyer asks for contact about a published lot. Only one open request per buyer and lot is possible.
2. Both sides see the company and city. Name, email and phone stay hidden.
3. If the seller accepts, both sides see each other's details. If the seller declines, the buyer can ask again.

Both steps send an email (to the local outbox). The email never contains contact details.
