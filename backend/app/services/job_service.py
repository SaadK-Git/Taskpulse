# app/services/job_service.py

from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app import redis_client
from app.models.job import Job
from app.tasks.data_processing import process_data
from app.tasks.bulk_email import send_bulk_email
from app.tasks.image_resize import resize_image
from app.tasks.report_generation import generate_report

from app.services.cache_service import (
    get_progress,
    create_async_pubsub,
    get_progress_channel,
)
TASK_MAP = {
    "data_processing": process_data,
    "bulk_email": send_bulk_email,
    "image_resize": resize_image,
    "report_generation": generate_report,
}

def get_all_jobs(db: Session, user_id: int):
    return db.query(Job).filter(Job.user_id == user_id).all()

def create_job(
    db: Session,
    user_id: int,
    job_type: str,
    title: str,
):
    # -----------------------------------------
    # 1. Validate job type
    # -----------------------------------------

    task = TASK_MAP.get(job_type)

    if not task:
        raise ValueError(
            f"Unsupported job type: {job_type}"
        )


    # -----------------------------------------
    # 2. Create database Job
    # -----------------------------------------

    job = Job(
        user_id=user_id,
        title=title,
        job_type=job_type,
        status="pending",
        progress=0,
    )

    db.add(job)

    # -----------------------------------------
    # 3. Commit FIRST
    # -----------------------------------------

    db.commit()

    db.refresh(job)


    # -----------------------------------------
    # 4. Dispatch Celery task
    # -----------------------------------------

    celery_result = task.delay(
        str(job.id)
    )


    # -----------------------------------------
    # 5. Return information
    # -----------------------------------------

    return job, celery_result

def get_job_alllogs(db: Session, job_id: int):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise ValueError(
            f"Job with ID {job_id} not found"
        )

    return job.logs

def cancel_job(db:Session , job_id:int):
   
    try:

        job = db.get(Job, job_id)

        if not job:
            raise HTTPException(
                status_code=404,
                detail="Job not found"
            )

        if job.status not in ["queued", "running"]:
            raise HTTPException(
                status_code=400,
                detail="Job cannot be cancelled"
            )

        # Put the cancellation request in Redis

        redis_client.set(
            f"job:cancel:{job_id}",
            "1"
        )

        return {
            "job_id": job_id,
            "status": "cancellation_requested"
        }

    finally:

        db.close()

async def handle_job_progress(
    websocket,
    job_id,
):

    pubsub = create_async_pubsub()

    channel = get_progress_channel(
        job_id
    )

    await pubsub.subscribe(
        channel
    )

    # ---------------------------------------------
    # Get progress that already exists
    # ---------------------------------------------

    current_progress = get_progress(
        job_id
    )

    if current_progress is not None:

        await websocket.send_json(
            {
                "job_id": job_id,
                "progress": current_progress,
            }
        )

    # ---------------------------------------------
    # Listen for new progress
    # ---------------------------------------------

    try:

        while True:

            message = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=1,
            )

            if message is not None:

                progress = int(
                    message["data"]
                )

                await websocket.send_json(
                    {
                        "job_id": job_id,
                        "progress": progress,
                    }
                )

    finally:

        await pubsub.unsubscribe(
            channel
        )

        await pubsub.aclose()