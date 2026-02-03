import json

import aio_pika
from aio_pika import Message

from app.config import settings


async def get_rabbitmq_connection():
    """Create connection to RabbitMQ."""
    return await aio_pika.connect_robust(settings.rabbitmq_url)


async def publish_task(task_id: str, payload: str):
    """Publish task to the queue."""
    connection = await get_rabbitmq_connection()

    async with connection:
        channel = await connection.channel()

        # Declare queue (durable to survive restarts)
        queue = await channel.declare_queue(
            settings.queue_name,
            durable=True
        )

        message_body = json.dumps({
            "task_id": task_id,
            "payload": payload
        })

        # Publish message with persistence
        await channel.default_exchange.publish(
            Message(
                body=message_body.encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT
            ),
            routing_key=settings.queue_name
        )
