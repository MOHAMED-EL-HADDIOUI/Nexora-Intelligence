# Placeholder for future S3 storage implementation
# This module defines an S3StorageService that conforms to the StorageService interface.
# It is intentionally left minimal for now; the upload endpoint currently uses LocalStorageService.

from .storage_service import StorageService


class S3StorageService(StorageService):
    def __init__(self, bucket_name: str, region: str = "us-east-1"):
        self.bucket_name = bucket_name
        self.region = region
        # In a real implementation you would initialise a boto3 client here.
        # For now, raise NotImplementedError for all methods.

    async def save_file(self, file, filename: str):
        raise NotImplementedError("S3 storage not implemented yet")

    async def get_file_path(self, filename: str) -> str:
        raise NotImplementedError("S3 storage not implemented yet")

    async def delete_file(self, filename: str) -> bool:
        raise NotImplementedError("S3 storage not implemented yet")

    async def validate_file(self, file) -> bool:
        raise NotImplementedError("S3 storage not implemented yet")

    async def generate_checksum(self, file_path: str) -> str:
        raise NotImplementedError("S3 storage not implemented yet")

    async def get_file_metadata(self, filename: str):
        raise NotImplementedError("S3 storage not implemented yet")
