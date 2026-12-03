data "archive_file" "source" {
  type        = "zip"
  source_dir  = var.source_dir
  output_path = "${path.root}/build/${var.name}.zip"
  excludes    = ["**/__pycache__/**"]
}

resource "google_storage_bucket_object" "source" {
  name   = "${var.name}/${data.archive_file.source.output_md5}.zip"
  bucket = var.source_bucket
  source = data.archive_file.source.output_path
}

resource "google_service_account" "this" {
  account_id   = "cf-${var.name}"
  display_name = "Cloud Function: ${var.name}"
  project      = var.project_id
}

resource "google_cloudfunctions2_function" "this" {
  name     = var.name
  location = var.region
  project  = var.project_id

  description = var.description

  build_config {
    runtime     = "python312"
    entry_point = var.entry_point

    source {
      storage_source {
        bucket = var.source_bucket
        object = google_storage_bucket_object.source.name
      }
    }
  }

  service_config {
    max_instance_count    = var.max_instances
    available_memory      = "256M"
    timeout_seconds       = 60
    service_account_email = google_service_account.this.email
    environment_variables = var.env_vars
  }
}
