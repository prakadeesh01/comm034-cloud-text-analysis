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

variable "function_name" {
  description = "Name of the cloud function the gateway is allowed to call."
  type        = string
}

variable "data_bucket" {
  description = "Bucket where uploaded files are stored."
  type        = string
}

variable "pipeline_url" {
  description = "URL of the warehouse pipeline function (manual trigger)."
  type        = string
}

variable "bq_dataset" {
  description = "BigQuery dataset the report page queries."
  type        = string
}