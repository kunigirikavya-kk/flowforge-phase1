import asyncio

from app.modules.concurrency import gather_async


def test_asyncio_gather():
    async def value(number: int) -> int:
        await asyncio.sleep(0.001)
        return number * 2
    result = asyncio.run(gather_async(value(number) for number in range(5)))
    assert result == [0, 2, 4, 6, 8]
