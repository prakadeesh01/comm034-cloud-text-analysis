locals {
  app_dir  = abspath("${path.root}/../app")
  app_hash = substr(sha1(join("", [for f in sort(fileset(local.app_dir, "**")) : filesha1("${local.app_dir}/${f}") if !strcontains(f, "__pycache__")])), 0, 12)
  image    = "${var.region}-docker.pkg.dev/${var.project_id}/flask-gateway/flask-gateway:${local.app_hash}"
}

resource "google_artifact_registry_repository" "this" {
  repository_id = "flask-gateway"
  location      = var.region
  project       = var.project_id
  format        = "DOCKER"
  description   = "Docker images for Flask gateway"

  # Storage hygiene: every app/ change pushes a new image, so prune old ones
  cleanup_policy_dry_run = false

  cleanup_policies {
    id     = "keep-latest-5"
    action = "KEEP"

    most_recent_versions {
      keep_count = 5
    }
  }

  cleanup_policies {
    id     = "delete-older-than-1-day"
    action = "DELETE"

    condition {
      tag_state  = "ANY"
      older_than = "86400s"
    }
  }
}

resource "google_service_account" "this" {
  account_id   = "gateway"
  display_name = "Flask Gateway"
  project      = var.project_id
}

resource "terraform_data" "image_build" {
  triggers_replace = [local.app_hash]

  provisioner "local-exec" {
    command = "gcloud builds submit ${local.app_dir} --tag ${local.image} --project ${var.project_id} --quiet"
  }

  depends_on = [google_artifact_registry_repository.this]
}

resource "google_cloud_run_v2_service" "this" {
  name     = "flask-gateway"
  location = var.region
  project  = var.project_id

  template {
    service_account = google_service_account.this.email

    max_instance_request_concurrency = 2

    containers {
      image = local.image

      env {
        name  = "FUNCTION_URL"
        value = var.function_url
      }

      env {
        name  = "DATA_BUCKET"
        value = var.data_bucket
      }

      env {
        name  = "PIPELINE_URL"
        value = var.pipeline_url
      }

      env {
        name  = "BQ_DATASET"
        value = var.bq_dataset
      }

      ports {
        container_port = 8080
      }
    }

    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }
  }

  depends_on = [terraform_data.image_build]
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.this.name
  location = var.region
  project  = var.project_id
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_service_iam_member" "gateway_invokes_function" {
  location = var.region
  project  = var.project_id
  service  = var.function_name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.this.email}"
}