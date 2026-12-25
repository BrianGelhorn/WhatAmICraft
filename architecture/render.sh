#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
IMG="structurizr/structurizr@sha256:8aebde645a7cc8d3b9e1e774cd6d75a84ce45d74ae70eb783876182fe7db31a2"
mkdir -p local/c1 docs/assets/structurizr
docker run --rm --network none -u "$(id -u):$(id -g)" \
  -v "$PWD/architecture:/model:ro" \
  -v "$PWD/local/c1:/out" \
  "$IMG" merge -w /model/workspace.dsl -l /model/workspace.json -o /out/workspace.json
docker run --rm --network none -u "$(id -u):$(id -g)" \
  -v "$PWD/local/c1:/in:ro" \
  -v "$PWD/docs/assets/structurizr:/out" \
  "$IMG" export -w /in/workspace.json -f static -o /out
test -s docs/assets/structurizr/index.html
test -s docs/assets/structurizr/workspace.js
