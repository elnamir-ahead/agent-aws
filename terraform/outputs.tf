output "websocket_url" {
  value       = "wss://${aws_apigatewayv2_api.ws.id}.execute-api.${var.aws_region}.amazonaws.com/${var.stage_name}"
  description = "WebSocket URL for the chat API"
}

output "knowledge_table_name" {
  value       = aws_dynamodb_table.knowledge.name
  description = "DynamoDB table name for seeding demo data"
}
