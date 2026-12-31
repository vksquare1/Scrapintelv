# Security

Reviewed on 31 December 2026 by reading every endpoint and testing the suspected weaknesses. This was a review by the developer, not an independent penetration test. One is still needed before real companies use the portal.

## Protections
| Area | Rule |
|---|---|
| Sign-in and accounts | See [ACCOUNTS.md](ACCOUNTS.md). |
| Access | Every endpoint checks sign-in, approval, role and ownership on the server. Records of others answer "not found". Tests go through all endpoints, so a new one without a check fails. |
| Requests from other sites | Origin check, JSON only, session-bound token, SameSite cookie, fixed host names. |
| Input | Unknown fields are refused, lengths are limited, hidden control characters are refused, and one-line fields can't contain line breaks. |
| Photos | Decoded and saved again as JPEG, which removes GPS data and anything that isn't an image. At most 5 MB and 40 megapixels, and two at a time. |
| Files | Photos are served only to people involved. Exports can't contain formulas. |
| Pages | Strict content security policy, no framing, no external scripts, fonts or trackers. |
| Logs | Method, address, status and duration. No bodies, emails or tokens. |

## Found and fixed in the review
| Weakness | Fix |
|---|---|
| Someone could register a stranger's email address with their own password. If the stranger later opened the confirmation link, that password worked on the confirmed account. | Confirming needs the password, and a new registration replaces an unconfirmed one. |
| The first email greeted people with a name typed by whoever registered, so it could carry their text to any address. | That email has no name in it. |
| The administrators' lot export contained unpublished drafts. | Left out, as on the screen. |
| The personal data copy showed sellers and inspectors the inspection fee, which the portal hides from them. | Left out. |
| Line breaks in names and addresses could shape emails and log lines. | Joined into one line, or escaped. |
| Dates at the edge of the calendar caused a server error. | Refused as invalid. |
| Many large photos at once could use up the memory. | Two are processed at a time. |
| Counters of failed sign-ins were kept forever. | Removed when they expire. |

Dependencies: no known vulnerabilities on npm. Pillow 13.0.0 has one (GHSA-rr9w-vmjp-9cg9) without a fixed version; it needs image arithmetic that this project doesn't use.

`backend/tests/test_security.py` keeps these from coming back.

## Open before a real launch
The server refuses to start with `SCRAPINTEL_ENV=production` until the first two points are solved.
The separate `demo` mode (see the README) may be public, because it holds only made-up data, has no registration or password reset, and shows the outbox to administrators only. Never enter real personal data there.

1. **Email provider.** Messages stay in a local outbox that anyone on this computer can read, including password links. A real provider must deliver them, and message bodies must no longer be kept.
2. **Payment provider.** Payments are simulated. A real one needs a hosted checkout, signed notifications, invoices and VAT.
3. **Hosting.** HTTPS in front of the server, scheduled backups on another device, monitoring, and a single server process: the sign-in limits are kept in memory and the database is one file. Behind a proxy the limits need the visitor's real address, which the server ignores today.
4. **Legal texts.** Impressum, privacy policy, terms and retention periods, including for unconfirmed registrations, the outbox, the activity log and backups.
5. **Independent security test.**
6. **Two-factor sign-in**, at least for administrators, and a way to change an email address.
