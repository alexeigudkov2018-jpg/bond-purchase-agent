#!/usr/bin/env bash
# Publish the self-contained dashboard to the GitHub Pages remote.
#
# Deploy model (important):
#   Always commit ON TOP OF current pages/main in a worktree.
#   Never `git push` a feature-branch HEAD onto pages/main (that required
#   force-pushes and wiped scheduled candle auto-updates).
#
# Before build/publish:
#   Fetch pages/main and merge fresher market CSVs into the working tree so
#   SKIP_ISS_CANDLES agent builds cannot ship stale instruments.
#
# Token resolution (first match wins):
#   1. $PAGES_GITHUB_TOKEN / $GH_TOKEN
#   2. repo-local .env (PAGES_GITHUB_TOKEN=… / GH_TOKEN=…)
#   3. ~/.git-credentials entry for github.com
#
# Optional:
#   PAGES_GITHUB_URL  — defaults to https://github.com/alexeigudkov2018-jpg/bond-purchase-agent.git
#   --no-build        — legacy flag from build_dashboard.py; market sync still runs and
#                       a publish rebuild is forced unless PAGES_PUBLISH_NO_REBUILD=1
#   SKIP_PAGES_PUBLISH=1 inside a nested build prevents re-entry
#   PAGES_PUBLISH_NO_REBUILD=1 — emergency: push already-built HTML only (still syncs CSVs into commit)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PAGES_URL="${PAGES_GITHUB_URL:-https://github.com/alexeigudkov2018-jpg/bond-purchase-agent.git}"
NO_BUILD=0
for arg in "$@"; do
  case "$arg" in
    --no-build) NO_BUILD=1 ;;
  esac
done

# Load repo-local .env without printing values.
if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

TOKEN="${PAGES_GITHUB_TOKEN:-${GH_TOKEN:-}}"

if [[ -z "${TOKEN}" && -f "${HOME}/.git-credentials" ]]; then
  # Prefer x-access-token / password field from a github.com credential line.
  TOKEN="$(
    python3 - <<'PY'
from pathlib import Path
import re
text = Path.home().joinpath(".git-credentials").read_text(encoding="utf-8", errors="ignore")
for line in text.splitlines():
    line = line.strip()
    if "github.com" not in line:
        continue
    m = re.match(r"https?://([^:@/]+):([^@/]+)@github\.com", line)
    if m:
        user, password = m.group(1), m.group(2)
        print(password if user.lower() in {"x-access-token", "token", "oauth2", "git"} else password)
        break
    m = re.match(r"https?://([^@/]+)@github\.com", line)
    if m:
        print(m.group(1))
        break
PY
  )"
fi

if [[ -z "${TOKEN}" ]]; then
  echo "Missing PAGES_GITHUB_TOKEN (or GH_TOKEN / .env / ~/.git-credentials)."
  echo "Add a GitHub PAT in Cursor → Environment → Secrets as PAGES_GITHUB_TOKEN, then re-run:"
  echo "  bash scripts/publish_github_pages.sh"
  exit 2
fi

path_part="${PAGES_URL#https://github.com/}"
AUTH_URL="https://x-access-token:${TOKEN}@github.com/${path_part}"

if git remote get-url pages >/dev/null 2>&1; then
  git remote set-url pages "${PAGES_URL}"
else
  git remote add pages "${PAGES_URL}"
fi

echo "Fetching pages/main…"
git fetch --prune "${AUTH_URL}" "+refs/heads/main:refs/remotes/pages/main"

echo "Merging fresher market CSVs from pages/main (if any)…"
python3 scripts/sync_pages_market_data.py --ref pages/main

# After sync, Pages/Action is the candle source of truth. Rebuild with SKIP_ISS so a
# feature publish cannot hang on iss.moex.com from the agent VM and cannot ship the
# pre-sync stale workspace CSVs either. If CSVs are still older than 3 days, try ISS.
CANDLE_MAX="$(
  python3 - <<'PY'
from pathlib import Path
from scripts.sync_pages_market_data import max_trade_date
paths = [
    Path("data/clean/candles_extra_daily.csv"),
    Path("data/clean/prices_daily.csv"),
]
latest = ""
for p in paths:
    if p.exists():
        latest = max(latest, max_trade_date(p.read_text(encoding="utf-8")))
print(latest)
PY
)"
NEED_ISS="$(
  python3 - <<PY
import datetime
raw = "${CANDLE_MAX}".strip()
today = datetime.date.today()
try:
    d = datetime.date.fromisoformat(raw) if raw else datetime.date(1970, 1, 1)
except ValueError:
    d = datetime.date(1970, 1, 1)
print("1" if (today - d).days > 3 else "0")
PY
)"

if [[ "${PAGES_PUBLISH_NO_REBUILD:-0}" != "1" ]]; then
  if [[ "${NEED_ISS}" == "1" ]]; then
    echo "Rebuilding dashboard for publish (CSVs stale max=${CANDLE_MAX:-—}; ISS enabled)…"
    env -u SKIP_ISS_CANDLES SKIP_PAGES_PUBLISH=1 python3 scripts/build_dashboard.py
  else
    echo "Rebuilding dashboard for publish (using synced CSVs max=${CANDLE_MAX}; SKIP_ISS)…"
    SKIP_ISS_CANDLES=1 SKIP_PAGES_PUBLISH=1 python3 scripts/build_dashboard.py
  fi
elif [[ "${NO_BUILD}" -eq 0 ]]; then
  SKIP_ISS_CANDLES=1 SKIP_PAGES_PUBLISH=1 python3 scripts/build_dashboard.py
fi

if [[ ! -f dashboard.html || ! -f index.html ]]; then
  echo "dashboard.html / index.html missing after build" >&2
  exit 1
fi
if ! cmp -s dashboard.html index.html; then
  echo "dashboard.html and index.html differ after build" >&2
  exit 1
fi

# Also keep the working-tree branch honest (Origin PR), but do not push it to Pages.
if [[ -n "$(git status --porcelain -- dashboard.html index.html data/clean/prices_daily.csv data/clean/candles_extra_daily.csv data/clean/indices_daily.csv 2>/dev/null || true)" ]]; then
  git add dashboard.html index.html \
    data/clean/prices_daily.csv data/clean/candles_extra_daily.csv data/clean/indices_daily.csv \
    2>/dev/null || true
  git commit -m "dashboard: rebuild HTML twins for GitHub Pages" || true
fi

SOURCE_COMMIT="$(git rev-parse HEAD)"
STAMP="$(TZ=Europe/Moscow date '+%Y-%m-%d %H:%M МСК')"
WT="$(mktemp -d "${TMPDIR:-/tmp}/pages-publish.XXXXXX")"
cleanup() {
  git worktree remove --force "${WT}" >/dev/null 2>&1 || true
  rm -rf "${WT}"
}
trap cleanup EXIT

echo "Deploying onto pages/main via worktree (no force-push)…"
git worktree add --detach "${WT}" pages/main

# Bring feature/code paths from the source commit; keep Pages-only history (almanac, etc.).
CODE_PATHS=(
  scripts/publish_github_pages.sh
  scripts/sync_pages_market_data.py
  scripts/refresh_moex_daily.py
  scripts/build_dashboard.py
  scripts/stock_radar_div.py
  scripts/fetch_fundamentals.py
  data/fundamentals.csv
  data/reference/dividend_forecast.csv
  data/derived/stock_radar_div.json
  tests/test_stock_radar_div.py
  tests/test_fetch_fundamentals.py
  .github/workflows/update-dashboard.yml
  data/clean/ofz_curve_daily.csv
  bond-agent.js
  bond-agent.css
  bond-floaters-aaa.js
  bond-floaters-aaa.css
  signal-board.js
  signal-board.css
  fundamentals-tab.js
  fundamentals-tab.css
  fundamentals-tech.js
  fundamentals-report.js
  vendor/pptxgen.bundle.js
  vendor/html2canvas.min.js
  scripts/fundamentals_pack.py
  scripts/demo_fundamentals_playwright.py
  scripts/verify_fundamentals_ranking.py
  tests/test_fundamentals_pack.py
  tests/test_bond_agent.py
  finance-calc.js
  finance-calc.css
  tests/test_finance_calc.py
  tests/test_candle_strategies.py
  larry-williams.js
  larry-williams.css
  macro-radar.js
  macro-radar.css
  macro-home.js
  macro-home.css
  online-recursion.js
  online-recursion.css
  phase-trail.js
  phase-trail.css
  range-oscillator.js
  range-oscillator.css
  zone-clusters.js
  zone-clusters.css
  vol-terrain.js
  vol-terrain.css
  rrg-agent.js
  rrg-agent.css
  risk-ladder.js
  risk-ladder.css
  scripts/risk_ladder.py
  data/clean/yndx_legacy_daily.csv
  data/derived/risk_ladder.json
  credit-equity.js
  credit-equity.css
  scripts/credit_equity_stack.py
  data/clean/credit_indices_daily.csv
  data/derived/credit_equity_stack.json
  indices-stocks.js
  indices-stocks.css
  sentiment-hub.js
  sentiment-hub.css
  chart-draw-overlay.js
  chart-draw-overlay.css
  chart-lab.js
  chart-lab.css
  series-resolver.js
  time-align.js
  structure-markup.js
  candle-tiers.js
  scripts/build_series_catalog.py
  data/derived/series_catalog.json
  pcr-imoex-widget.js
  bullish-percent.js
  pring-steps.js
  pring-steps.css
  pring-stocks.js
  pring-stocks.css
  tests/test_pring_stocks.py
  rowland.js
  rowland.css
  tests/test_rowland.py
  pivots.js
  pivots.css
  tests/test_pivots.py
  scripts/indices_stocks_scan.py
  data/clean/breadth_indices_daily.csv
  data/derived/indices_stocks_scan.json
  yardeni-macro.js
  yardeni-macro.css
  scripts/fetch_yardeni_macro.py
  data/yardeni_macro.json
  data/derived/yardeni_macro.json
  tests/test_yardeni_macro.py
  macro-pulse.js
  macro-pulse.css
  scripts/fetch_macro_pulse.py
  data/macro_pulse.json
  data/derived/macro_pulse.json
  tests/test_macro_pulse.py
  scripts/forts_basis.py
  forts-basis.js
  forts-basis.css
  data/derived/forts_basis.json
  tests/test_forts_basis.py
  scripts/futoi_sentiment.py
  data/derived/futoi_sentiment.json
  tests/test_futoi_sentiment.py
  scripts/retail_flows.py
  data/derived/retail_flows.json
  tests/test_retail_flows.py
)
EXISTING_PATHS=()
for p in "${CODE_PATHS[@]}"; do
  if git cat-file -e "${SOURCE_COMMIT}:${p}" 2>/dev/null; then
    EXISTING_PATHS+=("${p}")
  fi
done
if ((${#EXISTING_PATHS[@]})); then
  git -C "${WT}" checkout "${SOURCE_COMMIT}" -- "${EXISTING_PATHS[@]}"
fi

# Overlay freshly built HTML + synced market CSVs from the working tree.
mkdir -p "${WT}/data/clean"
cp -f "${ROOT}/dashboard.html" "${ROOT}/index.html" "${WT}/"
cp -f "${ROOT}/data/clean/prices_daily.csv" "${WT}/data/clean/prices_daily.csv"
cp -f "${ROOT}/data/clean/candles_extra_daily.csv" "${WT}/data/clean/candles_extra_daily.csv"
cp -f "${ROOT}/data/clean/indices_daily.csv" "${WT}/data/clean/indices_daily.csv"

# Copy updated publish helpers from working tree too (covers uncommitted local fixes).
cp -f "${ROOT}/scripts/publish_github_pages.sh" "${WT}/scripts/publish_github_pages.sh"
cp -f "${ROOT}/scripts/sync_pages_market_data.py" "${WT}/scripts/sync_pages_market_data.py"

git -C "${WT}" add -A
if git -C "${WT}" diff --cached --quiet; then
  echo "pages: nothing new to publish (worktree clean)"
else
  git -C "${WT}" -c user.name="cursor-agent" -c user.email="cursor-agent@users.noreply.github.com" \
    commit -m "dashboard: publish ${STAMP} (preserve market data)"
fi

push_once() {
  git -C "${WT}" push "${AUTH_URL}" "HEAD:refs/heads/main"
}

if ! push_once; then
  echo "pages: push rejected (likely concurrent Action) — retry once on fresh pages/main…"
  git fetch --prune "${AUTH_URL}" "+refs/heads/main:refs/remotes/pages/main"
  python3 scripts/sync_pages_market_data.py --ref pages/main
  SKIP_ISS_CANDLES=1 SKIP_PAGES_PUBLISH=1 python3 scripts/build_dashboard.py
  cp -f dashboard.html index.html
  git -C "${WT}" reset --hard pages/main
  if ((${#EXISTING_PATHS[@]})); then
    git -C "${WT}" checkout "${SOURCE_COMMIT}" -- "${EXISTING_PATHS[@]}"
  fi
  mkdir -p "${WT}/data/clean"
  cp -f "${ROOT}/dashboard.html" "${ROOT}/index.html" "${WT}/"
  cp -f "${ROOT}/data/clean/prices_daily.csv" "${WT}/data/clean/prices_daily.csv"
  cp -f "${ROOT}/data/clean/candles_extra_daily.csv" "${WT}/data/clean/candles_extra_daily.csv"
  cp -f "${ROOT}/data/clean/indices_daily.csv" "${WT}/data/clean/indices_daily.csv"
  cp -f "${ROOT}/scripts/publish_github_pages.sh" "${WT}/scripts/publish_github_pages.sh"
  cp -f "${ROOT}/scripts/sync_pages_market_data.py" "${WT}/scripts/sync_pages_market_data.py"
  git -C "${WT}" add -A
  if ! git -C "${WT}" diff --cached --quiet; then
    git -C "${WT}" -c user.name="cursor-agent" -c user.email="cursor-agent@users.noreply.github.com" \
      commit -m "dashboard: publish ${STAMP} (preserve market data, retry)"
  fi
  push_once
fi

# Keep Origin main aligned when we are already on main (best-effort, never force).
if [[ "$(git rev-parse --abbrev-ref HEAD)" == "main" ]]; then
  git push origin HEAD:main || echo "pages: origin push skipped/failed (non-fatal for Pages)"
fi
echo "Done. Site: https://alexeigudkov2018-jpg.github.io/bond-purchase-agent/"
