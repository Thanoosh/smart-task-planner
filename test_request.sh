#!/usr/bin/env bash
set -e


URL="http://127.0.0.1:8000/plan"
BODY='{"goal":"Launch MVP in 2 weeks","deadline_days":14}'


echo "POST $URL"
curl -s -X POST "$URL" -H "Content-Type: application/json" -d "$BODY" | python -m json.tool