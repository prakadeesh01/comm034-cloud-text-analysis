import os
from concurrent.futures import ThreadPoolExecutor

from google.cloud import bigquery

BQ_DATASET = os.environ.get("BQ_DATASET", "text_analysis")

_bq = None

QUERIES = {
    "totals": """
        SELECT
          (SELECT COUNT(*) FROM `{ds}.files`) AS files,
          (SELECT COUNT(*) FROM `{ds}.requests`) AS requests
    """,
    "cache": """
        SELECT
          COUNTIF(cache_hit) AS hits,
          COUNTIF(NOT cache_hit) AS fresh,
          AVG(IF(cache_hit, duration_ms, NULL)) AS hit_ms,
          AVG(IF(NOT cache_hit, duration_ms, NULL)) AS fresh_ms,
          AVG(duration_ms) AS avg_ms
        FROM `{ds}.requests`
    """,
    "top_words": """
        SELECT w.word, SUM(w.count) AS total, COUNT(*) AS files
        FROM `{ds}.files`, UNNEST(top_words) AS w
        GROUP BY w.word
        ORDER BY total DESC, w.word
        LIMIT 15
    """,
    "top_starts": """
        SELECT s.word, SUM(s.count) AS total, COUNT(*) AS files
        FROM `{ds}.files`, UNNEST(sentence_starts) AS s
        GROUP BY s.word
        ORDER BY total DESC, s.word
        LIMIT 10
    """,
    "lengths": """
        SELECT
          SUM(sentence_count) AS sentences,
          SAFE_DIVIDE(SUM(mean_len * sentence_count), SUM(sentence_count)) AS weighted_mean,
          (SELECT PERCENTILE_CONT(median_len, 0.5) OVER () FROM `{ds}.files` LIMIT 1) AS median_of_medians,
          MIN(min_len) AS shortest,
          MAX(max_len) AS longest
        FROM `{ds}.files`
    """,
        "per_day": """
        SELECT DATE(created_at) AS day, COUNT(*) AS requests, COUNTIF(cache_hit) AS hits,
               AVG(duration_ms) AS avg_ms
        FROM `{ds}.requests`
        WHERE created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 14 DAY)
        GROUP BY day
        ORDER BY day DESC
    """,
    "popular": """
        SELECT sha256, ANY_VALUE(f.filename) AS filename,
               COUNT(*) AS requests, COUNT(DISTINCT r.filename) AS names
        FROM `{ds}.requests` AS r
        LEFT JOIN `{ds}.files` AS f USING (sha256)
        GROUP BY sha256
        ORDER BY requests DESC
        LIMIT 10
    """,
    "runs": """
        SELECT run_at, trigger, files_loaded, requests_loaded, duration_ms, status
        FROM `{ds}.pipeline_runs`
        ORDER BY run_at DESC
        LIMIT 5
    """,
}


def client():
    """Return a shared BigQuery client, creating it on first use.

    Returns:
        bigquery.Client.
    """
    global _bq
    if _bq is None:
        _bq = bigquery.Client()
    return _bq


def run_query(sql):
    """Run one report query against the warehouse dataset.

    Args:
        sql: query text with a {ds} placeholder for the dataset.
    Returns:
        List of result rows as dicts.
    """
    bq = client()
    ds = f"{bq.project}.{BQ_DATASET}"
    return [dict(row) for row in bq.query(sql.format(ds=ds)).result()]


def report():
    """Run every report query in parallel.

    Returns:
        Dict mapping query name to its list of rows.
    """
    with ThreadPoolExecutor(max_workers=len(QUERIES)) as pool:
        futures = {name: pool.submit(run_query, sql) for name, sql in QUERIES.items()}
    return {name: f.result() for name, f in futures.items()}