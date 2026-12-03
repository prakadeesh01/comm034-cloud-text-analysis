resource "google_bigquery_dataset" "this" {
  project                    = var.project_id
  dataset_id                 = var.dataset_id
  location                   = var.region
  description                = "Warehouse for text analysis metadata (A5)"
  delete_contents_on_destroy = true
}

# One row per unique file content, keyed by SHA-256
resource "google_bigquery_table" "files" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.this.dataset_id
  table_id            = "files"
  deletion_protection = false

  time_partitioning {
    type  = "DAY"
    field = "created_at"
  }

  schema = jsonencode([
    { name = "sha256", type = "STRING", mode = "REQUIRED" },
    { name = "filename", type = "STRING", mode = "NULLABLE" },
    { name = "size_bytes", type = "INTEGER", mode = "NULLABLE" },
    { name = "created_at", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "sentence_count", type = "INTEGER", mode = "NULLABLE" },
    { name = "mean_len", type = "FLOAT", mode = "NULLABLE" },
    { name = "median_len", type = "FLOAT", mode = "NULLABLE" },
    { name = "std_len", type = "FLOAT", mode = "NULLABLE" },
    { name = "min_len", type = "INTEGER", mode = "NULLABLE" },
    { name = "max_len", type = "INTEGER", mode = "NULLABLE" },
    {
      name = "top_words", type = "RECORD", mode = "REPEATED",
      fields = [
        { name = "rank", type = "INTEGER", mode = "NULLABLE" },
        { name = "word", type = "STRING", mode = "NULLABLE" },
        { name = "count", type = "INTEGER", mode = "NULLABLE" },
      ]
    },
    {
      name = "sentence_starts", type = "RECORD", mode = "REPEATED",
      fields = [
        { name = "rank", type = "INTEGER", mode = "NULLABLE" },
        { name = "word", type = "STRING", mode = "NULLABLE" },
        { name = "count", type = "INTEGER", mode = "NULLABLE" },
      ]
    },
  ])
}

# One row per file per upload, cached or fresh
resource "google_bigquery_table" "requests" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.this.dataset_id
  table_id            = "requests"
  deletion_protection = false

  time_partitioning {
    type  = "DAY"
    field = "created_at"
  }

  schema = jsonencode([
    { name = "request_id", type = "STRING", mode = "REQUIRED" },
    { name = "sha256", type = "STRING", mode = "NULLABLE" },
    { name = "filename", type = "STRING", mode = "NULLABLE" },
    { name = "cache_hit", type = "BOOLEAN", mode = "NULLABLE" },
    { name = "duration_ms", type = "FLOAT", mode = "NULLABLE" },
    { name = "created_at", type = "TIMESTAMP", mode = "REQUIRED" },
  ])
}

# One row per pipeline run, scheduled or manual
resource "google_bigquery_table" "pipeline_runs" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.this.dataset_id
  table_id            = "pipeline_runs"
  deletion_protection = false

  schema = jsonencode([
    { name = "run_at", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "trigger", type = "STRING", mode = "NULLABLE" },
    { name = "files_loaded", type = "INTEGER", mode = "NULLABLE" },
    { name = "requests_loaded", type = "INTEGER", mode = "NULLABLE" },
    { name = "duration_ms", type = "FLOAT", mode = "NULLABLE" },
    { name = "status", type = "STRING", mode = "NULLABLE" },
  ])
}