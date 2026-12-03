variable "project_id" {
  description = "GCP project ID."
  type        = string
}

variable "region" {
  description = "BigQuery dataset location."
  type        = string
}

variable "dataset_id" {
  description = "Name of the warehouse dataset."
  type        = string
  default     = "text_analysis"
}
