# Subscription, notifications and administration

## Market data subscription
- 30 days for the price set under "Catalogue & fees" (EUR 50 at the start), simulated like the inspection fee. Nothing is charged automatically: when a period ends, the buyer pays again.
- Cancelling keeps access until the end of the paid period and can be reversed until then. There is no refund.
- The server checks the subscription on every request for market data (`backend/app/subscriptions.py`).
- Reference prices are entered by administrators, one per metal and day, always with a source. There is no live feed. Publishing exchange prices usually needs a licence.
- Asking prices are the lowest, median and highest price of the lots published right now.

## Catalogue & fees
- Administrators manage the metals (names in three languages, HS code, extra search words), the two fees and the exchange rates at `/app/catalogue`. The website and the portal read them from the database.
- A metal can't be deleted, because lots, bookings and prices refer to it. Switched off, it can't be chosen for new lots, and a draft with it can't be published; lots already published with it stay. One metal must stay on.
- New metals appear on the website with their name and HS code. Pictures and descriptions exist only for copper, aluminium and zinc.
- Fees apply from the next booking or subscription payment. If the subscription price changes while a buyer has the page open, the payment is refused and the new price shown.
- Exchange rates are typed in by hand, with their date. They only change how prices are shown; every charge is in EUR. The starting rates (1.04 USD, 90 INR) are placeholders.
- Every change is in the activity log.

## Notifications
- Every business step writes an in-app notification in the same transaction as the change. Most steps also send an email to the local outbox.
- Only the kind is stored, so each person reads it in their own language. A new kind needs an entry in `backend/app/notices.py` and a `notice_...` text in `messages.mjs`; a test checks this.
- The unread number is refreshed on every page change, not on a timer, because a timer would keep idle sessions signed in.

## Administration
| Action | Effect |
|---|---|
| Suspend | Needs a reason, which is emailed. Signs the person out everywhere, blocks sign-in and hides their lots. Open inspections stay open; an inspector who had already accepted can now be replaced. |
| Lift suspension | Restores sign-in and lots. |
| Remove lot | Needs a reason, which is emailed. The lot is withdrawn for good. |
| Activity | Who did what and when, including exports and data downloads. Entries can't be edited in the application. |

Administrators can't suspend themselves, so one always remains.

## Personal data
- Everyone can download a ZIP with their stored data and photos in Settings. Other people appear only as record numbers.
- Deleting an account needs the password and an administrator, and isn't possible while inspections are open.
- Deletion erases name, email, phone, registration number and application text, withdraws all lots, and removes sessions, notifications and stored emails. The email address can register again.
- Kept: finished and cancelled inspections, reports, payments, lot descriptions and photos, activity entries, and the company name and city if the account took part in an inspection. The final confirmation email stays in the outbox.
- Administrator accounts can't be deleted this way.

## Backup and restore
- `backup` takes one consistent copy of the database plus every photo it refers to. It is safe while people are working.
- A backup contains personal data, password hashes and the email outbox. It isn't encrypted, so keep it somewhere protected, and on another device: `backend/data/backups` is lost together with the computer.
- Nothing runs by itself. Schedule the command (Windows Task Scheduler, cron) and delete old files yourself.
- `restore` refuses while the server runs, checks the file completely, and updates an older backup to the current database version. A backup from a newer version is refused.
- After a restore everyone has to sign in again and old email links stop working.
- Accounts deleted after the backup was made come back. The command lists them, so the deletion can be repeated. Set the retention of backups with this in mind.
- The replaced data stays in `backend/data/replaced-...` until you delete it.
- Try a restore from time to time. A backup that was never restored is only a hope.
- **Before launch:** how long records must or may be kept needs a legal decision. Free text such as lot descriptions, reports and reasons is not searched for personal details.

## Exports
- CSV and Excel for lots, contacts, inspections, payments, users and activity. An export holds everything the person may see, not just the filtered page.
- Times are UTC and column headings English.
- Text that starts with `=`, `+`, `-` or `@` gets a leading apostrophe in CSV files, so a spreadsheet doesn't run it as a formula. This also affects phone numbers that start with `+`.
