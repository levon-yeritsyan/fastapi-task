from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models import TaskStatus


# ============== Error Schemas ==============

class ErrorResponse(BaseModel):
    """Standard error response."""
    detail: str = Field(..., description="Error message")


class ValidationErrorDetail(BaseModel):
    """Pydantic v2 validation error detail."""
    type: str = Field(..., description="Error type code")
    loc: list[str | int] = Field(..., description="Error location path")
    msg: str = Field(..., description="Human-readable error message")
    input: Any = Field(..., description="Input value that caused the error")
    ctx: dict[str, Any] | None = Field(None, description="Additional error context")
    url: str = Field(..., description="URL to error documentation")


class ValidationErrorResponse(BaseModel):
    """Validation error response (422)."""
    detail: list[ValidationErrorDetail]


# Error examples matching real FastAPI/Pydantic v2 responses exactly
ERROR_EXAMPLES = {
    # POST /tasks validation errors
    "validation_error_missing_payload": {
        "summary": "Missing payload field",
        "description": "Request body is missing the required 'payload' field",
        "value": {
            "detail": [
                {
                    "type": "missing",
                    "loc": ["body", "payload"],
                    "msg": "Field required",
                    "input": {},
                    "url": "https://errors.pydantic.dev/2.5/v/missing"
                }
            ]
        }
    },
    "validation_error_empty_body": {
        "summary": "Empty request body",
        "description": "Request body is empty or not JSON",
        "value": {
            "detail": [
                {
                    "type": "missing",
                    "loc": ["body"],
                    "msg": "Field required",
                    "input": None,
                    "url": "https://errors.pydantic.dev/2.5/v/missing"
                }
            ]
        }
    },
    "validation_error_payload_not_string": {
        "summary": "Payload is not a string",
        "description": "Payload must be a string, not number/array/object",
        "value": {
            "detail": [
                {
                    "type": "string_type",
                    "loc": ["body", "payload"],
                    "msg": "Input should be a valid string",
                    "input": 12345,
                    "url": "https://errors.pydantic.dev/2.5/v/string_type"
                }
            ]
        }
    },
    "validation_error_payload_too_short": {
        "summary": "Payload is empty string",
        "description": "Payload must have at least 1 character",
        "value": {
            "detail": [
                {
                    "type": "string_too_short",
                    "loc": ["body", "payload"],
                    "msg": "String should have at least 1 character",
                    "input": "",
                    "ctx": {"min_length": 1},
                    "url": "https://errors.pydantic.dev/2.5/v/string_too_short"
                }
            ]
        }
    },
    "validation_error_payload_too_long": {
        "summary": "Payload is too long",
        "description": "Payload exceeds 10000 characters",
        "value": {
            "detail": [
                {
                    "type": "string_too_long",
                    "loc": ["body", "payload"],
                    "msg": "String should have at most 10000 characters",
                    "input": "xxxxxxxxxx...(truncated)",
                    "ctx": {"max_length": 10000},
                    "url": "https://errors.pydantic.dev/2.5/v/string_too_long"
                }
            ]
        }
    },

    # GET /tasks validation errors
    "validation_error_invalid_status": {
        "summary": "Invalid status value",
        "description": "Status must be one of: pending, processing, done, failed",
        "value": {
            "detail": [
                {
                    "type": "enum",
                    "loc": ["query", "status"],
                    "msg": "Input should be 'pending', 'processing', 'done' or 'failed'",
                    "input": "invalid_status",
                    "ctx": {"expected": "'pending', 'processing', 'done' or 'failed'"},
                    "url": "https://errors.pydantic.dev/2.5/v/enum"
                }
            ]
        }
    },
    "validation_error_limit_too_small": {
        "summary": "Limit is less than 1",
        "description": "Limit must be at least 1",
        "value": {
            "detail": [
                {
                    "type": "greater_than_equal",
                    "loc": ["query", "limit"],
                    "msg": "Input should be greater than or equal to 1",
                    "input": "0",
                    "ctx": {"ge": 1},
                    "url": "https://errors.pydantic.dev/2.5/v/greater_than_equal"
                }
            ]
        }
    },
    "validation_error_limit_too_large": {
        "summary": "Limit is greater than 100",
        "description": "Limit must be at most 100",
        "value": {
            "detail": [
                {
                    "type": "less_than_equal",
                    "loc": ["query", "limit"],
                    "msg": "Input should be less than or equal to 100",
                    "input": "999",
                    "ctx": {"le": 100},
                    "url": "https://errors.pydantic.dev/2.5/v/less_than_equal"
                }
            ]
        }
    },
    "validation_error_limit_not_int": {
        "summary": "Limit is not an integer",
        "description": "Limit must be an integer",
        "value": {
            "detail": [
                {
                    "type": "int_parsing",
                    "loc": ["query", "limit"],
                    "msg": "Input should be a valid integer, unable to parse string as an integer",
                    "input": "abc",
                    "url": "https://errors.pydantic.dev/2.5/v/int_parsing"
                }
            ]
        }
    },

    # GET /tasks/{task_id} validation errors
    "validation_error_task_id_too_short": {
        "summary": "Task ID is too short",
        "description": "Task ID must be exactly 36 characters (UUID format)",
        "value": {
            "detail": [
                {
                    "type": "string_too_short",
                    "loc": ["path", "task_id"],
                    "msg": "String should have at least 36 characters",
                    "input": "abc123",
                    "ctx": {"min_length": 36},
                    "url": "https://errors.pydantic.dev/2.5/v/string_too_short"
                }
            ]
        }
    },
    "validation_error_task_id_too_long": {
        "summary": "Task ID is too long",
        "description": "Task ID must be exactly 36 characters (UUID format)",
        "value": {
            "detail": [
                {
                    "type": "string_too_long",
                    "loc": ["path", "task_id"],
                    "msg": "String should have at most 36 characters",
                    "input": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930-extra",
                    "ctx": {"max_length": 36},
                    "url": "https://errors.pydantic.dev/2.5/v/string_too_long"
                }
            ]
        }
    },

    # HTTP errors (not validation)
    "task_not_found": {
        "summary": "Task not found",
        "description": "No task exists with the specified ID",
        "value": {
            "detail": "Task not found"
        }
    },
    "invalid_task_id_format": {
        "summary": "Invalid UUID format",
        "description": "Task ID is not a valid UUID",
        "value": {
            "detail": "Invalid task ID format"
        }
    },
    "database_error": {
        "summary": "Database error",
        "description": "Failed to connect to PostgreSQL",
        "value": {
            "detail": "Database connection failed"
        }
    },
    "queue_error": {
        "summary": "Queue error",
        "description": "Failed to connect to RabbitMQ",
        "value": {
            "detail": "Failed to publish task to queue"
        }
    }
}


# ============== Task Schemas ==============

class TaskCreate(BaseModel):
    """Request body for creating a new task."""
    payload: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        example="Send email to user@example.com",
        description="Task payload - any string data to process (1-10000 characters)"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"payload": "Send email to user@example.com"},
                {"payload": "Process image file.jpg"},
                {"payload": "Generate report for Q1 2024"}
            ]
        }
    }


class TaskResponse(BaseModel):
    """Response after creating a task."""
    task_id: str = Field(
        ...,
        example="559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
        description="Unique task identifier (UUID)"
    )


class TaskFullResponse(BaseModel):
    """Full task information."""
    id: str = Field(
        ...,
        example="559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
        description="Task UUID"
    )
    payload: str = Field(
        ...,
        example="Send email to user@example.com",
        description="Original task payload"
    )
    status: TaskStatus = Field(
        ...,
        example="done",
        description="Current task status: pending, processing, done, or failed"
    )
    result: str | None = Field(
        None,
        example="Processed payload 'Send email to user@example.com' in 5 seconds",
        description="Processing result (only available when status is done or failed)"
    )
    created_at: datetime = Field(
        ...,
        example="2026-02-03T13:49:04.778975Z",
        description="Task creation timestamp"
    )
    updated_at: datetime = Field(
        ...,
        example="2026-02-03T13:49:09.847701Z",
        description="Last update timestamp"
    )

    model_config = {"from_attributes": True}


class TaskStatsResponse(BaseModel):
    """Task statistics response."""
    total: int = Field(..., example=42, description="Total number of tasks")
    by_status: dict[str, int] = Field(
        ...,
        example={"pending": 5, "processing": 2, "done": 30, "failed": 5},
        description="Task count grouped by status"
    )


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = Field(..., example="ok", description="Service status")
    database: str = Field(default="ok", example="ok", description="Database connection status")
    queue: str = Field(default="ok", example="ok", description="Message queue connection status")
