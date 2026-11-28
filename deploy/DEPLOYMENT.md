# Bahr — Deployment Guide

Live website: https://bahr-bookstore.site

## Infrastructure

- AWS EC2, Ubuntu Server 24.04 LTS
- Docker Engine and Docker Compose 2.24.4 or newer
- Caddy reverse proxy with automatic HTTPS
- Gunicorn and Flask
- PostgreSQL 17 with persistent storage
- Namecheap domain registration and DNS

## Initial deployment

The following initialization procedure is intended
for a new server, not an existing installation.

Install Docker, Docker Compose, Git and OpenSSL.

Clone the project repository:

    git clone https://github.com/ismail-baymuradov/islamic-bookstore-group-2.git
    cd islamic-bookstore-group-2

Generate private environment variables:

    bash deploy/create-server-env.sh

Start the private application:

    docker compose up -d --build

Run application tests:

    docker compose exec -T web python -m unittest -v test_analytics test_navigation

Rotate the seeded demonstration passwords before
enabling public access:

    docker compose exec -T web python - < deploy/rotate_demo_passwords.py

Store the generated credentials privately.

## DNS configuration

Configure the domain's A record to point to the
EC2 public IPv4 address.

Configure www as a CNAME pointing to the main domain.

If the EC2 public IP changes, update the A record
and verify DNS resolution before testing HTTPS.

## Network security

Allow inbound TCP:

- 22: trusted administration IP addresses only
- 80: public HTTP
- 443: public HTTPS

Do not expose PostgreSQL port 5432 or Gunicorn
port 8000 publicly.

## HTTPS deployment

Validate the public configuration:

    docker compose -f compose.yaml -f compose.public.yaml config --quiet

Start the public deployment:

    docker compose -f compose.yaml -f compose.public.yaml up -d

Caddy automatically obtains and renews TLS
certificates and redirects HTTP requests to HTTPS.

Verify the running services:

    docker compose -f compose.yaml -f compose.public.yaml ps

Inspect certificate and proxy logs:

    docker compose -f compose.yaml -f compose.public.yaml logs --tail=80 caddy

Verify HTTPS:

    curl -I https://bahr-bookstore.site

## Maintenance

Use the same two Compose files when managing
the public deployment.

Preserve the database and Caddy volumes.
Never use docker compose down -v unless
intentionally deleting persistent data.

Keep .env and SSH private keys outside version control.

Monitor AWS usage and available credits.
Stopping EC2 may change its public IP address.
Update DNS after restarting if necessary.

Use synthetic demonstration data only.
Share public-server account credentials privately.
