import asyncio
import json
import aio_pika
import os
from dotenv import load_dotenv
load_dotenv()

async def process_message(message:aio_pika.IncomingMessage):
    async with message.process():
        payload = await json.loads(message.body.decode())

        event = payload.get("event")
        submission_id = payload.get("submission_id")

        if event!= "submission.evaluated" or not submission_id:
            raise ValueError("Invalid evaluation job")

        print(f"Received evaluation job: {submission_id}")


async def main():
    rabbitmq_url = os.getenv("RABBITMQ_URL")
    if not rabbitmq_url:
        raise ValueError("RABBITMQ_URL not set") 

    connection  = await aio_pika.connect_robust(rabbitmq_url)   

    async with connection:
        channel = await connection.channel()

        await channel.set_qos(prefetch_count=1)

        queue = await channel.declare_queue(
            "submission.evaluate",
            durable=True,
        )

        print("Worker started. Waiting for submission jobs...")

        await queue.consume(process_message)

        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())

        
        
        