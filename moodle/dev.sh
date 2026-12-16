#!/usr/bin/env bash
# One-command local demo for P3-06 (Moodle + local_aitutor + service P3-05).
# Run from Git Bash:  bash moodle/dev.sh help
#
# Moodle code is served from a Docker volume, not from a bind mount of D:\.
# On Docker Desktop for Windows the bind mount goes through 9p and every page
# took 25-30 s; from a volume it takes about 0.3 s. The price: after editing the
# plugin, run `dev.sh sync` so the volume gets the new code.
set -euo pipefail

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
MOODLE_DOCKER_DIR=${MOODLE_DOCKER_DIR:-/d/moodle-docker}
MOODLE_SRC=${MOODLE_SRC:-/d/moodle-src}
MOODLE_BRANCH=${MOODLE_BRANCH:-MOODLE_503_STABLE}
ADMIN_PASS=${ADMIN_PASS:-test}
DEMO_PASS=${DEMO_PASS:-Demo#2026}

SERVICE_CONTAINER=deploy-service-1
SRC_VOL=moodle-src-vol
DATA_VOL=moodledata-vol
HELPER_IMAGE=alpine:3.20
PLUGIN_DIR="$REPO/moodle/local_aitutor"

log()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
ok()   { printf '  \033[32mOK\033[0m   %s\n' "$*"; }
bad()  { printf '  \033[31mFAIL\033[0m %s\n' "$*"; }
die()  { printf '\033[31mError:\033[0m %s\n' "$*" >&2; exit 1; }

winpath() { cygpath -m "$1" 2>/dev/null || printf '%s' "$1"; }
env_value() { grep -E "^$1=" "$REPO/.env" 2>/dev/null | tail -1 | cut -d= -f2- | tr -d '\r'; }
model() { local m=${GENERATION_MODEL:-$(env_value GENERATION_MODEL)}; printf '%s' "${m:-qwen3:8b}"; }
backend() { local b=${LLM_BACKEND:-$(env_value LLM_BACKEND)}; printf '%s' "${b:-ollama}"; }
# The OpenRouter key lives in lmsrag/.env (or the project .env). Read from the file, never from the shell: an older
# key set in the Windows environment would otherwise win.
openrouter_key() {
  local f v k=""
  for f in "$REPO/lmsrag/.env" "$REPO/.env"; do
    v=$(grep -hE '^OPENROUTER_API_KEY=' "$f" 2>/dev/null | tail -1 | cut -d= -f2- | tr -d '\r"')
    [ -n "$v" ] && k=$v
  done
  printf '%s' "$k"
}
quiet() { grep -vE '^\s*$' | tail -"${1:-3}"; }

# ---------- docker helpers ----------

ensure_docker() {
  docker info >/dev/null 2>&1 && return
  local exe="/c/Program Files/Docker/Docker/Docker Desktop.exe"
  [ -x "$exe" ] || die "Docker is not running and Docker Desktop was not found at $exe"
  log "Starting Docker Desktop"
  ("$exe" >/dev/null 2>&1 &)
  for _ in $(seq 1 90); do docker info >/dev/null 2>&1 && return; sleep 2; done
  die "Docker did not start within 180 s"
}

svc() { docker compose -f "$REPO/deploy/docker-compose.yml" --env-file "$REPO/.env" "$@"; }

mdc() {
  (cd "$MOODLE_DOCKER_DIR" &&
    MOODLE_DOCKER_WWWROOT=$(winpath "$MOODLE_SRC") MOODLE_DOCKER_DB=pgsql bin/moodle-docker-compose "$@")
}

# moodle-docker-compose prints "Including local options..." on stdout, so pick the id out.
container_of() { mdc ps -q "$1" 2>/dev/null | grep -E '^[0-9a-f]{12,}$' | tail -1; }
web() { container_of webserver; }
mphp() { docker exec "$(web)" php "$@"; }
dbq() { docker exec "$(container_of db)" psql -U moodle -d moodle -tAc "$1" 2>/dev/null | tr -d '\r'; }

wait_healthy() {
  local name=$1 s=""
  for _ in $(seq 1 100); do
    s=$(docker inspect -f '{{.State.Health.Status}}' "$name" 2>/dev/null || true)
    [ "$s" = healthy ] && return 0
    sleep 3
  done
  die "$name is not healthy (last state: ${s:-missing}); see: docker logs $name"
}

in_volume() { MSYS_NO_PATHCONV=1 docker run --rm -v "$SRC_VOL:/dst" "$HELPER_IMAGE" sh -c "$1"; }

# ---------- service P3-05 ----------

current_ollama_url() {
  docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$SERVICE_CONTAINER" 2>/dev/null |
    sed -n 's/^OLLAMA_BASE_URL=//p'
}

check_llm() {
  local url=$1 m; m=$(model)
  for _ in 1 2 3 4 5 6; do
    curl -fsS -m 20 "$url/api/tags" 2>/dev/null | grep -q "\"$m\"" && return 0
    sleep 5
  done
  return 1
}

start_service() {
  local url=${1:-$(current_ollama_url)}
  [ -f "$REPO/.env" ] || die "Missing $REPO/.env (copy deploy/.env.example and set the secrets)"
  if [ -n "$url" ]; then export OLLAMA_BASE_URL=$url; fi
  local models=${SERVICE_MODELS:-$(env_value SERVICE_MODELS)}
  if [ "${models:-v2}" != v1 ] && [ ! -f "$REPO/lmsrag/artifacts/v2/models/service_v2.json" ]; then
    die "The v2 service needs lmsrag/artifacts/v2/models/service_v2.json: python -m lmsrag.service.models_v2 build"
  fi
  if [ "$(backend)" = openrouter ]; then
    OPENROUTER_API_KEY=$(openrouter_key)
    [ -n "$OPENROUTER_API_KEY" ] || die "LLM_BACKEND=openrouter needs OPENROUTER_API_KEY in lmsrag/.env"
    export OPENROUTER_API_KEY
    log "Starting service P3-05, models ${models:-v2} (LLM: OpenRouter $(model))"
  else
    log "Starting service P3-05, models ${models:-v2} (LLM: ${OLLAMA_BASE_URL:-$(env_value OLLAMA_BASE_URL)})"
  fi
  # --build: the image holds the service code, so rebuild it (cached unless lmsrag/ changed)
  svc up -d --build 2>&1 | quiet
  wait_healthy "$SERVICE_CONTAINER"
  ok "service healthy at http://localhost:8800 ($(curl -fsS -m 5 http://localhost:8800/health 2>/dev/null || echo '?'))"
}

cmd_llm() {
  local url=${1:-}
  [[ $url =~ ^https?://[^[:space:]]+$ ]] || die "Usage: dev.sh llm https://<name>.trycloudflare.com"
  url=${url%/}
  log "Checking $url serves $(model)"
  check_llm "$url" || die "$url does not answer /api/tags with $(model). Is cell 3 of the Kaggle notebook running?"
  ok "LLM reachable"
  ensure_docker
  start_service "$url"
  docker exec "$SERVICE_CONTAINER" python -c \
    "import os,urllib.request; urllib.request.urlopen(os.environ['OLLAMA_BASE_URL']+'/api/tags', timeout=20)" &&
    ok "service container reaches the LLM"
}

# ---------- Moodle ----------

ensure_moodle_files() {
  if [ ! -x "$MOODLE_DOCKER_DIR/bin/moodle-docker-compose" ]; then
    log "Cloning moodle-docker into $MOODLE_DOCKER_DIR"
    git clone -q https://github.com/moodlehq/moodle-docker.git "$MOODLE_DOCKER_DIR"
  fi
  if [ ! -f "$MOODLE_SRC/public/version.php" ]; then
    log "Cloning Moodle $MOODLE_BRANCH into $MOODLE_SRC (about 600 MB)"
    git clone -q -b "$MOODLE_BRANCH" --depth 1 https://github.com/moodle/moodle.git "$MOODLE_SRC"
  fi
  if [ ! -f "$MOODLE_SRC/config.php" ]; then
    log "Writing $MOODLE_SRC/config.php (developer debugging off)"
    cp "$MOODLE_DOCKER_DIR/config.docker-template.php" "$MOODLE_SRC/config.php"
    sed -i -E 's#^(\$CFG->(debug|debugdisplay|debugstringids|perfdebug|debugpageinfo) *=.*)#// demo-speed: \1#' \
      "$MOODLE_SRC/config.php"
  fi
  if [ ! -f "$MOODLE_DOCKER_DIR/zz-demo-speed.ini" ]; then
    printf '%s\n' 'opcache.validate_timestamps=0' 'opcache.memory_consumption=256' \
      'opcache.max_accelerated_files=20000' 'opcache.interned_strings_buffer=16' \
      'realpath_cache_size=4096K' 'realpath_cache_ttl=600' > "$MOODLE_DOCKER_DIR/zz-demo-speed.ini"
  fi
  if [ ! -f "$MOODLE_DOCKER_DIR/local.yml" ]; then
    log "Writing $MOODLE_DOCKER_DIR/local.yml (code and moodledata on Docker volumes)"
    cat > "$MOODLE_DOCKER_DIR/local.yml" <<EOF
# Written by $REPO/moodle/dev.sh. Serves Moodle from Docker volumes instead of the
# slow 9p bind mount of the Windows drive. Delete this file to go back.
services:
  webserver:
    volumes:
      - "$SRC_VOL:/var/www/html"
      - "$DATA_VOL:/var/www/moodledata"
      - "./zz-demo-speed.ini:/usr/local/etc/php/conf.d/zz-demo-speed.ini:ro"
volumes:
  $SRC_VOL:
    external: true
  $DATA_VOL:
    external: true
EOF
  fi
}

ensure_volumes() {
  docker volume create "$SRC_VOL" >/dev/null
  docker volume create "$DATA_VOL" >/dev/null
  if ! in_volume 'test -f /dst/public/version.php'; then
    log "Copying Moodle code into volume $SRC_VOL (one time; about 20 min on Windows)"
    MSYS_NO_PATHCONV=1 docker run --rm -v "$(winpath "$MOODLE_SRC"):/src:ro" -v "$SRC_VOL:/dst" "$HELPER_IMAGE" \
      sh -c 'cd /src && tar --exclude=./.git --exclude=./node_modules -cf - . | tar -xf - -C /dst && chmod -R a+rX /dst'
  fi
  copy_into_volume
}

# Plugin from the repo + config.php from MOODLE_SRC -> volume.
copy_into_volume() {
  MSYS_NO_PATHCONV=1 docker run --rm \
    -v "$(winpath "$PLUGIN_DIR"):/plugin:ro" -v "$(winpath "$MOODLE_SRC"):/src:ro" -v "$SRC_VOL:/dst" \
    "$HELPER_IMAGE" sh -c 'rm -rf /dst/public/local/aitutor && cp -r /plugin /dst/public/local/aitutor &&
      cp /src/config.php /dst/config.php && chmod -R a+rX /dst/public/local/aitutor /dst/config.php'
}

configure_plugin() {
  local token; token=$(env_value SERVICE_TOKEN)
  [ ${#token} -ge 32 ] || die "SERVICE_TOKEN in .env must have at least 32 characters"
  mphp admin/cli/cfg.php --component=local_aitutor --name=serviceurl --set=http://host.docker.internal:8800
  mphp admin/cli/cfg.php --component=local_aitutor --name=servicetoken --set="$token"
  # The salt must never change once learners have attempts: only set it when empty.
  if [ -z "$(mphp admin/cli/cfg.php --component=local_aitutor --name=idsalt 2>/dev/null | tr -d '\r\n')" ]; then
    mphp admin/cli/cfg.php --component=local_aitutor --name=idsalt --set="$(openssl rand -hex 32)"
  fi
  ok "plugin settings: service URL, token from .env, salt"
}

start_moodle() {
  ensure_moodle_files
  local running; running=$(web || true)
  ensure_volumes
  log "Starting Moodle containers"
  mdc up -d 2>&1 | quiet
  # ensure_volumes copied the plugin; a webserver that was already up keeps the old code in opcache (no file checks).
  if [ -n "$running" ]; then docker restart "$(web)" >/dev/null; fi
  # Selenium and exttests are only for Behat/PHPUnit; stop them to save RAM.
  for s in selenium exttests; do
    id=$(container_of "$s"); [ -n "$id" ] && docker stop "$id" >/dev/null || true
  done
  (cd "$MOODLE_DOCKER_DIR" && MOODLE_DOCKER_WWWROOT=$(winpath "$MOODLE_SRC") MOODLE_DOCKER_DB=pgsql \
    bin/moodle-docker-wait-for-db >/dev/null)
  if [ "$(dbq "select 1 from information_schema.tables where table_name='m_config'")" != 1 ]; then
    log "Installing the Moodle database (several minutes)"
    mphp admin/cli/install_database.php --agree-license --fullname="Moodle Demo" --shortname=demo \
      --adminpass="$ADMIN_PASS" --adminemail=admin@example.com | tail -2
  fi
  mphp admin/cli/upgrade.php --non-interactive | tail -1
  # Language strings and templates of the copied plugin may be cached from the previous code.
  mphp admin/cli/purge_caches.php
  configure_plugin
  if [ "$(dbq "select 1 from m_course where shortname='TOAN-DEMO'")" != 1 ]; then
    log "Creating demo course and accounts"
    mphp public/local/aitutor/cli/setup_demo.php --password="$DEMO_PASS" | tail -1
  fi
}

cmd_sync() {
  ensure_docker
  log "Copying plugin and config.php into the Moodle volume"
  copy_into_volume
  # opcache does not re-check files, so the new code needs a restart.
  docker restart "$(web)" >/dev/null
  mphp admin/cli/upgrade.php --non-interactive | tail -1
  mphp admin/cli/purge_caches.php
  ok "plugin synced; reload the page"
}

# ---------- status / misc ----------

cmd_status() {
  log "Status"
  local s url t mtoken etoken
  for c in "$SERVICE_CONTAINER" deploy-db-1; do
    s=$(docker inspect -f '{{.State.Status}}' "$c" 2>/dev/null || echo missing)
    [ "$s" = running ] && ok "$c running" || bad "$c $s"
  done
  [ -n "$(web)" ] && ok "Moodle webserver running" || bad "Moodle webserver not running"
  curl -fsS -m 5 http://localhost:8800/health >/dev/null 2>&1 && ok "service /health" || bad "service /health"
  if [ "$(backend)" = openrouter ]; then
    # /key costs nothing; it shows the credit left (keep about 1.5 USD for the demo)
    t=$(docker exec "$SERVICE_CONTAINER" python -c "from lmsrag import llm_client as c; d = c.openrouter_key_info(); d = d.get('data', d); print(round(d['limit_remaining'], 2) if d.get('limit_remaining') is not None else 'no limit')" 2>/dev/null | tail -1)
    [ -n "$t" ] && ok "LLM OpenRouter $(model), credit left: $t USD" || bad "OpenRouter key refused or unset (OPENROUTER_API_KEY in lmsrag/.env)"
  else
    url=$(current_ollama_url)
    if [ -n "$url" ] && curl -fsS -m 15 "$url/api/tags" 2>/dev/null | grep -q "\"$(model)\""; then
      ok "LLM $url serves $(model)"
    else
      bad "LLM ${url:-unset} does not answer (Kaggle tunnel down? run: dev.sh llm <url>)"
    fi
  fi
  t=$(curl -s -o /dev/null -w '%{http_code} %{time_total}' -m 60 http://localhost:8000/login/index.php || true)
  [ "${t%% *}" = 200 ] && ok "Moodle http://localhost:8000 (${t#* }s)" || bad "Moodle login page: ${t:-no answer}"
  if [ -n "$(web)" ]; then
    docker exec "$(web)" curl -fsS -m 5 http://host.docker.internal:8800/health >/dev/null 2>&1 &&
      ok "Moodle container reaches the service" || bad "Moodle container cannot reach the service"
    mtoken=$(mphp admin/cli/cfg.php --component=local_aitutor --name=servicetoken 2>/dev/null | tr -d '\r\n')
    etoken=$(env_value SERVICE_TOKEN)
    [ -n "$mtoken" ] && [ "$mtoken" = "$etoken" ] && ok "plugin token matches .env" ||
      bad "plugin token differs from .env (run: dev.sh up)"
  fi
}

cmd_stop() {
  log "Stopping (data is kept)"
  [ -x "$MOODLE_DOCKER_DIR/bin/moodle-docker-compose" ] && mdc stop >/dev/null 2>&1 || true
  svc stop >/dev/null 2>&1 || true
  ok "stopped; start again with: dev.sh up"
}

cmd_cron() {
  mphp admin/cli/scheduled_task.php --execute='\local_aitutor\task\sync_attempts'
}

cmd_up() {
  ensure_docker
  start_service "${1:-}"
  start_moodle
  cmd_status
  cat <<EOF

Moodle:  http://localhost:8000   admin / $ADMIN_PASS   teacher gv.demo, learners hs01..hs10 / $DEMO_PASS
Next:    gv.demo -> course "Toan - Demo" -> More -> AI tutor: tasks
EOF
}

usage() {
  cat <<'EOF'
Usage: bash moodle/dev.sh <command>

  up [LLM_URL]   start Docker, the service and Moodle; install and configure on first run
  llm URL        point the service at a new Kaggle tunnel (https://....trycloudflare.com)
  sync           copy the plugin from the repo into Moodle after editing it
  status         check every link: service, LLM, Moodle, token
  cron           run the /sync scheduled task now
  stop           stop all containers (data is kept)

Environment: MOODLE_DOCKER_DIR (/d/moodle-docker), MOODLE_SRC (/d/moodle-src),
             ADMIN_PASS (test), DEMO_PASS (Demo#2026)
EOF
}

case "${1:-help}" in
  up)     shift; cmd_up "${1:-}" ;;
  llm)    shift; cmd_llm "${1:-}" ;;
  sync)   cmd_sync ;;
  status) cmd_status ;;
  cron)   cmd_cron ;;
  stop)   cmd_stop ;;
  help|-h|--help) usage ;;
  *) usage; exit 1 ;;
esac
