#!/usr/bin/env bash
# Renders the Minsk weather, traffic, store tablets, BMW, ELAND logo, exchange rate and animation screens and pushes them to the Tidbyt.
# Weather comes from Yandex at most once an hour (free key: 30 requests a day).
# Needs TIDBYT_DEVICE_ID, TIDBYT_API_TOKEN, YANDEX_WEATHER_KEY, STATUS_URL, STATUS_READ_KEY (from ../.env locally, from secrets on GitHub).
# FETCH_WEATHER=true|false forces the weather request on or off; without it the cache age decides.
# Usage: update.sh [--no-push]
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$DIR")"
if [[ -f "$ROOT/.env" ]]; then set -a; . "$ROOT/.env"; set +a; fi
PIXLET="$(command -v pixlet || echo /opt/homebrew/bin/pixlet)"

CACHE="${WEATHER_CACHE:-$DIR/weather.json}"

fetch="${FETCH_WEATHER:-}"
if [[ -z "$fetch" ]]; then
  if [[ -n "$(find "$CACHE" -mmin -60 2>/dev/null)" ]]; then fetch=false; else fetch=true; fi
fi

if [[ "$fetch" == true ]]; then
  TMP="$CACHE.tmp"
  CODE=$(curl -s -m 20 -o "$TMP" -w '%{http_code}' \
    -H "X-Yandex-Weather-Key: $YANDEX_WEATHER_KEY" \
    "https://api.weather.yandex.ru/v2/forecast?lat=53.902735&lon=27.555691&limit=1&hours=false")
  if [[ "$CODE" == 200 ]]; then
    mv "$TMP" "$CACHE"
  else
    echo "weather request failed: HTTP $CODE $(head -c 200 "$TMP" 2>/dev/null)" >&2
    rm -f "$TMP"
    # keep the old data, retry in about 10 minutes rather than on every run
    [[ -f "$CACHE" ]] && python3 -I -c 'import os,sys,time; t=time.time()-3000; os.utime(sys.argv[1],(t,t))' "$CACHE"
  fi
fi

ARGS=()
if [[ -s "$CACHE" ]]; then
  while IFS= read -r line; do ARGS+=("$line"); done < <(python3 -I -c '
import json, sys, time
d = json.load(open(sys.argv[1]))
f = d.get("fact") or {}
# data older than 3 hours is not shown
if "temp" in f and time.time() - d.get("now", 0) < 3 * 3600:
    print("temp=%d" % f["temp"])
    if "feels_like" in f:
        print("feels=%d" % f["feels_like"])
    print("cond=%s" % f.get("condition", ""))
' "$CACHE" 2>/dev/null)
fi

echo "weather: ${ARGS[*]:-none}"
OUT="$DIR/minsk.webp"
"$PIXLET" render "$DIR/minsk.star" ${ARGS[@]+"${ARGS[@]}"} -o "$OUT" || exit 1
TRAFFIC_OUT="$DIR/traffic.webp"
"$PIXLET" render "$ROOT/traffic/traffic.star" -o "$TRAFFIC_OUT" || exit 1
TABLETS_OUT="$DIR/tablets.webp"
"$PIXLET" render "$ROOT/tablets/tablets.star" url="${STATUS_URL:-}" key="${STATUS_READ_KEY:-}" -o "$TABLETS_OUT" || exit 1
CAR_OUT="$DIR/car.webp"
"$PIXLET" render "$ROOT/car/car.star" url="${STATUS_URL:-}" key="${STATUS_READ_KEY:-}" -o "$CAR_OUT" || exit 1
# car location: the map window is cut here, so the coordinates are never printed or stored
CARMAP_OUT="$DIR/carmap.webp"
MAPARGS=()
if [[ -n "${STATUS_URL:-}" && -n "${STATUS_READ_KEY:-}" ]]; then
  while IFS= read -r line; do MAPARGS+=("$line"); done < <(curl -s -m 20 -H "Authorization: Bearer $STATUS_READ_KEY" "$STATUS_URL/car" | python3 "$ROOT/carmap/crop.py" 2>/dev/null)
fi
echo "carmap: $(printf '%s ' "${MAPARGS[@]+"${MAPARGS[@]}"}" | grep -oE 'zoom=[a-z]+|far=[0-9]+' | tr '\n' ' ')"
"$PIXLET" render "$ROOT/carmap/carmap.star" ${MAPARGS[@]+"${MAPARGS[@]}"} -o "$CARMAP_OUT" || exit 1
ELAND_OUT="$DIR/eland.webp"
"$PIXLET" render "$ROOT/eland/eland.star" -o "$ELAND_OUT" || exit 1
RATES=()
while IFS= read -r line; do
  if [[ "$line" == \#* ]]; then echo "rates: $line"; else RATES+=("$line"); fi
done < <(python3 -I "$ROOT/rates/fetch_rates.py" "$ROOT/rates/cache.json" 2>&1)
echo "rates: ${RATES[*]:0:6}"
RATES_OUT="$DIR/rates.webp"
"$PIXLET" render "$ROOT/rates/rates.star" ${RATES[@]+"${RATES[@]}"} -o "$RATES_OUT" || exit 1
# animations made by fun/make_fun.py: folder and file name, then the installation id
FUN=(snow:snow truck:elandtruck balcony_evening:balcony)
# installations taken off the device; delete once, then drop from this list
RETIRED=()
for item in "${FUN[@]}"; do
  name="${item%%:*}"
  "$PIXLET" render "$ROOT/$name/$name.star" -o "$DIR/$name.webp" || exit 1
done

if [[ "${1:-}" != "--no-push" ]]; then
  "$PIXLET" push --api-token "$TIDBYT_API_TOKEN" --installation-id minsk --background "$TIDBYT_DEVICE_ID" "$OUT" || exit 1
  "$PIXLET" push --api-token "$TIDBYT_API_TOKEN" --installation-id minsktraffic --background "$TIDBYT_DEVICE_ID" "$TRAFFIC_OUT" || exit 1
  "$PIXLET" push --api-token "$TIDBYT_API_TOKEN" --installation-id grandfartablets --background "$TIDBYT_DEVICE_ID" "$TABLETS_OUT" || exit 1
  "$PIXLET" push --api-token "$TIDBYT_API_TOKEN" --installation-id eland --background "$TIDBYT_DEVICE_ID" "$ELAND_OUT" || exit 1
  "$PIXLET" push --api-token "$TIDBYT_API_TOKEN" --installation-id bmw --background "$TIDBYT_DEVICE_ID" "$CAR_OUT" || exit 1
  "$PIXLET" push --api-token "$TIDBYT_API_TOKEN" --installation-id bmwmap --background "$TIDBYT_DEVICE_ID" "$CARMAP_OUT" || exit 1
  "$PIXLET" push --api-token "$TIDBYT_API_TOKEN" --installation-id rates --background "$TIDBYT_DEVICE_ID" "$RATES_OUT" || exit 1
  for id in ${RETIRED[@]+"${RETIRED[@]}"}; do
    "$PIXLET" list --api-token "$TIDBYT_API_TOKEN" "$TIDBYT_DEVICE_ID" 2>/dev/null | grep -qw "$id" \
      && "$PIXLET" delete --api-token "$TIDBYT_API_TOKEN" "$TIDBYT_DEVICE_ID" "$id" && echo "deleted installation $id"
  done
  for item in "${FUN[@]}"; do
    "$PIXLET" push --api-token "$TIDBYT_API_TOKEN" --installation-id "${item##*:}" --background "$TIDBYT_DEVICE_ID" "$DIR/${item%%:*}.webp" || exit 1
  done
fi
