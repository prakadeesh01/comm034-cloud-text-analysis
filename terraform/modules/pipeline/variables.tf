variable "project_id" {
  description = "GCP project ID."
  type        = string
}

variable "region" {
  description = "GCP region."
  type        = string
}

variable "source_dir" {
  description = "Path to the pipeline Python code."
  type        = string
}

variable "source_bucket" {
  description = "Bucket for function source archives."
  type        = string
}

variable "dataset_id" {
  description = "BigQuery dataset the pipeline writes to."
  type        = string
}

variable "schedule" {
  description = "Cron schedule for the pipeline (Europe/London)."
  type        = string
}

variable "name" {
  description = "Pipeline function name."
  type        = string
  default     = "warehouse-pipeline"
}

variable "entry_point" {
  description = "Python function to invoke."
  type        = string
  default     = "run_pipeline"
}

variable "max_instances" {
  description = "Max pipeline instances; 1 stops runs overlapping."
  type        = number
  default     = 1
}