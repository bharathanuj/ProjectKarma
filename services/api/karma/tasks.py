from celery import Celery, Task
from .config import settings
app=Celery('karma',broker=settings.redis_url,backend=settings.redis_url)
app.conf.update(task_serializer='json',accept_content=['json'],result_serializer='json',task_track_started=True,worker_prefetch_multiplier=1,task_time_limit=1800,broker_connection_retry_on_startup=True)
class RecordedTask(Task):
    def on_failure(self,exc,task_id,args,kwargs,einfo):
        from .db import SessionLocal
        from .models import Run,KnowledgeJob
        with SessionLocal() as db:
            entity=db.get(Run if self.name=='karma.analyze' else KnowledgeJob,args[0])
            if entity and entity.status in ['QUEUED','RUNNING']:
                entity.status='FAILED'
                if isinstance(entity,Run):entity.error='Worker processing failed or timed out. Start a new run after recovery.'
                else:entity.summary={**entity.summary,'error':'Worker processing failed or timed out'}
                db.commit()
@app.task(name='karma.analyze',base=RecordedTask)
def analyze(run_id):
    from .pipeline import analyze_run
    analyze_run(run_id)
@app.task(name='karma.knowledge',base=RecordedTask)
def knowledge(job_id):
    from .knowledge import ingest_job
    ingest_job(job_id)
def enqueue(task,identifier):
    if settings.task_mode=='test': return
    if settings.task_mode=='inline':
        import threading
        threading.Thread(target=task.run,args=(identifier,),daemon=True).start();return
    task.delay(identifier)
