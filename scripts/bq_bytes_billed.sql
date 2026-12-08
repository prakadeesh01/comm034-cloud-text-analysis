-- BigQuery bytes billed per day and caller since 30 Nov 2026 (run in the BigQuery console).
SELECT
  DATE(creation_time, 'Europe/London') AS day,
  CASE
    WHEN user_email LIKE 'cf-warehouse-pipeline@%' THEN 'pipeline'
    WHEN user_email LIKE 'gateway@%' THEN 'report page'
    ELSE 'console'
  END AS caller,
  job_type,
  COUNT(*) AS jobs,
  COUNTIF(cache_hit) AS cache_hits,
  SUM(IFNULL(total_bytes_billed, 0)) AS bytes_billed
FROM `region-europe-west2`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time >= TIMESTAMP('2026-11-30')
GROUP BY day, caller, job_type
ORDER BY day, caller, job_type;
