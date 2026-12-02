variable "project_id" {
  type        = string
  description = "GCP project that owns the database"
}

variable "region" {
  type        = string
  description = "Firestore location, e.g. europe-west2"
}
