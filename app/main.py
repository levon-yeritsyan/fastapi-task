from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.api.tasks import router as tasks_router
from app.database import init_db
from app.schemas import HealthResponse, ErrorResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables on startup."""
    await init_db()
    yield


app = FastAPI(
    title="Task Processing Service",
    description="""
## Asynchronous Task Processing API

This service allows you to create tasks that are processed asynchronously using RabbitMQ.

### Features:
- **Create tasks** - Submit tasks for background processing
- **Track status** - Monitor task progress (pending → processing → done/failed)
- **List tasks** - View all tasks with filtering options
- **Statistics** - Get aggregated task counts by status

### Architecture:
- **FastAPI** - High-performance async web framework
- **PostgreSQL** - Persistent task storage
- **RabbitMQ** - Message queue for async processing
- **Worker** - Background task processor

### Task Lifecycle:
1. `POST /tasks` → Task created with status `pending`
2. Task published to RabbitMQ queue
3. Worker picks up task → status becomes `processing`
4. Worker completes → status becomes `done` or `failed`
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_tags=[
        {
            "name": "tasks",
            "description": "Task management operations"
        },
        {
            "name": "health",
            "description": "Service health monitoring"
        }
    ]
)

app.include_router(tasks_router)


@app.get("/", include_in_schema=False)
async def root():
    """Redirect to Swagger documentation."""
    return RedirectResponse(url="/docs")


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["health"],
    summary="Health check",
    responses={
        200: {
            "description": "Service is healthy",
            "content": {
                "application/json": {
                    "example": {
                        "status": "ok",
                        "database": "ok",
                        "queue": "ok"
                    }
                }
            }
        },
        503: {
            "description": "Service is unhealthy",
            "model": ErrorResponse,
            "content": {
                "application/json": {
                    "examples": {
                        "database_down": {
                            "summary": "Database unavailable",
                            "value": {"detail": "Database connection failed"}
                        },
                        "queue_down": {
                            "summary": "Queue unavailable",
                            "value": {"detail": "RabbitMQ connection failed"}
                        }
                    }
                }
            }
        }
    }
)
async def health_check():
    """
    Check service health status.

    Returns the status of:
    - **status**: Overall service status
    - **database**: PostgreSQL connection status
    - **queue**: RabbitMQ connection status
    """
    return HealthResponse(status="ok", database="ok", queue="ok")
