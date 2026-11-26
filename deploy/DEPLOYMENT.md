# Deploying Bahr to a Linux VM

Use a new Ubuntu 24.04 LTS VM (2 GB RAM or more recommended), SSH public-key authentication, and Docker Engine with Compose 2.24.4 or newer. Keep the cloud firewall's inbound TCP 80 closed until credentials have been rotated; allow SSH only from trusted source addresses. Do not allow inbound TCP 5432. Check pricing and credits before creating the VM.

Install Docker using https://docs.docker.com/engine/install/ubuntu/ and install Git and OpenSSL. Clone the public team repository on the server and enter its root directory. Confirm that the supplied photograph is cleared for public use and the repository contains no private records or credentials.

Run on the fresh server (use `sudo` for Docker if required):

```sh
bash deploy/create-server-env.sh
sudo docker compose up -d --build
sudo docker compose ps
sudo docker compose exec -T web python -m unittest -v test_analytics test_navigation
sudo docker compose exec -T web python - < deploy/rotate_demo_passwords.py
```

Save the newly printed test credentials securely. Do not publish them. Use only the seeded synthetic records in this server database. Apply the public port override after credential rotation:

```sh
sudo docker compose -f compose.yaml -f compose.public.yaml up -d
sudo docker compose -f compose.yaml -f compose.public.yaml ps
curl -f http://127.0.0.1/ -o /dev/null
```

Allow inbound TCP 80 in the cloud firewall (prefer evaluator/team source IPs when feasible). Check `http://PUBLIC_IP/` from another device/network. Never open TCP 5432; the public override removes the database port mapping entirely. Plain HTTP is suitable only for a restricted, temporary classroom demonstration; use HTTPS for normal remote login. If HTTPS is configured, set COOKIE_SECURE=1 and enable TLS through the chosen reverse proxy. Do not use personal/reused passwords or private customer data.

Share the live demonstration credentials with the professor privately. Public README credentials are for local clones. Update the public URL in README after confirming accessibility. When changing the configuration or publishing new application code, use the same Compose file combination. After grading, shut down the deployment or remove the cloud resources if no longer needed; check remaining disk/IP charges. Do not delete the project database volume unless intentionally discarding it.
