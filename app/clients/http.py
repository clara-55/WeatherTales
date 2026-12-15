import httpx
import asyncio

MAX_ATTEMPTS = 4

class ExternalAPIError(Exception):
    """An external API did not answer correctly"""

async def get_json(url:str, params: dict | None = None, headers: dict | None = None) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        for attempt in range(MAX_ATTEMPTS):
            try:
                response = await client.get(url, params=params, headers=headers)
                response.raise_for_status()
                return response.json()
            except httpx.TransportError as error:
                reason = type(error).__name__
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                reason = f"HTTP {status}"
                if status != 429 and status < 500:
                    raise ExternalAPIError(f"{url}: {reason}") from error
            if attempt < MAX_ATTEMPTS - 1:
                await asyncio.sleep(2 ** attempt)
        raise ExternalAPIError(f"{url}: {reason} after {MAX_ATTEMPTS} attempts")
