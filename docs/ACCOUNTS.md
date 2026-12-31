# Accounts and access

## Lifecycle
1. Someone registers as buyer, seller or inspector. Administrators can only be created from the command line.
2. They confirm the email address with the link (valid 24 hours) and their password. Until then they can't sign in and administrators don't see the application.
3. They can sign in but only see their application status.
4. An administrator approves, or rejects with a reason. A rejected applicant corrects the company details and resubmits.
5. Company details are locked after submission. Name and phone stay editable.

Business endpoints must use the `approved(...)` guard in `backend/app/deps.py`, which checks sign-in, approval and role.

## Security rules
| Topic | Rule |
|---|---|
| Passwords | Argon2id. 10–128 characters; common passwords and the email name are refused. |
| Sessions | Random token in an HttpOnly, SameSite=Lax cookie; only its hash is stored. Ends after 12 hours, or 2 hours idle. |
| Password change or reset | Signs out every session. A change keeps the current browser signed in with a new session. |
| Failed sign-ins | 5 per email and address, or 30 per email, within 15 minutes lock sign-in for 15 minutes. |
| Account discovery | Registration, password reset and sign-in answer the same for known and unknown emails. |
| Registering twice | Until the address is confirmed, the newest registration replaces the earlier one. Confirming needs the password, so nobody can prepare an account for someone else's address. |
| Email links | Single use; only hashes are stored in the token table. Reset links last 30 minutes. |
| Cross-site requests | Origin check, JSON only, and a token derived from the session cookie. |
| Audit | Registration, sign-in, lockouts, password changes, profile edits and decisions go to `audit_log`. |

What is still open before a real deployment is listed in [SECURITY.md](SECURITY.md).
