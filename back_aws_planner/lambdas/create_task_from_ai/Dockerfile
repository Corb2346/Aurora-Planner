FROM public.ecr.aws/lambda/python:3.12

# Copy shared layer modules
COPY layer/python/ ${LAMBDA_TASK_ROOT}/

# Install dependencies
COPY lambdas/create_task_from_ai/requirements.txt .
RUN pip install -r requirements.txt --target "${LAMBDA_TASK_ROOT}" --no-cache-dir

# Copy handler
COPY lambdas/create_task_from_ai/handler.py ${LAMBDA_TASK_ROOT}/

CMD ["handler.handler"]
