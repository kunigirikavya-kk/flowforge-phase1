import asyncio
import time

from app.modules.concurrency import gather_async


async def controlled_task(delay: float) -> float:
    await asyncio.sleep(delay)
    return delay

async def benchmark(count: int = 100, delay: float = 0.01) -> dict:
    started = time.perf_counter()
    sequential = []
    for _ in range(count):
        sequential.append(await controlled_task(delay))
    sequential_duration = time.perf_counter() - started

    started = time.perf_counter()
    await gather_async(controlled_task(delay) for _ in range(count))
    concurrent_duration = time.perf_counter() - started
    return {
        "tasks": count,
        "sequential_seconds": round(sequential_duration, 4),
        "asyncio_seconds": round(concurrent_duration, 4),
        "sequential_task_count": len(sequential),
    }

if __name__ == "__main__":
    print(asyncio.run(benchmark()))
