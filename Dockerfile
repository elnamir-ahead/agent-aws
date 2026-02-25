# Lambda container image for logistics-cs-agent-demo
# Build: docker build -t logistics-cs-agent .
# Use with SAM: change template.yaml ChatFunction to use ImageUri

FROM public.ecr.aws/lambda/python:3.9

COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r requirements.txt

COPY lambda/ ${LAMBDA_TASK_ROOT}/lambda/
COPY core/ ${LAMBDA_TASK_ROOT}/core/

CMD ["lambda.chat.handler"]
