import httpx
import asyncio

MAX_ATTEMPTS = 4

class ExternalAPIError(Exception):
    """An external API did not answer correctly"""

async def get_json(url:str, params: dict | None = None, headers: dict | None = None,
                   attempts: int = MAX_ATTEMPTS, timeout: float = 10) -> dict:
    """GET with a timeout, and retries with backoff for network errors, 429 and 5xx."""
    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(attempts):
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
            if attempt < attempts - 1:
                await asyncio.sleep(2 ** attempt)
        raise ExternalAPIError(f"{url}: {reason} after {attempts} attempts")
