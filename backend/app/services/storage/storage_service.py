from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Optional


class StorageService(ABC):
    @abstractmethod
    async def save_file(self, file: Any, filename: str) -> Dict[str, Any]:
        """Save a file and return metadata."""
        pass

    @abstractmethod
    async def get_file_path(self, filename: str) -> str:
        """Get the full path to a stored file."""
        pass

    @abstractmethod
    async def delete_file(self, filename: str) -> bool:
        """Delete a stored file."""
        pass

    @abstractmethod
    async def validate_file(self, file: Any) -> bool:
        """Validate file before saving."""
        pass

    @abstractmethod
    async def generate_checksum(self, file_path: str) -> str:
        """Generate checksum for a file."""
        pass

    @abstractmethod
    async def get_file_metadata(self, filename: str) -> Dict[str, Any]:
        """Get metadata for a stored file."""
        pass
