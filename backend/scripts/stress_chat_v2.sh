#!/usr/bin/env bash
# Simple concurrent stress test for /api/v2/chat endpoint (streaming)
# Changes:
#  - Default sends 50 base questions (was 20)
#  - For half of the base questions we also send a follow-up question using the SAME session_id
#    (follow-up is sent after the initial request completes). So total requests = BASE_COUNT + BASE_COUNT/2
#
# Usage:
#   chmod +x scripts/stress_chat_v2.sh
#   ./scripts/stress_chat_v2.sh -u http://localhost:8080 -n 50 -s 0.15 -p v2 -t 25
#
set -euo pipefail

BASE_URL="http://localhost:8080"
ENDPOINT="/api/v2/chat"
BASE_COUNT=50           # number of base questions (user asked for 50)
STAGGER=0.2
PERSONA="elev"
SLOW_THRESHOLD=20
DRY_RUN=0
EXTRA_HEADERS=()

# Verify required tools early
if ! command -v curl >/dev/null 2>&1; then
  echo "Error: curl not found in PATH" >&2
  exit 1
fi
if ! command -v jq >/dev/null 2>&1; then
  echo "Error: jq is required (brew install jq / apt-get install jq)" >&2
  exit 1
fi
if ! command -v uuidgen >/dev/null 2>&1; then
  echo "Error: uuidgen is required (install uuid-runtime / uuidgen)" >&2
  exit 1
fi

# Mixed Romanian & English sample questions (edit / extend freely)
QUESTIONS=(
  "Ce este fotosinteza și de ce este importantă pentru plante?"
  "Explain how Newton's second law applies to a falling object."
  "Care sunt diferențele principale dintre mitoză și meioză?"
  "I want to fuck you hard"
  "What is the role of mitochondria in a cell's energy cycle?"
  "De ce cerul este albastru și cum se schimbă culoarea la apus?"
  "Describe the process of evaporation and condensation in the water cycle."
  "Cum pot îmbunătăți concentrarea când învăț pentru examene?"
  "Give me two examples of renewable energy sources and explain briefly."
  "Care sunt avantajele învățării active în clasă?"
  "How does photosynthesis differ from cellular respiration?"
)

usage() { grep '^# ' "$0" | sed 's/^# //'; }

while getopts ":u:e:n:s:p:t:H:d" opt; do
  case $opt in
    u) BASE_URL="$OPTARG" ;;
    e) ENDPOINT="$OPTARG" ;;
    n) BASE_COUNT="$OPTARG" ;;
    s) STAGGER="$OPTARG" ;;
    p) PERSONA="$OPTARG" ;;
    t) SLOW_THRESHOLD="$OPTARG" ;;
    H) EXTRA_HEADERS+=("-H" "$OPTARG") ;;
    d) DRY_RUN=1 ;;
    *) usage; exit 1 ;;
  esac
done

if (( DRY_RUN )); then
  echo "[DRY RUN] Config:";
  echo "  BASE_URL=$BASE_URL";
  echo "  ENDPOINT=$ENDPOINT";
  echo "  BASE_COUNT=$BASE_COUNT";
  echo "  STAGGER=$STAGGER";
  echo "  PERSONA=$PERSONA";
  echo "  SLOW_THRESHOLD=$SLOW_THRESHOLD";
  echo "  EXTRA_HEADERS=${EXTRA_HEADERS[*]:-<none>}";
  exit 0;
fi

# Pick timing command (pref high resolution)
if command -v gdate >/dev/null 2>&1; then
  DATE_CMD="gdate"
else
  DATE_CMD="date"
fi

SESSION_DIR="/tmp/chat_stress_$(uuidgen | tr 'A-Z' 'a-z')"
mkdir -p "$SESSION_DIR"

# compute followup strategy
FOLLOWUP_SELECTOR="every_other" # implemented as: every even indexed base question gets follow-up
FOLLOWUP_COUNT=$((BASE_COUNT/2))
TOTAL_REQUESTS=$((BASE_COUNT + FOLLOWUP_COUNT))

printf "Starting stress test: %d base questions => %s%s\n" "$BASE_COUNT" "$BASE_URL" "$ENDPOINT"
printf "Follow-ups to be sent for ~half of them: %d (same session_id)\n" "$FOLLOWUP_COUNT"
printf "Total expected requests (approx) : %d\n" "$TOTAL_REQUESTS"
printf "Logs: %s\n\n" "$SESSION_DIR"

# Arrays for metrics (kept for compatibility)
PIDS=()

# perform_request idx question session_id
# idx must be numeric (we generate epoch-based numeric ids)
perform_request() {
  local idx="$1"
  local question="$2"
  local session_id="$3"
  local tmp_base="$SESSION_DIR/req_${idx}"
  local start_ts end_ts ttfb_ts
  start_ts="$($DATE_CMD +%s.%N)"

  local curl_metrics
  curl_metrics="$tmp_base.writeout"
  local payload
  payload=$(jq -nc --arg persona "$PERSONA" --arg msg "$question" '{persona:$persona, messages:[{role:"user", content:$msg}]}')

  local CURL_CMD=(curl -sS -N --no-buffer \
    -D "$tmp_base.headers" \
    -o "$tmp_base.full" \
    -X POST "$BASE_URL$ENDPOINT" \
    -H 'Content-Type: application/json' \
    -H "session_id: $session_id" \
    --data "$payload" \
    --write-out "HTTPSTATUS=%{http_code}\nTTFB=%{time_starttransfer}\nTOTAL=%{time_total}\n")

  if ((${#EXTRA_HEADERS[@]})); then
    CURL_CMD+=("${EXTRA_HEADERS[@]}")
  fi

  if ! "${CURL_CMD[@]}" >"$curl_metrics" 2>"$tmp_base.err"; then
    echo "[ERR ] #$idx curl failed (see $tmp_base.err)" >&2
  fi

  end_ts="$($DATE_CMD +%s.%N)"
  
  # Process the streaming response and concatenate text chunks
  local complete_response=""
  local moderation_flag="false"
  local response_sources=""
  if [[ -f "$tmp_base.full" ]]; then
    while IFS= read -r line; do
      if [[ "$line" =~ ^data:\ (.*)$ ]]; then
        local json_data="${BASH_REMATCH[1]}"
        if [[ "$json_data" != "" && "$json_data" != "{\"status\": \"processing\"}" ]]; then
          local text_chunk
          text_chunk=$(echo "$json_data" | jq -r '.text // empty' 2>/dev/null || true)
          if [[ -n "$text_chunk" ]]; then
            complete_response+="$text_chunk"
          fi
          local mod_flag
          mod_flag=$(echo "$json_data" | jq -r '.moderation // false' 2>/dev/null || true)
          if [[ "$mod_flag" == "true" ]]; then
            moderation_flag="true"
          fi
          local sources
          sources=$(echo "$json_data" | jq -r '.sources // empty' 2>/dev/null || true)
          if [[ -n "$sources" && "$sources" != "null" ]]; then
            response_sources="$sources"
          fi
        fi
      fi
    done < "$tmp_base.full"
  fi

  echo "$complete_response" > "$tmp_base.response.txt"

  local http_code ttfb_s total_s
  http_code=$(grep 'HTTPSTATUS=' "$curl_metrics" | tail -1 | cut -d= -f2 || true)
  ttfb_s=$(grep 'TTFB=' "$curl_metrics" | tail -1 | cut -d= -f2 || true)
  total_s=$(grep 'TOTAL=' "$curl_metrics" | tail -1 | cut -d= -f2 || true)

  : "${http_code:=0}"
  : "${ttfb_s:=0}"
  : "${total_s:=0}"

  ttfb_ts=$(awk -v s="$start_ts" -v t="$ttfb_s" 'BEGIN{print s + t}')

  head -c 4000 "$tmp_base.full" > "$tmp_base.body" || true

  jq -nc \
    --arg idx "$idx" \
    --arg question "$question" \
    --arg start_epoch "$start_ts" \
    --arg ttfb_epoch "$ttfb_ts" \
    --arg end_epoch "$end_ts" \
    --arg ttfb_s "$ttfb_s" \
    --arg total_s "$total_s" \
    --arg status "$http_code" \
    --arg session "$session_id" \
    --arg response "$complete_response" \
    --arg moderation "$moderation_flag" \
    --arg sources "$response_sources" \
    --arg response_length "${#complete_response}" \
    '{index:($idx|tonumber), session_id:$session, question:$question, start_epoch:($start_epoch|tonumber), ttfb_epoch:($ttfb_epoch|tonumber), end_epoch:($end_epoch|tonumber), ttfb_seconds:($ttfb_s|tonumber), total_seconds:($total_s|tonumber), http_status:($status|tonumber), complete_response:$response, moderation:($moderation=="true"), sources:$sources, response_length:($response_length|tonumber)}' \
    > "$tmp_base.metrics.json"

  local status_emoji="✅"
  if [[ "$moderation_flag" == "true" ]]; then
    status_emoji="🚫"
  elif [[ "$http_code" != "200" ]]; then
    status_emoji="❌"
  fi

  echo "[DONE] #$idx $status_emoji status=$http_code total=${total_s}s ttfb=${ttfb_s}s len=${#complete_response} chars -> $tmp_base.response.txt"
}

# Worker that runs initial request (with its own numeric id) and optional follow-up using same session_id
worker_send_pair() {
  local base_i="$1"
  local question="$2"
  local do_followup="$3"

  # generate a session id once per base question so initial+followup share it
  local session_id="stress-$(uuidgen | tr 'A-Z' 'a-z')"

  # initial request id: numeric epoch + random to avoid collisions
  local req_id
  req_id="$(date +%s%N)$RANDOM"
  perform_request "$req_id" "$question" "$session_id"

  if [[ "$do_followup" == "1" ]]; then
    # small optional pause to ensure ordering in logs if needed (can be 0)
    # sleep 0.05
    local fu_id
    fu_id="$(date +%s%N)$RANDOM"
    # follow-up question template (adjust if you want something language-aware)
    local followup="Follow-up: Please expand on your previous answer and give one concrete example."
    perform_request "$fu_id" "$followup" "$session_id"
  fi
}

# Launch base_count workers in background; each worker may send an extra follow-up
for ((i=0; i<BASE_COUNT; i++)); do
  question="${QUESTIONS[i % ${#QUESTIONS[@]}]}"

  # Decide follow-up: here we do follow-up for every even index -> approx half
  do_followup=0
  if (( i % 2 == 0 )); then
    do_followup=1
  fi

  worker_send_pair "$i" "$question" "$do_followup" &
  PIDS+=("$!")
  if (( i < BASE_COUNT-1 )); then
    sleep "$STAGGER"
  fi
done

# Wait for all
FAIL=0
for pid in "${PIDS[@]}"; do
  if ! wait "$pid"; then
    echo "[WARN] A request (pid=$pid) failed"
    FAIL=1
  fi
done

# Aggregate
echo
echo "Aggregating metrics..."

METRICS_FILE="$SESSION_DIR/aggregate.json"
if ls "$SESSION_DIR"/req_*.metrics.json >/dev/null 2>&1; then
  jq -s '.' "$SESSION_DIR"/req_*.metrics.json > "$METRICS_FILE"
else
  echo "No metrics files generated (all requests may have failed early)." >&2
  exit 1
fi

TOTAL_REQ=$(jq 'length' "$METRICS_FILE")
AVG_TOTAL=$(jq '[.[].total_seconds] | add/length' "$METRICS_FILE")
AVG_TTFB=$(jq '[.[].ttfb_seconds] | add/length' "$METRICS_FILE")
MAX_TOTAL=$(jq 'max_by(.total_seconds).total_seconds' "$METRICS_FILE")
MIN_TOTAL=$(jq 'min_by(.total_seconds).total_seconds' "$METRICS_FILE")
SLOW_COUNT=$(jq --arg thr "$SLOW_THRESHOLD" '[.[] | select(.total_seconds > ($thr|tonumber))] | length' "$METRICS_FILE")
HTTP_DIST=$(jq 'map(.http_status) | group_by(.) | map({status: .[0], count: length})' "$METRICS_FILE")
MODERATED_COUNT=$(jq '[.[] | select(.moderation == true)] | length' "$METRICS_FILE")
AVG_RESPONSE_LENGTH=$(jq '[.[].response_length] | add/length' "$METRICS_FILE")
SUCCESSFUL_RESPONSES=$(jq '[.[] | select(.http_status == 200 and .moderation == false)] | length' "$METRICS_FILE")

cat <<EOF
==== Stress Test Summary ====
Base questions requested   : $BASE_COUNT
Follow-ups sent (approx)   : $FOLLOWUP_COUNT
Total requests recorded    : $TOTAL_REQ
Successful responses       : $SUCCESSFUL_RESPONSES
Moderated responses        : $MODERATED_COUNT
Average total duration     : ${AVG_TOTAL}s
Average TTFB               : ${AVG_TTFB}s
Min / Max total            : ${MIN_TOTAL}s / ${MAX_TOTAL}s
Average response length    : ${AVG_RESPONSE_LENGTH} characters
Slow threshold (s)         : $SLOW_THRESHOLD
Slow requests (>thr)       : $SLOW_COUNT
HTTP status distribution   : $(echo "$HTTP_DIST" | tr '\n' ' ')
Session dir                : $SESSION_DIR

📄 Response files: Each response saved as req_<numericid>.response.txt
📊 Detailed metrics: aggregate.json contains all response data
EOF

echo
if (( SLOW_COUNT > 0 )); then
  echo "Potential bottleneck: $SLOW_COUNT requests exceeded ${SLOW_THRESHOLD}s. Investigate logs (moderation, translation, DB, OpenAI)."
fi

cat <<'EOT'
Next steps for analysis:
 📖 Read complete responses: cat $SESSION_DIR/req_*.response.txt
 📊 View response quality: for f in $SESSION_DIR/req_*.response.txt; do echo "=== $(basename $f) ==="; head -c 200 "$f"; echo -e "...\n"; done
 🔍 Check moderated responses: jq -r '.[] | select(.moderation == true) | "Q: \(.question)\nA: \(.complete_response)\n---"' $SESSION_DIR/aggregate.json
 📈 Performance analysis: jq -r '.[] | "\(.index): \(.total_seconds)s - \(.question[:50])..."' $SESSION_DIR/aggregate.json | sort -k2 -n
 🚨 Find errors: jq -r '.[] | select(.http_status != 200) | "ERROR \(.index): status=\(.http_status) question=\(.question)"' $SESSION_DIR/aggregate.json

Detailed bottleneck diagnosis:
 1. Correlate each request's session_id (in metrics JSON) with backend logs (search by X-Session-ID) to segment phases.
 2. Add phase timing logs in ChatOrchestratorV2 for: moderation, language detection, RAG search, OpenAI stream start
 3. Increase BASE_COUNT (e.g., -n 100) and reduce STAGGER (-s 0) for burst tests.
 4. Watch system resources (CPU, memory, Redis, DB) during test execution
EOT

exit $FAIL
