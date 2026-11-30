locals {
  apis = [
    "cloudfunctions.googleapis.com",
    "cloudbuild.googleapis.com",
    "run.googleapis.com",
    "storage.googleapis.com",
    "artifactregistry.googleapis.com",
    "firestore.googleapis.com",
    "bigquery.googleapis.com",
    "cloudscheduler.googleapis.com",
  ]
}

resource "google_project_service" "apis" {
  for_each           = toset(local.apis)
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# Storage
module "storage" {
  source     = "./modules/storage"
  project_id = var.project_id
  region     = var.region
  depends_on = [google_project_service.apis]
}

# Cloud Function (hello) 
module "analysis_function" {
  source        = "./modules/cloud_function"
  project_id    = var.project_id
  region        = var.region
  name          = "text-analysis"
  description   = "Text analysis cloud function"
  entry_point   = "hello"
  source_dir    = "${path.module}/../function"
  source_bucket = module.storage.source_bucket_name
  env_vars      = {}
  depends_on    = [google_project_service.apis]
}
