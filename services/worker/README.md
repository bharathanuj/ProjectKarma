The Celery worker shares the API/domain image and invokes karma.tasks. It is a separate Compose service and process. Shared logic stays under services/api/karma to prevent API/worker drift.
