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

module "analysis_function" {
  source        = "./modules/cloud_function"
  project_id    = var.project_id
  region        = var.region
  name          = "text-analysis"
  entry_point   = "analyse_text"
  source_dir    = "${path.root}/../function"
  source_bucket = module.storage.source_bucket_name

  depends_on = [google_project_service.apis]
}

module "gateway" {
  source        = "./modules/gateway"
  project_id    = var.project_id
  region        = var.region
  function_url  = module.analysis_function.url
  function_name = module.analysis_function.name

  depends_on = [google_project_service.apis]
}