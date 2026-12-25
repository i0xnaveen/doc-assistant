# Deploying to AWS

```
git push ──► GitHub Actions "CI": checks, builds 2 images, pushes them to ghcr.io        (automatic, on every push to main)
                                         │
you press "Run workflow" on "Deploy" ───►│ SSH ► your EC2 server: pull the images, start the stack   (manual)
```

One EC2 server runs everything with docker compose: Caddy (HTTPS), the web app (nginx), the API, the worker, Postgres and Ollama (embeddings).
**No AWS credentials are ever given to GitHub**: the pipeline only needs SSH access to the server.

## Size
Use a **t3.large (8 GB RAM)** with a **30 GB** gp3 disk. The two fixed models need about 3.6 GB before the database and the API.
A 4 GB t3.medium does not fit them (set `RERANKER_PROVIDER=none` in the server's `.env` if you must try).

## One-time setup

### 1. GitHub
1. Create a repository (private is fine) and push this project to its `main` branch.
2. Open the **Actions** tab and wait for the first CI run to go green. It builds and publishes the images
   `ghcr.io/<owner>/<repo>-api` and `ghcr.io/<owner>/<repo>-web`.

### 2. AWS: launch the server
1. EC2 → Launch instance: **Ubuntu 24.04**, **t3.large**, **30 GB gp3**, and create a key pair (keep the `.pem` file safe).
2. Security group: allow **22 (SSH), 80 and 443 from anywhere** (Let's Encrypt must reach port 80 to issue the certificate,
   your visitors need 443, and the Deploy workflow connects over SSH from GitHub's servers, whose addresses change and cannot
   be listed). Port 22 open to the world is acceptable here because the server accepts **keys only** (no passwords, the Ubuntu
   default) and the host key is pinned. Do not open 5432, 8000, 8080 or 11434: nothing else should be public.
   Tighter alternative: keep 22 on your own IP, open it for the length of a deploy only, and close it afterwards.
3. Allocate an **Elastic IP** and attach it, so the address survives a restart.

### 3. Point your domain at the server
At your domain provider, add an **A record**: name = the host you want (for example `assistant` for `assistant.example.com`, or `@`
for the bare domain), value = the Elastic IP. Check it with `dig +short assistant.example.com` (it should print the IP).
Do this **before the first deploy**: Caddy requests the certificate when it starts, and fails if the name does not point here yet.

### 4. Prepare the server
```bash
scp -i your-key.pem deploy/ec2-setup.sh ubuntu@<server-ip>:
ssh -i your-key.pem ubuntu@<server-ip> 'bash ec2-setup.sh'
```

### 5. Make a deploy key (a key used only by the pipeline)
On your computer:
```bash
ssh-keygen -t ed25519 -f deploy_key -N "" -C "github-deploy"
ssh-copy-id -i deploy_key.pub -o IdentityFile=your-key.pem ubuntu@<server-ip>   # or append deploy_key.pub to ~/.ssh/authorized_keys on the server
ssh-keyscan -t ed25519 <server-ip>        # prints the server's host key: you need this output below
```

### 6. Create the server's `.env`
```bash
scp -i your-key.pem deploy/env.production.example ubuntu@<server-ip>:/opt/doc-assistant/.env
ssh -i your-key.pem ubuntu@<server-ip>
nano /opt/doc-assistant/.env       # fill in the blanks, including DOMAIN (openssl rand -hex 24 makes the secrets)
chmod 600 /opt/doc-assistant/.env
```

### 7. GitHub secrets
Repository → Settings → Environments → **New environment** named `production` (optionally add yourself as a required
reviewer, so every deploy needs your approval). Add these **environment secrets**:

| Secret | Value |
|---|---|
| `EC2_HOST` | the Elastic IP |
| `EC2_USER` | `ubuntu` |
| `EC2_SSH_KEY` | the full contents of the `deploy_key` file (the private one) |
| `EC2_KNOWN_HOSTS` | the output of the `ssh-keyscan` command above |

Then delete the local `deploy_key` file, or keep it somewhere safe. App secrets (LLM key, JWT secret, database password)
stay only in the server's `.env`: GitHub never sees them.

## Deploying
Actions → **Deploy** → Run workflow → tag `latest` → Run. It takes a few minutes; the **first** deploy also downloads the
models (about 4 GB), so allow 10-15 minutes. When it ends green, open `https://<your-domain>` (the certificate is issued in the first
minute) and register **your account**. Then set `ALLOW_REGISTRATION=false` in the server `.env` and run Deploy again, so nobody else can sign up.

**Rolling back:** run Deploy again with an earlier tag (`sha-abc1234`, shown in the Packages list of the repository).
Database changes are not undone by a rollback.

## Day to day, on the server
Use both env files, so the commands see the release that was deployed:
```bash
cd /opt/doc-assistant
docker compose --env-file .env --env-file .deploy.env ps
docker compose --env-file .env --env-file .deploy.env logs -f api worker caddy
```

## Not covered yet
- **Rate limiting** on login and chat: anyone on the internet can reach the site, so the first public hours matter. Registration
  closing (above) is the main protection until that exists.
- **Backups** of the `rag_db_data` volume (EBS snapshots of the disk are the simplest start).
- **Tests.** CI checks that the code compiles, imports, lints and builds. There is no test suite yet.
