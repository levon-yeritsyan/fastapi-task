# Task Processing Service

Asynchronous task processing service built with FastAPI, RabbitMQ, and PostgreSQL.

## Quick Start

```bash
docker-compose up --build
```

After startup:
- API available at http://localhost:8080
- Swagger documentation: http://localhost:8080/docs
- RabbitMQ Management UI: http://localhost:15672 (guest/guest)

## API

### Create Task

```bash
curl -X POST http://localhost:8080/tasks \
  -H "Content-Type: application/json" \
  -d '{"payload": "my task data"}'
```

Response:
```json
{"task_id": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930"}
```

### Get Task Status

```bash
curl http://localhost:8080/tasks/{task_id}
```

Response:
```json
{
  "id": "559f9f67-1b39-4ed4-aa8b-8b394f7fc930",
  "payload": "my task data",
  "status": "done",
  "result": "Processed payload 'my task data' in 3 seconds",
  "created_at": "2026-02-03T13:49:04.778975Z",
  "updated_at": "2026-02-03T13:49:09.847701Z"
}
```

---

## Architectural Decisions

### 1. Why RabbitMQ instead of Kafka?

**RabbitMQ was chosen for the following reasons:**

- **Task queue vs Event streaming**: RabbitMQ is designed as a message broker for tasks (task queue), while Kafka is for event streaming. For our use case (send task → process → get result), the task queue model fits better.

- **Simplicity**: RabbitMQ is easier to set up and operate. No ZooKeeper/KRaft required, less configuration needed.

- **Delivery guarantees**: RabbitMQ supports message acknowledgment out of the box. If a worker crashes during processing, the message returns to the queue.

- **Low latency**: For tasks where response time matters (processing in seconds), RabbitMQ shows lower latency.

**When to choose Kafka:**
- High throughput (millions of messages per second)
- Need to store event history
- Event sourcing architecture
- Multiple consumer groups reading the same data

### 2. How to Scale the Solution?

**Horizontal worker scaling:**
```bash
docker-compose up --scale worker=5
```
RabbitMQ automatically distributes messages between workers (round-robin). Each worker processes one task at a time (`prefetch_count=1`).

**API scaling:**
- Run multiple backend instances behind a load balancer (nginx, HAProxy)
- Use Kubernetes with HPA (Horizontal Pod Autoscaler)

**Database scaling:**
- Read replicas for GET requests
- Connection pooling (PgBouncer)
- Table partitioning by created_at

**RabbitMQ scaling:**
- RabbitMQ Cluster for HA
- Quorum queues for message replication
- Federation for geographic distribution

### 3. Potential Failure Points

| Component | Problem | Consequences |
|-----------|---------|--------------|
| **PostgreSQL** | DB unavailable | API cannot create tasks, workers cannot update statuses |
| **RabbitMQ** | Broker unavailable | API cannot send tasks to queue |
| **Worker** | Worker crashes during processing | Message returns to queue (with current settings), but DB status may remain "processing" |
| **Network** | Connection loss | Message loss during sending (before acknowledgment) |
| **Disk** | Storage full | Data loss in DB, message loss in RabbitMQ |

**Special case — "zombie tasks":**
If a worker crashes after updating status to "processing" but before completing, the task may get "stuck". This is not handled in the current implementation.

### 4. Production Improvements

**Required:**

- [ ] **Retry with exponential backoff**: Retry processing with increasing intervals
- [ ] **Dead Letter Queue (DLQ)**: Separate queue for messages that failed after N attempts
- [ ] **Graceful shutdown**: Proper worker termination with current task completion
- [ ] **Health checks**: Verify DB and RabbitMQ connections
- [ ] **Logging**: Structured logs (JSON) to stdout for aggregation
- [ ] **Metrics**: Prometheus/Grafana — processing latency, queue size, error rate
- [ ] **Timeout**: Limit task processing time
- [ ] **Idempotency**: Prevent duplicate task processing

**Nice to have:**

- [ ] **Alerts**: Notifications on queue growth, errors, service unavailability
- [ ] **Tracing**: OpenTelemetry for tracking task journey through the system
- [ ] **Rate limiting**: Limit task creation requests
- [ ] **Authentication**: JWT/API keys for API access
- [ ] **Migrations**: Alembic for DB schema versioning
- [ ] **CI/CD**: Automated tests, linters, deployment
- [ ] **Secrets management**: HashiCorp Vault instead of environment variables

**Example DLQ setup:**
```python
# When declaring the queue
queue = await channel.declare_queue(
    "tasks_queue",
    durable=True,
    arguments={
        "x-dead-letter-exchange": "",
        "x-dead-letter-routing-key": "tasks_dlq",
        "x-message-ttl": 60000  # 60 seconds
    }
)
```

---

## Project Structure

```
├── app/
│   ├── api/
│   │   ├── __init__.py
│   │   └── tasks.py      # API endpoints
│   ├── worker/
│   │   ├── __init__.py
│   │   └── consumer.py   # RabbitMQ consumer
│   ├── __init__.py
│   ├── config.py         # Settings
│   ├── database.py       # DB connection
│   ├── main.py           # FastAPI app
│   ├── models.py         # SQLAlchemy models
│   ├── queue.py          # RabbitMQ publisher
│   └── schemas.py        # Pydantic schemas
├── .dockerignore
├── .gitignore
├── docker-compose.yml
├── Dockerfile
├── README.md
└── requirements.txt
```

## Testing

Create multiple tasks and verify processing:

```bash
# Create 5 tasks
for i in {1..5}; do
  curl -X POST http://localhost:8080/tasks \
    -H "Content-Type: application/json" \
    -d "{\"payload\": \"task $i\"}"
  echo
done

# Check status (use actual task_id)
curl http://localhost:8080/tasks/{task_id}
```

Worker logs:
```bash
docker-compose logs -f worker
```
