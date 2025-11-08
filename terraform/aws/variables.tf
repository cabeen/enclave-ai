variable "aws_region" {
  description = "AWS region to deploy resources"
  type        = string
  default     = "us-west-2"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "project_name" {
  description = "Project name for resource naming"
  type        = string
  default     = "enclave-ai"
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.large"
}

variable "volume_size" {
  description = "Root volume size in GB"
  type        = number
  default     = 100
}

variable "data_volume_size" {
  description = "Additional data volume size in GB for databases"
  type        = number
  default     = 50
}

variable "allowed_ssh_cidr" {
  description = "CIDR blocks allowed to SSH (your IP/network)"
  type        = list(string)
  default     = ["0.0.0.0/0"] # WARNING: Change this to your IP for production!
}

variable "allowed_https_cidr" {
  description = "CIDR blocks allowed HTTPS access"
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "ssh_key_name" {
  description = "Name of existing AWS SSH key pair"
  type        = string
}

variable "enable_elastic_ip" {
  description = "Enable Elastic IP (static IP address)"
  type        = bool
  default     = true
}

variable "enable_bedrock" {
  description = "Enable AWS Bedrock IAM permissions"
  type        = bool
  default     = false
}
