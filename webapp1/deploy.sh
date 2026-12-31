#!/usr/bin/env bash
# Build webapp1 for linux/amd64, push it to Azure Container Registry and switch the Azure Web App to it.
#
#   ./webapp1/deploy.sh v2                 # tests, build, push, deploy, wait for /healthz
#   ./webapp1/deploy.sh v2 --skip-tests
#   ./webapp1/deploy.sh --rollback v1      # switch back to an image that is already in the registry
#
# Needs: Docker Desktop running, `az login` done, webapp1/kb/chroma_bgem3 + store_bgem3 present (not in git).
# The image runs bge-m3 without the reranker (RERANKER=none, ~3 GB RAM per worker): the App Service plan must be B3 / P1v3 or larger.
# ACR Tasks (`az acr build`) is not allowed on the trial subscription, so the image is built locally.
set -euo pipefail

RG=ibu-pilot
APP=ibu-rag-pilot
ACR=ibupilotacr
IMAGE=ibu-rag-pilot
URL="https://$APP.azurewebsites.net"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

usage() { sed -n 2,8p "$0" | sed 's/^# \{0,1\}//'; exit 1; }
step() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

switch_and_wait() {
    local tag="$1"
    step "Switching $APP to $ACR.azurecr.io/$IMAGE:$tag"
    # --linux-fx-version, not --container-image-name: az 2.94 doubles the registry prefix with the latter
    az webapp config set -g "$RG" -n "$APP" --linux-fx-version "DOCKER|$ACR.azurecr.io/$IMAGE:$tag" -o none 2>/dev/null
    az webapp restart -g "$RG" -n "$APP" -o none 2>/dev/null
    step "Waiting for $URL/healthz (image pull + model load take 2-5 min)"
    sleep 30
    for _ in $(seq 1 40); do
        body=$(curl -s --max-time 20 "$URL/healthz" || true)
        if [[ "$body" == *'"ok":true'* ]]; then
            echo "$body"
            [[ "$body" == *'"chat":true'* ]] || echo "WARNING: the app is up but chat is not available - check the logs."
            printf '\n\033[1;32mDeployed %s: %s\033[0m\n' "$tag" "$URL"
            return 0
        fi
        printf '.'
        sleep 15
    done
    echo
    die "no healthy response after ~10 min. Logs: az webapp log tail -g $RG -n $APP"
}

[[ $# -ge 1 ]] || usage
if [[ "$1" == "--rollback" ]]; then
    [[ $# -eq 2 ]] || usage
    az acr repository show-tags -n "$ACR" --repository "$IMAGE" -o tsv 2>/dev/null | grep -qx "$2" \
        || die "tag $2 is not in the registry"
    switch_and_wait "$2"
    exit 0
fi

TAG="$1"
SKIP_TESTS="${2:-}"
[[ "$TAG" =~ ^[a-zA-Z0-9._-]+$ ]] || die "invalid tag: $TAG"
[[ -z "$SKIP_TESTS" || "$SKIP_TESTS" == "--skip-tests" ]] || usage

step "Checks"
docker info >/dev/null 2>&1 || die "Docker is not running (open -a Docker)"
az account show -o none 2>/dev/null || die "not logged in to Azure (az login)"
[[ -d webapp1/kb/chroma_bgem3 && -f webapp1/kb/store_bgem3/index_meta.json ]] \
    || die "webapp1/kb/chroma_bgem3 or store_bgem3 is missing; run webapp1/tools/sync_ibu_docs.py --force-ingest"
if az acr repository show-tags -n "$ACR" --repository "$IMAGE" -o tsv 2>/dev/null | grep -qx "$TAG"; then
    die "tag $TAG already exists in $ACR; pick a new one (keep old tags for rollback)"
fi
REVISION=$(git rev-parse --short HEAD)
if [[ -n "$(git status --porcelain -- webapp1 chatbot/*.py)" ]]; then
    echo "Note: uncommitted changes in webapp1/ or chatbot/ are included in this image."
    REVISION="$REVISION-dirty"
fi

if [[ "$SKIP_TESTS" != "--skip-tests" ]]; then
    step "Tests"
    PYTHONHASHSEED=0 chatbot/venv/bin/python -m pytest webapp1/tests -q
fi

step "Preparing a minimal build context"
# Only what webapp1/Dockerfile copies. Keep this list in sync with its COPY lines.
CTX="$(mktemp -d)"
trap 'rm -rf "$CTX"' EXIT
mkdir -p "$CTX/chatbot/data"
cp chatbot/rag_engine.py chatbot/query_processor.py chatbot/tokenizer.py \
   chatbot/embeddings.py chatbot/settings.py chatbot/text_utils.py "$CTX/chatbot/"
cp chatbot/data/eval_questions.json "$CTX/chatbot/data/"
rsync -a --exclude kb/cache --exclude kb/data --exclude kb/chroma_db --exclude kb/parent_docs_store \
      --exclude 'kb_backup_*' --exclude __pycache__ \
      --exclude .pytest_cache --exclude '.env' --exclude '*.db' --exclude '*.db-*' webapp1 "$CTX/"
cp .dockerignore "$CTX/"
du -sh "$CTX" | awk '{print "Context size: " $1}'

step "Building and pushing $IMAGE:$TAG (linux/amd64, ~15-20 min)"
az acr login -n "$ACR" -o none 2>/dev/null
docker buildx build --platform linux/amd64 \
    -f "$CTX/webapp1/Dockerfile" \
    --label "org.opencontainers.image.revision=$REVISION" \
    -t "$ACR.azurecr.io/$IMAGE:$TAG" \
    --push "$CTX"

switch_and_wait "$TAG"
echo "Rollback if needed: ./webapp1/deploy.sh --rollback <previous tag>"
