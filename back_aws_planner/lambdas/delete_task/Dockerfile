FROM public.ecr.aws/lambda/python:3.12

# Copy shared layer modules
COPY layer/python/ ${LAMBDA_TASK_ROOT}/

# Install dependencies
COPY lambdas/delete_task/requirements.txt .
RUN pip install -r requirements.txt --target "${LAMBDA_TASK_ROOT}" --no-cache-dir

# Copy handler
COPY lambdas/delete_task/handler.py ${LAMBDA_TASK_ROOT}/

CMD ["handler.handler"]
