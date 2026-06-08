FROM public.ecr.aws/lambda/python:3.12

# Copy shared layer modules
COPY layer/python/ ${LAMBDA_TASK_ROOT}/

# Install dependencies
COPY lambdas/register_user/requirements.txt .
RUN pip install -r requirements.txt --target "${LAMBDA_TASK_ROOT}" --no-cache-dir

# Copy handler
COPY lambdas/register_user/handler.py ${LAMBDA_TASK_ROOT}/

CMD ["handler.handler"]
