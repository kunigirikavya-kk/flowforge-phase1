from celery import Celery
from app.config import settings

redis_url = "redis://localhost:6379/0"
celery_app = Celery("flowforge", broker=redis_url, backend=redis_url)
celery_app.conf.task_track_started = True
celery_app.conf.task_acks_late = True
celery_app.conf.worker_prefetch_multiplier = 1
celery_app.conf.task_soft_time_limit = 300
celery_app.conf.task_time_limit = 600
