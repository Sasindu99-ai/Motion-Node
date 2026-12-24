---
trigger: always_on
description: Public-repository safety, secrets hygiene, and human-review boundaries. Always in force.
---

# Security, Secrets & Public-Repository Safety

All MotionNode repositories (`Motion-Node`, `Motion-Node-API`, `Motion-Node-Web`) may be public. Treat every committed file as publicly visible.

## Public-Repo & Secrets Hygiene
- **Never commit** `.env` files, API keys, signing keys, JWT secrets, device credentials, Wi-Fi SSIDs/passwords, SSL private keys, or database passwords.
- **Never commit** real VPS IP addresses, SSH usernames, private hostnames, or internal server paths that expose infrastructure details — use placeholders (e.g. `api.yourdomain.com`, `${{ secrets.SSH_HOST }}`) in docs and templates.
- `.env.example` files contain variable names and safe dummy placeholders only.
- If a secret is ever discovered in tracked files or git history, stop immediately, report it, and do not proceed until rotated by the user.

## Logging & Data Protection
- Never log device credentials, user tokens, passwords, or Wi-Fi passwords in any environment.
- API error responses must never expose stack traces, SQL queries, or internal configuration.
- Keep end-user authentication and per-device authentication strictly separated.

## Actions Requiring Human Review (Never Perform Autonomously)
1. Production deployment or merging to `prod`.
2. Creating, changing, or rotating secrets/credentials.
3. Destructive database operations (`DROP`, `TRUNCATE`, `flush`, or data-losing migrations) on shared/production environments.
4. Force-pushing, rewriting git history, or deleting branches other than your own merged feature branch.
5. Bypassing CI checks to merge.
