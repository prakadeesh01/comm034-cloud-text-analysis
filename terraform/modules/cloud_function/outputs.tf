output "url" {
  description = "HTTPS URL of the deployed function."
  value       = google_cloudfunctions2_function.this.url
}

output "name" {
  description = "Deployed function name."
  value       = google_cloudfunctions2_function.this.name
}

output "service_account_email" {
  description = "Function's service account email."
  value       = google_service_account.this.email
}
