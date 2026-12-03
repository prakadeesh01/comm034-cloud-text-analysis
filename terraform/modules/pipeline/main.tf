# The function itself: reuse the cloud_function blueprint
module "function" {
  source        = "../cloud_function"
  project_id    = var.project_id
  region        = var.region
  name          = var.name
  description   = "Copies new Firestore records into BigQuery"
  entry_point   = var.entry_point
  source_dir    = var.source_dir
  source_bucket = var.source_bucket
  max_instances = var.max_instances

  env_vars = {
    BQ_DATASET = var.dataset_id
  }
}

resource "google_project_iam_member" "reads_firestore" {
  project = var.project_id
  role    = "roles/datastore.viewer"
  member  = "serviceAccount:${module.function.service_account_email}"
}

resource "google_bigquery_dataset_iam_member" "writes_warehouse" {
  project    = var.project_id
  dataset_id = var.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${module.function.service_account_email}"
}

resource "google_project_iam_member" "runs_bq_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${module.function.service_account_email}"
}

resource "google_service_account" "scheduler" {
  project      = var.project_id
  account_id   = "pipeline-scheduler"
  display_name = "Cloud Scheduler: warehouse pipeline"
}

resource "google_cloud_run_service_iam_member" "scheduler_invokes" {
  project  = var.project_id
  location = var.region
  service  = module.function.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_cloud_scheduler_job" "this" {
  project     = var.project_id
  region      = var.region
  name        = "${var.name}-schedule"
  description = "Runs the Firestore to BigQuery pipeline"
  schedule    = var.schedule
  time_zone   = "Europe/London"

  http_target {
    http_method = "POST"
    uri         = module.function.url
    headers     = { "Content-Type" = "application/json" }
    body        = base64encode(jsonencode({ trigger = "scheduler" }))

    oidc_token {
      service_account_email = google_service_account.scheduler.email
      audience              = module.function.url
    }
  }

  depends_on = [google_cloud_run_service_iam_member.scheduler_invokes]
}