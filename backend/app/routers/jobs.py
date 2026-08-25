# app/routers/jobs.py

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import redis_client
from app.database import get_db
from app.dependencies import get_current_user,require_role
from app.models.job import Job
from app.schemas.job_schema import JobCreate, JobResponse,JobLogRead
from app.services.job_service import create_job, get_all_jobs, get_job_alllogs, cancel_job,handle_job_progress

from fastapi import APIRouter, WebSocket

from app.config import settings, limiter

router = APIRouter(
    prefix="/",
    tags=["Jobs"],
)
###For user..

#------------------------------
@limiter.limit(settings.RATE_LIMIT)
@router.get(
       "/jobs",
        response_model=list[JobResponse], 
)
def get_jobs(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("Member")),
):
    return get_all_jobs(db, current_user.id)
#---------------------------------
@limiter.limit(settings.RATE_LIMIT)
@router.post(
    "/createJob",
    response_model=JobResponse,
)
def create_new_job(
    payload: JobCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    try:

        job, celery_result = create_job(
            db=db,
            user_id=current_user.id,
            job_type=payload.job_type,
            title=payload.title,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )


    return {
        "id": job.id,
        "title": job.title,
        "job_type": job.job_type,
        "status": job.status,
        "progress": job.progress,
        "task_id": celery_result.id,
    }

@limiter.limit(settings.RATE_LIMIT)
@router.get(
    "jobLogs/{job_id}",
    response_model=list[JobLogRead],
)
def get_job_logs(
    job_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("Member")),
):
    return get_job_alllogs(db, job_id)

@limiter.limit(settings.RATE_LIMIT)
@router.post("/jobs/{job_id}/cancel")
def cancel_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("Member"))
    ):

    return cancel_job(db, job_id)
    
@router.websocket("/ws/jobs/{job_id}")
async def job_progress_websocket(
    websocket: WebSocket,
    job_id: int,
):

    await websocket.accept()

    await handle_job_progress(
        websocket,
        job_id,
    )