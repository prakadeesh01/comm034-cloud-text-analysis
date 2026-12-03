import json
import os
import time
from datetime import datetime, timezone

import functions_framework
from google.cloud import bigquery, firestore
from google.cloud.firestore_v1.base_query import FieldFilter

BQ_DATASET = os.environ.get("BQ_DATASET", "text_analysis")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)

_bq = None
_fs = None


def clients():
    """Return shared BigQuery and Firestore clients, created on first use.

    Returns:
        Tuple of (bigquery.Client, firestore.Client).
    """
    global _bq, _fs
    if _bq is None:
        _bq = bigquery.Client()
        _fs = firestore.Client()
    return _bq, _fs


def table_id(bq, name):
    """Build the full ID of a warehouse table.

    Args:
        bq: BigQuery client.
        name: table name inside the dataset.
    Returns:
        String "project.dataset.table".
    """
    return f"{bq.project}.{BQ_DATASET}.{name}"


def watermark(bq, name):
    """Find the newest created_at already loaded into a table.

    Args:
        bq: BigQuery client.
        name: table name.
    Returns:
        A timezone-aware datetime, or the Unix epoch if the table is empty.
    """
    rows = bq.query(f"SELECT MAX(created_at) AS wm FROM `{table_id(bq, name)}`").result()
    wm = next(iter(rows)).wm
    return wm or EPOCH


def new_docs(fs, collection, since):
    """Stream Firestore documents created after a watermark.

    Args:
        fs: Firestore client.
        collection: collection name.
        since: datetime watermark.
    Returns:
        Iterator of DocumentSnapshot.
    """
    query = fs.collection(collection).where(filter=FieldFilter("created_at", ">", since))
    return query.stream()


def ranked(items):
    """Turn a list of word/count dicts into ranked rows.

    Args:
        items: list of {"word", "count"} dicts in rank order.
    Returns:
        List of {"rank", "word", "count"} dicts.
    """
    return [{"rank": i, "word": w["word"], "count": w["count"]} for i, w in enumerate(items, 1)]


def file_row(doc):
    """Flatten one analyses document into a files table row.

    Args:
        doc: Firestore snapshot from the analyses collection.
    Returns:
        Dict matching the files table schema.
    """
    d = doc.to_dict()
    results = json.loads(d["results_json"])
    s = results.get("sentence_lengths", {})
    return {
        "sha256": d.get("sha256", doc.id),
        "filename": d.get("filename"),
        "size_bytes": d.get("size_bytes"),
        "created_at": d["created_at"].isoformat(),
        "sentence_count": s.get("count"),
        "mean_len": s.get("mean"),
        "median_len": s.get("median"),
        "std_len": s.get("std"),
        "min_len": s.get("min"),
        "max_len": s.get("max"),
        "top_words": ranked(results.get("word_frequency", [])),
        "sentence_starts": ranked(results.get("sentence_starts", [])),
    }


def request_row(doc):
    """Flatten one requests document into a requests table row.

    Args:
        doc: Firestore snapshot from the requests collection.
    Returns:
        Dict matching the requests table schema.
    """
    d = doc.to_dict()
    return {
        "request_id": doc.id,
        "sha256": d.get("sha256"),
        "filename": d.get("filename"),
        "cache_hit": d.get("cache_hit"),
        "duration_ms": d.get("duration_ms"),
        "created_at": d["created_at"].isoformat(),
    }


def load(bq, name, rows):
    """Append rows to a table with a batch load job (free, unlike streaming).

    Args:
        bq: BigQuery client.
        name: table name.
        rows: list of dicts matching the table schema.
    Returns:
        Number of rows loaded.
    """
    if not rows:
        return 0
    tid = table_id(bq, name)
    config = bigquery.LoadJobConfig(
        schema=bq.get_table(tid).schema,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
    )
    bq.load_table_from_json(rows, tid, job_config=config).result()
    return len(rows)


@functions_framework.http
def run_pipeline(request):
    """HTTP entry point: copy new Firestore records into BigQuery.

    Args:
        request: Flask request with optional JSON {"trigger": "scheduler" | "manual"}.
    Returns:
        JSON summary of the run, status 200 or 500.
    """
    body = request.get_json(silent=True) or {}
    trigger = body.get("trigger", "manual")
    start = time.perf_counter()
    bq, fs = clients()
    run = {"run_at": datetime.now(timezone.utc).isoformat(), "trigger": trigger,
           "files_loaded": 0, "requests_loaded": 0, "status": "ok"}
    code = 200
    try:
        files = [file_row(d) for d in new_docs(fs, "analyses", watermark(bq, "files"))]
        reqs = [request_row(d) for d in new_docs(fs, "requests", watermark(bq, "requests"))]
        run["files_loaded"] = load(bq, "files", files)
        run["requests_loaded"] = load(bq, "requests", reqs)
    except Exception as e:
        run["status"] = f"error: {e}"[:500]
        code = 500
    run["duration_ms"] = (time.perf_counter() - start) * 1000
    load(bq, "pipeline_runs", [run])
    return run, code