#!/bin/sh
# Run from the repository root. Destination must be a new file.
set -eu
umask 077
if [ "$#" -ne 1 ]; then echo 'Usage: sh deploy/backup.sh /secure/path/backup.dump' >&2; exit 2; fi
out=$1
if [ -e "$out" ]; then echo 'Refusing to overwrite an existing backup.' >&2; exit 2; fi
tmp=$(mktemp "${out}.partial.XXXXXX")
trap 'rm -f "$tmp"' EXIT HUP INT TERM
docker compose exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-acl' > "$tmp"
# Verify the dump's table of contents before publishing it.
docker compose exec -T db pg_restore --list < "$tmp" >/dev/null
# Hard link avoids overwriting a backup created concurrently.
ln "$tmp" "$out"
echo "Database backup created: $out"
