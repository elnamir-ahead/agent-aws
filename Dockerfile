# Lambda container image for knowledge-agent
# Build: docker build -t knowledge-agent .

FROM public.ecr.aws/lambda/python:3.9

COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r requirements.txt

COPY lambda/ ${LAMBDA_TASK_ROOT}/lambda/
COPY core/ ${LAMBDA_TASK_ROOT}/core/

CMD ["lambda.agent_actions.handler"]
