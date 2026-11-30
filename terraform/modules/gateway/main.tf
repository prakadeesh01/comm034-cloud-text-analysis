resource "google_artifact_registry_repository" "this" {
  repository_id = "flask-gateway"
  location      = var.region
  project       = var.project_id
  format        = "DOCKER"
  description   = "Docker images for Flask gateway"
}

resource "google_service_account" "this" {
  account_id   = "gateway"
  display_name = "Flask Gateway"
  project      = var.project_id
}

resource "terraform_data" "first_image" {
  provisioner "local-exec" {
    command = "gcloud builds submit ../app/ --tag ${var.region}-docker.pkg.dev/${var.project_id}/flask-gateway/flask-gateway:initial --project ${var.project_id} --quiet"
  }

  depends_on = [google_artifact_registry_repository.this]
}

resource "google_cloud_run_v2_service" "this" {
  name     = "flask-gateway"
  location = var.region
  project  = var.project_id

  template {
    service_account = google_service_account.this.email

    containers {
      image = "${var.region}-docker.pkg.dev/${var.project_id}/flask-gateway/flask-gateway:initial"

      env {
        name  = "FUNCTION_URL"
        value = var.function_url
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

  lifecycle {
    ignore_changes = [template[0].containers[0].image]
  }

  depends_on = [terraform_data.first_image]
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
  service  = "text-analysis"
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.this.email}"
}
