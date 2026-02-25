locals {
  name_prefix = "logistics-cs-agent-demo"
}

# Lambda package: run ./terraform/build.sh before terraform apply

# DynamoDB table
resource "aws_dynamodb_table" "knowledge" {
  name         = "${local.name_prefix}-KnowledgeTable"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }
  attribute {
    name = "type"
    type = "S"
  }
  attribute {
    name = "updated_at"
    type = "S"
  }

  global_secondary_index {
    name            = "type-updated_at-index"
    hash_key        = "type"
    range_key       = "updated_at"
    projection_type = "ALL"
  }
}

# WebSocket API
resource "aws_apigatewayv2_api" "ws" {
  name                       = "LogisticsCsWebSocketApi"
  protocol_type              = "WEBSOCKET"
  route_selection_expression = "$request.body.action"
}

resource "aws_apigatewayv2_stage" "prod" {
  api_id      = aws_apigatewayv2_api.ws.id
  name        = var.stage_name
  auto_deploy = true
}

# Lambda function
resource "aws_lambda_function" "chat" {
  filename         = "${path.module}/lambda_package.zip"
  function_name    = "${local.name_prefix}-ChatFunction"
  role             = aws_iam_role.lambda.arn
  handler          = "lambda/chat.handler"
  source_code_hash = filebase64sha256("${path.module}/lambda_package.zip")
  runtime          = "python3.9"
  timeout          = 30
  memory_size      = 512

  environment {
    variables = {
      KNOWLEDGE_TABLE     = aws_dynamodb_table.knowledge.name
      MODEL_ID            = var.model_id
      WEBSOCKET_ENDPOINT  = "https://${aws_apigatewayv2_api.ws.id}.execute-api.${var.aws_region}.amazonaws.com/${var.stage_name}"
      BEDROCK_BEARER_TOKEN = var.bedrock_bearer_token
      BEDROCK_SECRET_ARN  = var.bedrock_secret_arn
    }
  }
}

resource "aws_iam_role" "lambda" {
  name = "${local.name_prefix}-ChatFunctionRole"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "lambda" {
  role = aws_iam_role.lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["dynamodb:GetItem", "dynamodb:Query", "dynamodb:Scan", "dynamodb:BatchGetItem"]
        Resource = [aws_dynamodb_table.knowledge.arn, "${aws_dynamodb_table.knowledge.arn}/index/*"]
      },
      {
        Effect   = "Allow"
        Action   = "execute-api:ManageConnections"
        Resource = "arn:aws:execute-api:${var.aws_region}:*:${aws_apigatewayv2_api.ws.id}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = var.bedrock_secret_arn != "" ? var.bedrock_secret_arn : "arn:aws:secretsmanager:${var.aws_region}:*:secret:noop-*"
      }
    ]
  })
}

# WebSocket integration
resource "aws_apigatewayv2_integration" "chat" {
  api_id           = aws_apigatewayv2_api.ws.id
  integration_type  = "AWS_PROXY"
  integration_uri   = aws_lambda_function.chat.invoke_arn
  integration_method = "POST"
}

# Routes
resource "aws_apigatewayv2_route" "connect" {
  api_id    = aws_apigatewayv2_api.ws.id
  route_key = "$connect"
  target    = "integrations/${aws_apigatewayv2_integration.chat.id}"
}

resource "aws_apigatewayv2_route" "disconnect" {
  api_id    = aws_apigatewayv2_api.ws.id
  route_key = "$disconnect"
  target    = "integrations/${aws_apigatewayv2_integration.chat.id}"
}

resource "aws_apigatewayv2_route" "default" {
  api_id    = aws_apigatewayv2_api.ws.id
  route_key = "$default"
  target    = "integrations/${aws_apigatewayv2_integration.chat.id}"
}

resource "aws_apigatewayv2_route" "message" {
  api_id    = aws_apigatewayv2_api.ws.id
  route_key = "message"
  target    = "integrations/${aws_apigatewayv2_integration.chat.id}"
}

resource "aws_apigatewayv2_route" "source" {
  api_id    = aws_apigatewayv2_api.ws.id
  route_key = "source"
  target    = "integrations/${aws_apigatewayv2_integration.chat.id}"
}

# Lambda permission for API Gateway
resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.chat.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.ws.execution_arn}/*"
}
