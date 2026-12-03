variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "GCP region for all resources"
  type        = string
  default     = "europe-west2"
}

variable "pipeline_schedule" {
  description = "Cron schedule for the warehouse pipeline (Europe/London)."
  type        = string
  default     = "0 * * * *"
}