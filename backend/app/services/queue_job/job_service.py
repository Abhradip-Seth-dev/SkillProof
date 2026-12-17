from app.core.rabbitmq import channel
import json
import aio_pika

async def publish_submission_job(submisson_id:str):
    message_body = {
        "event":"submisson.evaluate",
        "submission_id": submisson_id
    }

    message = aio_pika.Message(
        body=json.dumps(message_body).encode('utf-8'),
        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        content_type='application/json'
    )

    await channel.default_exchange.publish(
        message,
        routing_key="submission.evaluate",
    )
    
