#!/usr/bin/env bash
# Sends N requests through Nginx and counts how many each container answered.
URL="${1:-http://localhost}"
N="${2:-20}"
echo "Sending $N requests to $URL/health"
for i in $(seq 1 "$N"); do
  curl -s "$URL/health" | python3 -c 'import sys, json; print(json.load(sys.stdin)["instance"])'
done | sort | uniq -c
