import os
import aio_pika

connection = None
submisson_queue = None
channel=None

async def connect_rabbitmq():
    global channel,connection,submisson_queue
    rabbitmq_url=os.getenv("RABBITMQ_URL")
    connection=await aio_pika.connect_robust(rabbitmq_url)
    channel = await connection.channel()

    await channel.set_qos(prefetch_count=10)

    submission_queue = await channel.declare_queue(
        "submission.evaluate",
        durable=True,
    )

    print("Connected to RabbitMQ")

async def disconnect_rabbitmq():
    global connection

    if connection and not connection.is_closed:
        await connection.close()
        print("Disconnected from RabbitMQ")

