output "url" {
  description = "HTTPS URL of the pipeline function."
  value       = module.function.url
}

output "name" {
  description = "Pipeline function name."
  value       = module.function.name
}
