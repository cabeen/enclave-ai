output "instance_id" {
  description = "EC2 instance ID"
  value       = aws_instance.enclave_ai.id
}

output "public_ip" {
  description = "Public IP address (Elastic IP if enabled, otherwise instance IP)"
  value       = var.enable_elastic_ip ? aws_eip.enclave_ai[0].public_ip : aws_instance.enclave_ai.public_ip
}

output "private_ip" {
  description = "Private IP address"
  value       = aws_instance.enclave_ai.private_ip
}

output "ssh_key_name" {
  description = "SSH key name"
  value       = var.ssh_key_name
}

output "ssh_command" {
  description = "SSH command to connect to instance"
  value       = "ssh -i ~/.ssh/${var.ssh_key_name}.pem ubuntu@${var.enable_elastic_ip ? aws_eip.enclave_ai[0].public_ip : aws_instance.enclave_ai.public_ip}"
}

output "librechat_url" {
  description = "LibreChat URL"
  value       = "http://${var.enable_elastic_ip ? aws_eip.enclave_ai[0].public_ip : aws_instance.enclave_ai.public_ip}:3000"
}

output "langfuse_url" {
  description = "Langfuse dashboard URL"
  value       = "http://${var.enable_elastic_ip ? aws_eip.enclave_ai[0].public_ip : aws_instance.enclave_ai.public_ip}:3001"
}

output "litellm_url" {
  description = "LiteLLM proxy URL"
  value       = "http://${var.enable_elastic_ip ? aws_eip.enclave_ai[0].public_ip : aws_instance.enclave_ai.public_ip}:4000"
}

output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "Subnet ID"
  value       = aws_subnet.public.id
}

output "security_group_id" {
  description = "Security group ID"
  value       = aws_security_group.enclave_ai.id
}

output "data_volume_id" {
  description = "Data volume ID"
  value       = aws_ebs_volume.data.id
}
