output "data_bucket_name" {
  description = "Name of the data bucket."
  value       = google_storage_bucket.data.name
}

output "source_bucket_name" {
  description = "Name of the source-code bucket."
  value       = google_storage_bucket.source.name
}
