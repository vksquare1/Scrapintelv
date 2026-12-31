# Inspection rules

## Steps
| Status | Meaning | Who acts next |
|---|---|---|
| Payment pending, payment failed | Booked, not paid | Buyer pays or cancels |
| Paid | Ready for an inspector | Administrator assigns |
| Assigned | Waiting for the inspector's answer | Inspector accepts or declines |
| Declined | The inspector gave a reason | Administrator assigns someone else |
| Accepted | The visit is confirmed | Inspector visits and writes the report |
| Submitted | The report is final | Nobody |
| Cancelled | Ended, any paid fee refunded | Nobody |

`actions()` in `backend/app/bookings.py` decides what each person can do. The interface shows exactly those actions and the server checks them again.

## Booking
- The seller must have accepted the buyer's contact request for the lot.
- The visit can be today or up to 365 days ahead, counted in German time.
- The booking keeps a copy of the lot as it was. Later edits to the lot don't change it.
- A buyer can have one unpaid booking per lot.

## Payment
- Administrators set the fee per visit under "Catalogue & fees" (EUR 500 at the start). A booking keeps the fee it was made with. Payment is simulated; the buyer chooses whether it succeeds or fails.
- A booking can be paid only once, even if the request is repeated.
- Cancelling a paid booking marks the payment as refunded. Buyers can cancel until an inspector accepts, administrators until the report is submitted.

## Assignment
- Inspectors set whether they are available and for which metals. Administrators only see inspectors who match and are free on that day; those in the lot's city come first.
- The database refuses a second visit for the same inspector on the same day.
- An administrator can replace an inspector who hasn't answered yet.

## Report
- Drafts are visible only to the inspector and administrators.
- Submitting needs every field and one to six photos, and isn't possible before the visit date. A submitted report can't be changed.
- Buyer, seller, inspector and administrators can read the report and download the PDF. Its headings are English and the text is as the inspector wrote it.
- The fonts in `backend/app/fonts/` are Noto Sans, under the SIL Open Font License included there.

Each step emails the people it concerns, to the local outbox.
