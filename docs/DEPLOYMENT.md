# SutraKaksh — Production Deployment Runbook (Ubuntu 22.04 LTS)

This guide deploys **SutraKaksh** (Django 5 + Gunicorn + PostgreSQL 16 + `django-q2` + Caddy HTTPS + Judge0 CE) on an **Ubuntu 22.04 x86_64** server (4 vCPU, 8 GB RAM) in Singapore or Mumbai.

---

## 1. Server Bootstrap & Firewall

```bash
sudo apt-get update && sudo apt-get upgrade -y
sudo apt-get install -y ca-certificates curl gnupg ufw unzip

# Firewall: expose only SSH, HTTP, and HTTPS
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

# Install Docker Engine + Compose plugin
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
newgrp docker
```

---

## 2. Deploy Judge0 CE Sandbox (Python, C, C++)

```bash
sudo mkdir -p /opt/judge0 && cd /opt/judge0
wget https://github.com/judge0/judge0/releases/download/v1.13.1/judge0-v1.13.1.zip
unzip judge0-v1.13.1.zip && mv judge0-v1.13.1/* . && rm -rf judge0-v1.13.1 judge0-v1.13.1.zip
```

Edit `judge0.conf`:
- Set `AUTHN_TOKEN=<generate-random-token>` (same value as `JUDGE0_API_KEY` in `.env.prod`)
- Set `MAX_QUEUE_SIZE=200` and `MAX_CPU_TIME_LIMIT=5`

Start Judge0 (bound internally on `2358`, blocked externally by `ufw`):
```bash
docker compose up -d db redis
sleep 10
docker compose up -d

# Verify Judge0 languages
curl -s -H "X-Auth-Token: <your-token>" http://127.0.0.1:2358/languages | head -c 300
```

> **Note on Linux cgroups:** Judge0 `v1.13.1` (`isolate`) requires `cgroups v1` on some Linux kernels. If submissions fail with `isolate: cgroup` errors, add `systemd.unified_cgroup_hierarchy=0` to `GRUB_CMDLINE_LINUX` in `/etc/default/grub`, run `sudo update-grub`, and `sudo reboot`.

---

## 3. Deploy SutraKaksh App + Caddy HTTPS

```bash
sudo mkdir -p /opt/sutrakaksh && sudo chown "$USER:$USER" /opt/sutrakaksh
git clone <your-private-repo-url> /opt/sutrakaksh
cd /opt/sutrakaksh

cp .env.prod.example .env.prod
nano .env.prod
```

Fill in `.env.prod`:
- `SITE_DOMAIN=sutrakaksh.com`
- `DJANGO_SECRET_KEY=<50+ random chars>`
- `DJANGO_ALLOWED_HOSTS=sutrakaksh.com,www.sutrakaksh.com`
- `DJANGO_CSRF_TRUSTED_ORIGINS=https://sutrakaksh.com,https://www.sutrakaksh.com`
- `POSTGRES_PASSWORD=<strong-password>`
- `RUNNER_BACKEND=judge0`
- `JUDGE0_URL=http://host.docker.internal:2358`
- `JUDGE0_API_KEY=<same AUTH_TOKEN as judge0.conf>`

Launch the stack:
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

Seed the CBSE 2026–27 courses & question banks (curriculum only — creates no default passwords) and create your real production admin user:
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod exec web python manage.py seed_sutrakaksh
docker compose -f docker-compose.prod.yml --env-file .env.prod exec web python manage.py createsuperuser
```

---

## 4. Enable Nightly PostgreSQL Backups

```bash
chmod +x /opt/sutrakaksh/scripts/backup_db.sh
crontab -e
```
Add:
```cron
0 2 * * * /opt/sutrakaksh/scripts/backup_db.sh >> /var/log/sutrakaksh_backup.log 2>&1
```

---

## 5. Pre-Launch Verification Checklist

1. `https://sutrakaksh.com/` and `https://sutrakaksh.com/accounts/login/` load with valid HTTPS certificate (set Cloudflare SSL/TLS mode to **Full (Strict)**).
2. Register a test student at `/accounts/register/` using an active school code.
3. Submit a **Python**, **C**, and **C++** solution (verifies `web` → `worker` → `Judge0 CE` round-trip).
4. Submit a **SQL**, **MongoDB**, and **HTML/CSS** question.
5. Verify a student gets **403 Forbidden** on `/teacher/questions/`, while a teacher can watch the attached **Solution Video** at `/teacher/questions/<id>/solution/`.
6. Export a `.xlsx` marksheet from `/teacher/`.
