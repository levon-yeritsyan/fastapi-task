from fastapi import APIRouter, Depends, HTTPException, Query, Path, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Task, TaskStatus
from app.queue import publish_task
from app.schemas import (
    TaskCreate,
    TaskFullResponse,
    TaskResponse,
    TaskStatsResponse,
    ErrorResponse,
    ValidationErrorResponse,
    ERROR_EXAMPLES
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task",
    responses={
        201: {
            "description": "Task created successfully",
            "content": {
                "application/json": {
                    "example": {"task_id": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930"}
                }
            }
        },
        422: {
            "description": "Validation Error",
            "model": ValidationErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "missing_payload": ERROR_EXAMPLES["validation_error_missing_payload"],
                        "empty_body": ERROR_EXAMPLES["validation_error_empty_body"],
                        "payload_not_string": ERROR_EXAMPLES["validation_error_payload_not_string"],
                        "payload_too_short": ERROR_EXAMPLES["validation_error_payload_too_short"],
                        "payload_too_long": ERROR_EXAMPLES["validation_error_payload_too_long"]
                    }
                }
            }
        },
        500: {
            "description": "Internal Server Error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "database_error": ERROR_EXAMPLES["database_error"],
                        "queue_error": ERROR_EXAMPLES["queue_error"]
                    }
                }
            }
        }
    }
)
async def create_task(
    task_data: TaskCreate,
    session: AsyncSession = Depends(get_session)
):
    """
    Create a new task for asynchronous processing.

    - **payload**: Task data to process (required, 1-10000 characters)

    The task will be:
    1. Saved to database with status `pending`
    2. Published to RabbitMQ queue
    3. Processed by a background worker (2-5 seconds)

    Returns the `task_id` immediately. Use `GET /tasks/{task_id}` to check status.
    """
    try:
        task = Task(payload=task_data.payload)
        session.add(task)
        await session.commit()
        await session.refresh(task)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database connection failed"
        )

    try:
        await publish_task(task.id, task.payload)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to publish task to queue"
        )

    return TaskResponse(task_id=task.id)


@router.get(
    "",
    response_model=list[TaskFullResponse],
    summary="List all tasks",
    responses={
        200: {
            "description": "List of tasks",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "id": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
                            "payload": "Send email to user@example.com",
                            "status": "done",
                            "result": "Processed payload 'Send email to user@example.com' in 5 seconds",
                            "created_at": "2026-02-03T13:49:04.778975Z",
                            "updated_at": "2026-02-03T13:49:09.847701Z"
                        },
                        {
                            "id": "a2f92a19-bb2a-4b5a-8bf2-c27909339311",
                            "payload": "Process image file.jpg",
                            "status": "processing",
                            "result": None,
                            "created_at": "2026-02-03T13:50:01.123456Z",
                            "updated_at": "2026-02-03T13:50:02.234567Z"
                        },
                        {
                            "id": "b3c81d45-9e67-4f12-8a9c-1234567890ab",
                            "payload": "Generate report",
                            "status": "pending",
                            "result": None,
                            "created_at": "2026-02-03T13:51:00.000000Z",
                            "updated_at": "2026-02-03T13:51:00.000000Z"
                        }
                    ]
                }
            }
        },
        422: {
            "description": "Validation Error",
            "model": ValidationErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "invalid_status": ERROR_EXAMPLES["validation_error_invalid_status"],
                        "limit_too_small": ERROR_EXAMPLES["validation_error_limit_too_small"],
                        "limit_too_large": ERROR_EXAMPLES["validation_error_limit_too_large"],
                        "limit_not_int": ERROR_EXAMPLES["validation_error_limit_not_int"]
                    }
                }
            }
        },
        500: {
            "description": "Internal Server Error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "database_error": ERROR_EXAMPLES["database_error"]
                    }
                }
            }
        }
    }
)
async def list_tasks(
    task_status: TaskStatus | None = Query(
        None,
        alias="status",
        description="Filter by task status",
        example="done"
    ),
    limit: int = Query(
        50,
        ge=1,
        le=100,
        description="Maximum number of tasks to return (1-100)"
    ),
    session: AsyncSession = Depends(get_session)
):
    """
    Get a list of all tasks with optional filtering.

    - **status**: Filter by task status (optional): `pending`, `processing`, `done`, `failed`
    - **limit**: Maximum tasks to return (default: 50, max: 100)

    Returns tasks sorted by creation date (newest first).
    """
    try:
        query = select(Task).order_by(Task.created_at.desc()).limit(limit)

        if task_status:
            query = query.where(Task.status == task_status)

        result = await session.execute(query)
        return result.scalars().all()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database connection failed"
        )


@router.get(
    "/stats",
    response_model=TaskStatsResponse,
    summary="Get task statistics",
    responses={
        200: {
            "description": "Task statistics",
            "content": {
                "application/json": {
                    "example": {
                        "total": 42,
                        "by_status": {
                            "pending": 5,
                            "processing": 2,
                            "done": 30,
                            "failed": 5
                        }
                    }
                }
            }
        },
        500: {
            "description": "Internal Server Error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "database_error": ERROR_EXAMPLES["database_error"]
                    }
                }
            }
        }
    }
)
async def get_stats(session: AsyncSession = Depends(get_session)):
    """
    Get aggregated task statistics grouped by status.

    Returns:
    - **total**: Total number of tasks
    - **by_status**: Count of tasks for each status
    """
    try:
        result = await session.execute(
            select(Task.status, func.count(Task.id))
            .group_by(Task.status)
        )
        stats = {s.value: 0 for s in TaskStatus}
        for task_status, count in result:
            stats[task_status.value] = count

        return TaskStatsResponse(
            total=sum(stats.values()),
            by_status=stats
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database connection failed"
        )


@router.get(
    "/{task_id}",
    response_model=TaskFullResponse,
    summary="Get task by ID",
    responses={
        200: {
            "description": "Task found",
            "content": {
                "application/json": {
                    "examples": {
                        "pending_task": {
                            "summary": "Pending task",
                            "value": {
                                "id": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
                                "payload": "Send email to user@example.com",
                                "status": "pending",
                                "result": None,
                                "created_at": "2026-02-03T13:49:04.778975Z",
                                "updated_at": "2026-02-03T13:49:04.778975Z"
                            }
                        },
                        "processing_task": {
                            "summary": "Processing task",
                            "value": {
                                "id": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
                                "payload": "Send email to user@example.com",
                                "status": "processing",
                                "result": None,
                                "created_at": "2026-02-03T13:49:04.778975Z",
                                "updated_at": "2026-02-03T13:49:05.123456Z"
                            }
                        },
                        "done_task": {
                            "summary": "Completed task",
                            "value": {
                                "id": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
                                "payload": "Send email to user@example.com",
                                "status": "done",
                                "result": "Processed payload 'Send email to user@example.com' in 5 seconds",
                                "created_at": "2026-02-03T13:49:04.778975Z",
                                "updated_at": "2026-02-03T13:49:09.847701Z"
                            }
                        },
                        "failed_task": {
                            "summary": "Failed task",
                            "value": {
                                "id": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
                                "payload": "Send email to user@example.com",
                                "status": "failed",
                                "result": "Error: Random processing failure",
                                "created_at": "2026-02-03T13:49:04.778975Z",
                                "updated_at": "2026-02-03T13:49:07.654321Z"
                            }
                        }
                    }
                }
            }
        },
        400: {
            "description": "Invalid task ID format",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "invalid_uuid": ERROR_EXAMPLES["invalid_task_id_format"]
                    }
                }
            }
        },
        404: {
            "description": "Task not found",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "not_found": ERROR_EXAMPLES["task_not_found"]
                    }
                }
            }
        },
        422: {
            "description": "Validation Error",
            "model": ValidationErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "task_id_too_short": ERROR_EXAMPLES["validation_error_task_id_too_short"],
                        "task_id_too_long": ERROR_EXAMPLES["validation_error_task_id_too_long"]
                    }
                }
            }
        },
        500: {
            "description": "Internal Server Error",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "database_error": ERROR_EXAMPLES["database_error"]
                    }
                }
            }
        }
    }
)
async def get_task(
    task_id: str = Path(
        ...,
        description="Task UUID (36 characters)",
        example="559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
        min_length=36,
        max_length=36
    ),
    session: AsyncSession = Depends(get_session)
):
    """
    Get a specific task by its ID.

    - **task_id**: UUID of the task (exactly 36 characters)

    Returns full task information including current status and result.

    **Status meanings:**
    - `pending`: Task is waiting in queue
    - `processing`: Worker is currently processing the task
    - `done`: Task completed successfully
    - `failed`: Task failed during processing
    """
    clean_task_id = task_id.strip('"\'')

    try:
        result = await session.execute(
            select(Task).where(Task.id == clean_task_id)
        )
        task = result.scalar_one_or_none()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid task ID format"
        )

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    return task
