import asyncio
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import partial
from typing import Awaitable, Callable, Iterable, TypeVar

import aiohttp

T = TypeVar("T")
R = TypeVar("R")

async def gather_async(tasks: Iterable[Awaitable[T]]) -> list[T]:
    return await asyncio.gather(*tasks)

async def fetch_urls(urls: Iterable[str], timeout_seconds: float = 15.0) -> list[dict]:
    timeout = aiohttp.ClientTimeout(total=timeout_seconds)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async def fetch(url: str) -> dict:
            if not url.startswith(("http://", "https://")):
                raise ValueError("URL must use HTTP or HTTPS")
            async with session.get(url) as response:
                return {"url": url, "status": response.status, "body": await response.text()}
        return await asyncio.gather(*(fetch(url) for url in urls))

async def run_thread_pool(function: Callable[..., R], items: Iterable[T], *args, max_workers: int = 8) -> list[R]:
    loop = asyncio.get_running_loop()
    operation = partial(function, *args)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return await asyncio.gather(*(loop.run_in_executor(pool, operation, item) for item in items))

async def run_process_pool(function: Callable[[T], R], items: Iterable[T], max_workers: int | None = None) -> list[R]:
    loop = asyncio.get_running_loop()
    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        return await asyncio.gather(*(loop.run_in_executor(pool, function, item) for item in items))
