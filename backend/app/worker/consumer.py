import asyncio
import json
import os
from uuid import UUID

import aio_pika
from dotenv import load_dotenv

from app.db.connection import asyncSessionlocal
from app.services.evaluation_service.evaluation_service import process_submission

load_dotenv()


async def process_message(message: aio_pika.IncomingMessage):
    async with message.process():
        payload = json.loads(message.body.decode())

        event = payload.get("event")
        submission_id = payload.get("submission_id")

        if event != "submission.evaluate" or not submission_id:
            raise ValueError("Invalid evaluation job")

        submission_uuid = UUID(submission_id)

        async with asyncSessionlocal() as db:
            result = await process_submission(
                db=db,
                submission_id=submission_uuid,
            )

        if result:
            print(
                f"Submission evaluated: {result['submission_id']} "
                f"({result['verdict']}, report_id={result['report_id']})"
            )
        else:
            print(f"Submission skipped: {submission_uuid}")


async def main():
    rabbitmq_url = os.getenv("RABBITMQ_URL")
    if not rabbitmq_url:
        raise ValueError("RABBITMQ_URL not set")

    connection = await aio_pika.connect_robust(rabbitmq_url)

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
