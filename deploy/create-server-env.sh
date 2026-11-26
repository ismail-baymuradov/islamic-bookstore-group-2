#!/usr/bin/env bash
# Generate private configuration on a fresh server, never overwrite an existing file.
set -eu
if [ -e .env ]; then
  echo 'An .env file already exists; refusing to overwrite it.' >&2
  exit 1
fi
umask 077
{
  printf 'DB_PASSWORD=%s\n' "$(openssl rand -hex 32)"
  printf 'APP_DB_PASSWORD=%s\n' "$(openssl rand -hex 32)"
  printf 'SECRET_KEY=%s\n' "$(openssl rand -hex 32)"
  printf 'COOKIE_SECURE=0\n'
} > .env
printf 'Private server configuration created.\n'
