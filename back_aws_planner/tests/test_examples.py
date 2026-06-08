"""
test_examples.py — Pytest example-based tests for Aurora Planner AWS backend.

Example tests are implemented in the tasks referenced below:

  Authentication (task 4.3):
    - test_register_user_duplicate_email()        → expects 400 with detail
    - test_login_invalid_credentials()            → expects 401 with detail
    - test_register_user_missing_fields()         → expects 422 with detail

  Task CRUD (task 5.6):
    - test_get_task_not_found()                   → expects 404 with detail
    - test_create_task_missing_user_id()          → expects 400 with detail
    - test_delete_task_not_found()                → expects 404 with detail

  Infrastructure (task 1.5 / 1.4):
    - test_secrets_manager_failure_returns_500()  → mocks boto3, expects 500
    - test_decrypt_corrupted_data_returns_placeholder() → expects "[Error de Descifrado]"
    - test_create_tables_on_cold_start()          → verifies Base.metadata.create_all called

  AI task (task 6.2):
    - test_create_task_from_ai_past_date()        → mocks Gemini, expects 400
    - test_create_task_from_ai_gemini_failure()   → mocks Gemini exception, expects 500
"""

# Tests will be added here as each handler task is implemented.
