variable "aws_region" {
  default     = "us-east-1"
  description = "AWS region"
}

variable "stage_name" {
  default     = "Prod"
  description = "API Gateway stage name"
}

variable "model_id" {
  default     = "anthropic.claude-3-5-sonnet-20240620-v1:0"
  description = "Bedrock model ID"
}

variable "bedrock_secret_arn" {
  default     = ""
  description = "Optional: ARN of Secrets Manager secret for Bedrock API key"
}

variable "bedrock_bearer_token" {
  default     = ""
  sensitive   = true
  description = "Optional: Bedrock API key (use bedrock_secret_arn for production)"
}
