output "function_url" {
  description = "HTTPS URL of the deployed cloud function."
  value       = module.analysis_function.url
}

output "data_bucket" {
  description = "GCS bucket for text file uploads."
  value       = module.storage.data_bucket_name
}

output "source_bucket" {
  description = "GCS bucket for function source archives."
  value       = module.storage.source_bucket_name
}
