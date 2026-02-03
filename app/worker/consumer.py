import asyncio
import json
import random
import traceback
from datetime import datetime

import aio_pika
from sqlalchemy import select, update

from app.config import settings
from app.database import async_session_maker, init_db
from app.models import Task, TaskStatus


async def process_task(task_id: str, payload: str) -> str:
    """
    Simulate task processing.

    In real scenario this could be:
    - Sending emails
    - Processing images
    - Making API calls
    - Running ML models
    """
    processing_time = random.randint(
        settings.min_processing_time,
        settings.max_processing_time
    )
    await asyncio.sleep(processing_time)

    # Simulate occasional failures (10% chance)
    if random.random() < 0.1:
        raise Exception("Random processing failure")

    return f"Processed payload '{payload}' in {processing_time} seconds"


async def update_task_status(task_id: str, status: TaskStatus, result: str | None = None):
    """Update task status in database."""
    async with async_session_maker() as session:
        await session.execute(
            update(Task)
            .where(Task.id == task_id)
            .values(status=status, result=result, updated_at=datetime.utcnow())
        )
        await session.commit()


async def handle_message(message: aio_pika.IncomingMessage):
    """Process a single message from the queue."""
    async with message.process():
        try:
            data = json.loads(message.body.decode())
            task_id = data["task_id"]
            payload = data["payload"]

            print(f"[Worker] Processing task {task_id}")

            # Update status to processing
            await update_task_status(task_id, TaskStatus.PROCESSING)

            # Process the task
            result = await process_task(task_id, payload)

            # Update status to done
            await update_task_status(task_id, TaskStatus.DONE, result)
            print(f"[Worker] Task {task_id} completed successfully")

        except Exception as e:
            error_msg = f"Error: {str(e)}"
            print(f"[Worker] Task {task_id} failed: {error_msg}")
            traceback.print_exc()

            # Update status to failed
            await update_task_status(task_id, TaskStatus.FAILED, error_msg)


async def main():
    """Main worker loop."""
    print("[Worker] Starting worker...")

    # Initialize database
    await init_db()

    # Connect to RabbitMQ with retry
    connection = None
    for attempt in range(10):
        try:
            connection = await aio_pika.connect_robust(settings.rabbitmq_url)
            break
        except Exception as e:
            print(f"[Worker] RabbitMQ connection attempt {attempt + 1} failed: {e}")
            await asyncio.sleep(2)

    if not connection:
        print("[Worker] Failed to connect to RabbitMQ")
        return

    print("[Worker] Connected to RabbitMQ")

    channel = await connection.channel()

    # Set prefetch count (process one message at a time per worker)
    await channel.set_qos(prefetch_count=1)

    # Declare queue
    queue = await channel.declare_queue(
        settings.queue_name,
        durable=True
    )

    print(f"[Worker] Listening on queue '{settings.queue_name}'...")

    # Start consuming
    await queue.consume(handle_message)

    # Keep worker running
    try:
        await asyncio.Future()
    finally:
        await connection.close()


if __name__ == "__main__":
    asyncio.run(main())
