output "function_url" {
  value = module.analysis_function.url
}

output "data_bucket" {
  value = module.storage.data_bucket_name
}

output "source_bucket" {
  value = module.storage.source_bucket_name
}

output "gateway_url" {
  value = module.gateway.url
}