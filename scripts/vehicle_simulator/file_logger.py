"""
File logger for writing telemetry to JSONL files.
"""

import json
import os
from pathlib import Path
from typing import Dict
from datetime import datetime
import asyncio

from .config import config


class FileLogger:
    """Async file logger for telemetry data"""
    
    def __init__(self):
        self.file_handle = None
        self.total_written = 0
        self.current_file_size_mb = 0.0
        self.current_file_path = None
        self._lock = asyncio.Lock()
    
    async def __aenter__(self):
        """Async context manager entry"""
        if config.log_file_enabled:
            await self._open_log_file()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.file_handle:
            self.file_handle.close()
    
    async def _open_log_file(self):
        """Open log file for writing"""
        # Create logs directory if it doesn't exist
        log_dir = Path(config.log_file_path).parent
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate timestamped filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_path = Path(config.log_file_path)
        self.current_file_path = base_path.parent / f"{base_path.stem}_{timestamp}{base_path.suffix}"
        
        # Open file in append mode
        self.file_handle = open(self.current_file_path, 'a', encoding='utf-8')
        self.current_file_size_mb = 0.0
    
    async def _rotate_if_needed(self):
        """Rotate log file if size exceeds limit"""
        if self.current_file_size_mb >= config.log_file_rotation_mb:
            # Close current file
            if self.file_handle:
                self.file_handle.close()
            
            # Open new file
            await self._open_log_file()
    
    async def write_telemetry(self, telemetry: Dict) -> bool:
        """
        Write telemetry to file in JSONL format.
        
        Returns:
            True if written successfully, False otherwise
        """
        
        if not config.log_file_enabled or not self.file_handle:
            return False
        
        async with self._lock:
            try:
                # Write JSON line
                json_line = json.dumps(telemetry, default=str) + '\n'
                self.file_handle.write(json_line)
                self.file_handle.flush()  # Ensure data is written
                
                # Update stats
                self.total_written += 1
                self.current_file_size_mb += len(json_line.encode('utf-8')) / (1024 * 1024)
                
                # Check if rotation needed
                await self._rotate_if_needed()
                
                return True
            
            except Exception as e:
                print(f"Error writing to log file: {e}")
                return False
    
    def get_stats(self) -> Dict:
        """Get file logger statistics"""
        return {
            "total_written": self.total_written,
            "current_file": str(self.current_file_path) if self.current_file_path else None,
            "current_size_mb": round(self.current_file_size_mb, 2)
        }

