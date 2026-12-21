import json

import aio_pika

from app.core import rabbitmq


async def publish_submission_job(submission_id: str) -> bool:
    if rabbitmq.channel is None or rabbitmq.channel.is_closed:
        return False

    message_body = {
        "event": "submission.evaluate",
        "submission_id": submission_id,
    }

    message = aio_pika.Message(
        body=json.dumps(message_body).encode("utf-8"),
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        content_type="application/json",
    )

    await rabbitmq.channel.default_exchange.publish(
        message,
        routing_key="submission.evaluate",
    )
    return True
