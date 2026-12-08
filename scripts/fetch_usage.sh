#!/usr/bin/env bash
# Read-only: download the hourly Cloud Monitoring metrics behind the A7 cost
# discussion (Cloud Run requests and billable instance time, Firestore document
# reads/writes/deletes, Cloud Storage API requests) into usage/.
# Monitoring keeps these after terraform destroy. Summarise with summarise_usage.py.
set -euo pipefail
PROJECT=${PROJECT:-comm034-prakadeesh-2026}
START=${START:-2026-11-30T00:00:00Z}
END=$(date -u +%Y-%m-%dT%H:00:00Z)
OUT_DIR=${OUT_DIR:-usage}
TOKEN=$(gcloud auth print-access-token | tr -d '\r')
mkdir -p "$OUT_DIR"
for METRIC in run.googleapis.com/request_count \
              run.googleapis.com/container/billable_instance_time \
              firestore.googleapis.com/document/read_count \
              firestore.googleapis.com/document/write_count \
              firestore.googleapis.com/document/delete_count \
              storage.googleapis.com/api/request_count; do
  OUT="$OUT_DIR/${METRIC%%.*}_${METRIC##*/}.json"
  curl -sSG "https://monitoring.googleapis.com/v3/projects/$PROJECT/timeSeries" \
    -H "Authorization: Bearer $TOKEN" \
    --data-urlencode "filter=metric.type=\"$METRIC\"" \
    --data-urlencode "interval.startTime=$START" \
    --data-urlencode "interval.endTime=$END" \
    --data-urlencode "aggregation.alignmentPeriod=3600s" \
    --data-urlencode "aggregation.perSeriesAligner=ALIGN_SUM" \
    -o "$OUT"
  echo "$OUT: $(wc -c < "$OUT") bytes"
done
