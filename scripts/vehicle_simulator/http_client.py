"""
Async HTTP client for sending telemetry to ingestion service.
"""

import asyncio
from typing import Dict, Optional
import aiohttp
from datetime import datetime

from .config import config


class HTTPClient:
    """Async HTTP client with retry logic"""
    
    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None
        self.total_sent = 0
        self.total_errors = 0
        self.total_retries = 0
    
    async def __aenter__(self):
        """Async context manager entry"""
        timeout = aiohttp.ClientTimeout(total=config.http_timeout)
        self.session = aiohttp.ClientSession(timeout=timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    async def send_telemetry(
        self,
        telemetry: Dict,
        vehicle_id: str
    ) -> tuple[bool, Optional[str]]:
        """
        Send telemetry to ingestion service with retry logic.
        
        Returns:
            (success: bool, error_message: Optional[str])
        """
        
        if not self.session:
            return False, "HTTP session not initialized"
        
        for attempt in range(config.http_retry_attempts):
            try:
                async with self.session.post(
                    config.ingestion_url,
                    json=telemetry,
                    headers={
                        "Content-Type": "application/json",
                        "X-API-Key": config.api_key
                    }
                ) as response:
                    
                    if response.status in [200, 201, 202]:
                        self.total_sent += 1
                        return True, None
                    
                    elif response.status in [400, 422]:
                        # Client error - don't retry
                        error_text = await response.text()
                        self.total_errors += 1
                        return False, f"Client error {response.status}: {error_text}"
                    
                    elif response.status in [500, 502, 503, 504]:
                        # Server error - retry
                        if attempt < config.http_retry_attempts - 1:
                            self.total_retries += 1
                            await asyncio.sleep(config.http_retry_delay * (attempt + 1))
                            continue
                        else:
                            self.total_errors += 1
                            return False, f"Server error {response.status} after {attempt + 1} attempts"
                    
                    else:
                        # Unexpected status
                        self.total_errors += 1
                        return False, f"Unexpected status {response.status}"
            
            except aiohttp.ClientError as e:
                # Network error - retry
                if attempt < config.http_retry_attempts - 1:
                    self.total_retries += 1
                    await asyncio.sleep(config.http_retry_delay * (attempt + 1))
                    continue
                else:
                    self.total_errors += 1
                    return False, f"Network error after {attempt + 1} attempts: {str(e)}"
            
            except asyncio.TimeoutError:
                # Timeout - retry
                if attempt < config.http_retry_attempts - 1:
                    self.total_retries += 1
                    await asyncio.sleep(config.http_retry_delay * (attempt + 1))
                    continue
                else:
                    self.total_errors += 1
                    return False, f"Timeout after {attempt + 1} attempts"
            
            except Exception as e:
                # Unexpected error - don't retry
                self.total_errors += 1
                return False, f"Unexpected error: {str(e)}"
        
        # Should never reach here
        self.total_errors += 1
        return False, "Max retries exceeded"
    
    def get_stats(self) -> Dict:
        """Get HTTP client statistics"""
        return {
            "total_sent": self.total_sent,
            "total_errors": self.total_errors,
            "total_retries": self.total_retries,
            "success_rate": (
                self.total_sent / (self.total_sent + self.total_errors)
                if (self.total_sent + self.total_errors) > 0
                else 0.0
            )
        }

