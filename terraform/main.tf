resource "google_project_service" "apis" {
  for_each = toset([
    "cloudfunctions.googleapis.com",
    "cloudbuild.googleapis.com",
    "run.googleapis.com",
    "storage.googleapis.com",
    "artifactregistry.googleapis.com",
    "firestore.googleapis.com",
    "bigquery.googleapis.com",
    "cloudscheduler.googleapis.com",
  ])

  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

module "storage" {
  source     = "./modules/storage"
  project_id = var.project_id
  region     = var.region

  depends_on = [google_project_service.apis]
}

module "firestore" {
  source     = "./modules/firestore"
  project_id = var.project_id
  region     = var.region

  depends_on = [google_project_service.apis]
}

module "bigquery" {
  source     = "./modules/bigquery"
  project_id = var.project_id
  region     = var.region

  depends_on = [google_project_service.apis]
}

module "analysis_function" {
  source        = "./modules/cloud_function"
  project_id    = var.project_id
  region        = var.region
  name          = "text-analysis"
  entry_point   = "analyse_text"
  source_dir    = "${path.root}/../function"
  source_bucket = module.storage.source_bucket_name
  max_instances = 4

  env_vars = {
    DATA_BUCKET = module.storage.data_bucket_name
  }

  depends_on = [google_project_service.apis]
}

module "pipeline" {
  source        = "./modules/pipeline"
  project_id    = var.project_id
  region        = var.region
  name          = "warehouse-pipeline"
  entry_point   = "run_pipeline"
  source_dir    = "${path.root}/../pipeline"
  source_bucket = module.storage.source_bucket_name
  max_instances = 1
  dataset_id    = module.bigquery.dataset_id
  schedule      = var.pipeline_schedule

  depends_on = [google_project_service.apis]
}

module "gateway" {
  source        = "./modules/gateway"
  project_id    = var.project_id
  region        = var.region
  function_url  = module.analysis_function.url
  function_name = module.analysis_function.name
  data_bucket   = module.storage.data_bucket_name
  pipeline_url  = module.pipeline.url
  bq_dataset    = module.bigquery.dataset_id

  depends_on = [google_project_service.apis]
}

resource "google_storage_bucket_iam_member" "gateway_writes_data" {
  bucket = module.storage.data_bucket_name
  role   = "roles/storage.objectCreator"
  member = "serviceAccount:${module.gateway.service_account_email}"
}

resource "google_storage_bucket_iam_member" "function_reads_data" {
  bucket = module.storage.data_bucket_name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${module.analysis_function.service_account_email}"
}

resource "google_project_iam_member" "gateway_uses_firestore" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${module.gateway.service_account_email}"
}

resource "google_bigquery_dataset_iam_member" "gateway_reads_warehouse" {
  project    = var.project_id
  dataset_id = module.bigquery.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${module.gateway.service_account_email}"
}

resource "google_project_iam_member" "gateway_runs_bq_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${module.gateway.service_account_email}"
}

resource "google_cloud_run_service_iam_member" "gateway_invokes_pipeline" {
  project  = var.project_id
  location = var.region
  service  = module.pipeline.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${module.gateway.service_account_email}"
}