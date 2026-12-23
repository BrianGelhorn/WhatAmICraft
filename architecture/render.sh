set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p local/c1
docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD/architecture:/model:ro" -v "$PWD/local/c1:/out" structurizr/structurizr@sha256:8aebde645a7cc8d3b9e1e774cd6d75a84ce45d74ae70eb783876182fe7db31a2 export -workspace /model/workspace.dsl -format json -output /out
python3 architecture/c1.py | dot -Tsvg > local/c1/c1.svg
test -s local/c1/c1.svg
cp local/c1/c1.svg docs/assets/c1.svg
