# Single-host deployment

Use an already authorized Ubuntu 24.04 host with Docker Engine, the Compose v2 plugin, Git, OpenSSL, curl, around 2 GB RAM and 20 GB storage. Host provisioning and charges remain under the owner's control. The commands below do not allocate AWS resources.

On the instance, install packages and start the local stack:

```sh
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 git openssl curl
sudo systemctl enable --now docker
git clone https://github.com/KhotSaprem/LedgerLens.git
cd LedgerLens
sudo sh deploy/deploy.sh
sudo sh deploy/health.sh
curl --fail http://127.0.0.1:8080/api/health
```

For TLS, point an available hostname at the instance. Permit inbound 80/443 and restrict SSH to the operator's IP. Keep port 8080 on loopback. On Ubuntu with the Caddy package available:

```sh
sudo apt-get install -y caddy
sudo cp deploy/Caddyfile.example /etc/caddy/Caddyfile
sudoedit /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl enable --now caddy
sudo systemctl reload caddy
sudo sed -i 's/^COOKIE_SECURE=.*/COOKIE_SECURE=1/' .env
sudo sh deploy/deploy.sh
```

Replace ledger.example.com with the actual DNS name before validating. Check https://YOUR_HOST/api/health, then run the browser smoke test with LEDGER_URL=https://YOUR_HOST. Public-cookie mode requires HTTPS. With an additional proxy, Nginx may see a single proxy IP for rate limiting. Tune limits at the trusted edge for a larger audience. HTTP is only for loopback or temporary synthetic-data checks.

Repeat deployment with `git pull --ff-only` then `sudo sh deploy/deploy.sh`. Fresh schema initialization is idempotent. Existing Alemeno databases require a separate migration and must not be mounted as the LedgerLens volume.

The frontend Dockerfile builds the Vite bundle in a separate Node stage. For an undersized host, build the web and Python images on a compatible build host; transfer them with docker save/load and start with docker compose up -d --no-build. The worker shares PostgreSQL-staged uploads with the API, so no shared filesystem is required.

Stop services with `sudo docker compose down`. This preserves volumes. To permanently erase demo records and queued work, explicitly run `sudo docker compose down --volumes`. Stopping containers does not stop EC2 billing. Review the instance, EBS volumes, snapshots and public addresses in your AWS account. Terminate or release only resources you intend to remove. No AWS resources were provisioned by this project.
