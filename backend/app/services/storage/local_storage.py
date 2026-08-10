import hashlib
import os
from pathlib import Path
from typing import Any, Dict

from fastapi import HTTPException, UploadFile

from .storage_service import StorageService


class LocalStorageService(StorageService):
    def __init__(
        self,
        upload_dir: str = "uploads/data-connections",
        max_size: int = 10 * 1024 * 1024,
    ):  # 10MB default
        self.upload_dir = Path(upload_dir)
        self.max_size = max_size
        self.allowed_extensions = {".csv", ".xlsx", ".xls"}
        self.allowed_mime_types = {
            "text/csv",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.ms-excel",
        }
        self.executable_extensions = {
            ".exe",
            ".bat",
            ".sh",
            ".cmd",
            ".js",
            ".py",
            ".php",
            ".jar",
            ".bin",
        }

        # Create upload directory if it doesn't exist
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_file(self, file: UploadFile, filename: str) -> Dict[str, Any]:
        # Validate file
        if not await self.validate_file(file):
            raise HTTPException(status_code=400, detail="Invalid file")

        # Generate safe filename
        safe_filename = self._generate_safe_filename(filename)
        file_path = self.upload_dir / safe_filename

        # Save file
        try:
            with open(file_path, "wb") as buffer:
                buffer.write(await file.read())
        except Exception as e:
            raise HTTPException(
                status_code=500, detail=f"Failed to save file: {str(e)}"
            )

        # Generate checksum
        checksum = await self.generate_checksum(str(file_path))

        return {
            "path": str(file_path),
            "size": file_path.stat().st_size,
            "checksum": checksum,
            "original_filename": filename,
        }

    async def get_file_path(self, filename: str) -> str:
        safe_filename = self._generate_safe_filename(filename)
        file_path = self.upload_dir / safe_filename
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        return str(file_path)

    async def delete_file(self, filename: str) -> bool:
        safe_filename = self._generate_safe_filename(filename)
        file_path = self.upload_dir / safe_filename
        if file_path.exists():
            try:
                file_path.unlink()
                return True
            except Exception as e:
                raise HTTPException(
                    status_code=500, detail=f"Failed to delete file: {str(e)}"
                )
        return False

    async def validate_file(self, file: UploadFile) -> bool:
        # Check file size
        if file.size > self.max_size:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Max size is {self.max_size / (1024 * 1024)}MB",
            )

        # Check file extension
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in self.allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type. Allowed types: {', '.join(self.allowed_extensions)}",
            )

        # Check MIME type
        if file.content_type not in self.allowed_mime_types:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported MIME type. Allowed types: {', '.join(self.allowed_mime_types)}",
            )

        # Check for executable files
        if file_ext in self.executable_extensions:
            raise HTTPException(
                status_code=400,
                detail="Executable files are not allowed",
            )

        return True

    async def generate_checksum(self, file_path: str) -> str:
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                # Read file in chunks to handle large files
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            return sha256_hash.hexdigest()
        except Exception as e:
            raise HTTPException(
                status_code=500, detail=f"Failed to generate checksum: {str(e)}"
            )

    async def get_file_metadata(self, filename: str) -> Dict[str, Any]:
        safe_filename = self._generate_safe_filename(filename)
        file_path = self.upload_dir / safe_filename

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")

        checksum = await self.generate_checksum(str(file_path))

        return {
            "path": str(file_path),
            "size": file_path.stat().st_size,
            "checksum": checksum,
            "original_filename": filename,
        }

    def _generate_safe_filename(self, filename: str) -> str:
        # Remove any path information
        filename = Path(filename).name
        # Generate a unique filename
        name, ext = os.path.splitext(filename)
        unique_id = hashlib.md5(os.urandom(32)).hexdigest()[:8]
        return f"{unique_id}_{name}{ext}"
