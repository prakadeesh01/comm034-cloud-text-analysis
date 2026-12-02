variable "project_id" {
  description = "GCP project ID."
  type        = string
}

variable "region" {
  description = "GCP region."
  type        = string
}

variable "name" {
  description = "Function name."
  type        = string
}

variable "description" {
  description = "Function description."
  type        = string
  default     = ""
}

variable "entry_point" {
  description = "Python function name to invoke."
  type        = string
}

variable "source_dir" {
  description = "Path to the function source directory."
  type        = string
}

variable "source_bucket" {
  description = "GCS bucket for uploading source archives."
  type        = string
}

variable "env_vars" {
  description = "Environment variables for the function."
  type        = map(string)
  default     = {}
}

variable "max_instances" {
  description = "Maximum number of function instances."
  type        = number
  default     = 1
}