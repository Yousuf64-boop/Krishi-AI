#!/bin/sh
# Run against a local HTTP deployment or the public HTTPS URL.
set -eu
base=${1:-http://localhost}
curl --fail --silent --show-error --max-time 20 "$base/api/v1/ready" | grep -q 'ready'
curl --fail --silent --show-error --max-time 20 "$base/" | grep -q '<html'
status=$(curl --silent --show-error --max-time 20 -o /dev/null -w '%{http_code}' "$base/api/v1/farms")
[ "$status" = 401 ] || { echo "Expected unauthenticated farms to return 401, got $status" >&2; exit 1; }
status=$(curl --silent --show-error --max-time 20 -o /dev/null -w '%{http_code}' "$base/api/v1/weather?lat=22&lon=88")
[ "$status" = 401 ] || { echo "Expected unauthenticated weather to return 401, got $status" >&2; exit 1; }
echo 'Basic HTTP smoke checks passed (does not test external providers).'
