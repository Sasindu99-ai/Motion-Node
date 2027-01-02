# MotionNode Production VPS Infrastructure & Runbook

> **Public-repo safety:** Every file under `infra/` uses **dummy placeholders only** (`yourdomain.com`, `api.yourdomain.com`, `CHANGE_ME`). Never commit real VPS IP addresses, SSH usernames, database passwords, Cloudflare origin keys, or `.env` files.

Architecture confirmed in **Plan `008`** (UniLink/BIOM pattern):
- **Build-on-VPS over SSH** via `docker-compose.prod.yml` in `Motion-Node-API` and `Motion-Node-Web`.
- **Host-installed PostgreSQL** bound strictly to `localhost` and the Docker bridge (`172.17.0.1`) — port `5432` is **never** exposed to the public Internet.
- **Host Nginx reverse proxy** terminating **Cloudflare Full (Strict) SSL** using a Cloudflare Origin Certificate.
- **Automated `pg_dump` backups** with SHA-256 verification and optional off-server sync (`rclone` / `rsync`).

---

## 1. Prerequisites (Ubuntu 22.04 / 24.04 LTS VPS)

Install Docker Engine + Compose plugin, Nginx, PostgreSQL (`16` or `17`), UFW, and `git`:

```bash
sudo apt-get update
sudo apt-get install -y nginx postgresql postgresql-client ufw git curl ca-certificates
# Install Docker Engine + Compose plugin following https://docs.docker.com/engine/install/ubuntu/
```

---

## 2. Firewall (UFW)

Allow **only** SSH (`22`), HTTP (`80`), and HTTPS (`443`):

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status verbose
```

Confirm PostgreSQL is **not** listening on `0.0.0.0:5432` or `[::]:5432` after Step 3.

---

## 3. Host PostgreSQL Hardening (Private Only)

1. Apply the listening and authentication rules from:
   - `infra/postgres/postgresql.conf.snippet` -> `/etc/postgresql/<ver>/main/conf.d/99-motionnode.conf`
   - `infra/postgres/pg_hba.conf.snippet` -> merge into `/etc/postgresql/<ver>/main/pg_hba.conf`
2. Restart PostgreSQL and verify sockets:
   ```bash
   sudo systemctl restart postgresql
   sudo ss -tlnp | grep 5432
   # Expected: ONLY 127.0.0.1:5432 and 172.17.0.1:5432 (plus optional ::1:5432)
   ```
3. Create the dedicated database and role (use a strong generated password, never commit it):
   ```bash
   sudo -u postgres psql -c "CREATE ROLE motionnode WITH LOGIN PASSWORD 'GENERATE_STRONG_PASSWORD';"
   sudo -u postgres psql -c "CREATE DATABASE motionnode OWNER motionnode;"
   ```
4. If UFW blocks Docker-bridge traffic to host `5432`, allow **only** the `docker0` interface:
   ```bash
   sudo ufw allow in on docker0 to 172.17.0.1 port 5432 proto tcp
   ```

---

## 4. Cloudflare Full (Strict) SSL & Host Nginx

1. In **Cloudflare Dashboard → SSL/TLS**:
   - Set encryption mode to **Full (strict)**.
   - Under **Origin Server → Create Certificate**, generate a wildcard cert covering `yourdomain.com` and `*.yourdomain.com` (15-year validity recommended).
2. Store the certificate and private key on the VPS:
   ```bash
   sudo mkdir -p /etc/ssl/cloudflare
   sudo chmod 700 /etc/ssl/cloudflare
   # Paste certificate and key into:
   #   /etc/ssl/cloudflare/motionnode.pem
   #   /etc/ssl/cloudflare/motionnode.key
   sudo chmod 644 /etc/ssl/cloudflare/motionnode.pem
   sudo chmod 600 /etc/ssl/cloudflare/motionnode.key
   ```
3. Copy both templates, replace `yourdomain.com` / `api.yourdomain.com`, enable sites, test, and reload:
   ```bash
   sudo cp infra/nginx/motionnode-api.conf.template /etc/nginx/sites-available/motionnode-api.conf
   sudo cp infra/nginx/motionnode-web.conf.template /etc/nginx/sites-available/motionnode-web.conf
   sudo nano /etc/nginx/sites-available/motionnode-api.conf
   sudo nano /etc/nginx/sites-available/motionnode-web.conf
   sudo ln -s /etc/nginx/sites-available/motionnode-api.conf /etc/nginx/sites-enabled/
   sudo ln -s /etc/nginx/sites-available/motionnode-web.conf /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   ```
   > **Streaming exports:** `motionnode-api.conf.template` disables `proxy_buffering` on `/api/v1/sessions/*/export/` so large CSV/JSON downloads stream directly without exhausting Nginx memory or temp disk.

---

## 5. Deploy User & Repository Checkouts

1. Create a dedicated deploy user in the `docker` group and install its SSH public key (`~/.ssh/authorized_keys`, `chmod 600`):
   ```bash
   sudo adduser --disabled-password --gecos "" deploy
   sudo usermod -aG docker deploy
   sudo mkdir -p /opt/motionnode
   sudo chown deploy:deploy /opt/motionnode
   ```
2. As `deploy`, clone both app repositories onto their `prod` branches:
   ```bash
   git clone --branch prod https://github.com/Sasindu99-ai/Motion-Node-API.git /opt/motionnode/backend
   git clone --branch prod https://github.com/Sasindu99-ai/Motion-Node-Web.git /opt/motionnode/frontend
   ```
3. Create server-local `.env` files from the placeholder templates:
   - `/opt/motionnode/backend/.env` ← `infra/env/backend.env.prod.example` (`chmod 600`)
   - `/opt/motionnode/frontend/.env` ← `infra/env/frontend.env.prod.example` (`chmod 600`)
   - Generate `SECRET_KEY`: `python3 -c "import secrets; print(secrets.token_urlsafe(50))"`
4. Run the initial bootstrap deploy manually (or trigger `workflow_dispatch` on `cd.yml` once secrets are configured):
   ```bash
   cd /opt/motionnode/backend
   docker compose -f docker-compose.prod.yml build
   docker compose -f docker-compose.prod.yml run --rm backend python manage.py migrate --noinput
   docker compose -f docker-compose.prod.yml up -d
   curl -fsS http://127.0.0.1:8000/api/v1/health/

   cd /opt/motionnode/frontend
   docker compose -f docker-compose.prod.yml build
   docker compose -f docker-compose.prod.yml up -d
   curl -fsS http://127.0.0.1:3000/api/health
   ```

---

## 6. GitHub Actions `production` Environment Secrets

Configure these under **Settings → Environments → `production`** on **both** `Motion-Node-API` and `Motion-Node-Web`:

| Secret | Description | Example Placeholder |
|---|---|---|
| `SSH_HOST` | VPS hostname or IP | *(keep strictly in GitHub Secrets)* |
| `SSH_PORT` | SSH port | `22` |
| `SSH_USER` | Dedicated deploy user | `deploy` |
| `SSH_PRIVATE_KEY` | Ed25519 private key for deploy user | `-----BEGIN OPENSSH PRIVATE KEY----- ...` |
| `DEPLOY_PATH` | Absolute checkout path on VPS | `/opt/motionnode/backend` (API) / `/opt/motionnode/frontend` (Web) |

> Protect the `production` environment with required reviewers if desired before allowing deploys on merge to `prod`.

---

## 7. Automated PostgreSQL Backups & Restore Drill

1. Copy `infra/env/backup.env.example` to `/etc/motionnode/backup.env` (`chmod 600`) and fill in real DB credentials + optional off-server target (`RCLONE_REMOTE` or `RSYNC_DEST`).
2. Copy scripts to `/usr/local/bin/` and make them executable:
   ```bash
   sudo cp infra/scripts/backup_postgres.sh /usr/local/bin/motionnode-backup
   sudo cp infra/scripts/restore_postgres.sh /usr/local/bin/motionnode-restore
   sudo chmod 750 /usr/local/bin/motionnode-backup /usr/local/bin/motionnode-restore
   ```
3. Schedule nightly backups (e.g. `02:30 UTC` via cron):
   ```cron
   30 2 * * * root BACKUP_ENV_FILE=/etc/motionnode/backup.env /usr/local/bin/motionnode-backup >> /var/log/motionnode-backup.log 2>&1
   ```
4. **Verify restore before production go-live (`NFR-17`):**
   - Run a backup manually and confirm both `.dump` and `.dump.sha256` exist.
   - Restore into a disposable test database (`PGDATABASE=motionnode_restore_test`):
     ```bash
     BACKUP_ENV_FILE=/etc/motionnode/backup.env PGDATABASE=motionnode_restore_test \
       /usr/local/bin/motionnode-restore /var/backups/motionnode/motionnode_<timestamp>.dump --confirm-restore
     ```

---

## 8. Manual Rollback Procedure

Both `cd.yml` workflows automatically roll back to `:rollback-backup` if the health poll fails during deployment. To roll back manually later:

```bash
cd /opt/motionnode/backend   # or /opt/motionnode/frontend
docker tag motionnode-api:rollback-backup motionnode-api:latest   # or motionnode-web
docker compose -f docker-compose.prod.yml up -d --no-build --force-recreate
```
