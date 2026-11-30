variable "project_id" {
  description = "GCP project ID."
  type        = string
}

variable "region" {
  description = "GCP region."
  type        = string
}

variable "function_url" {
  description = "URL of the cloud function the gateway calls."
  type        = string
}
