import os
from typing import Any
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings


class DocumentStorageUnavailable(RuntimeError):
    pass


class DocumentNotFound(FileNotFoundError):
    pass


def _configured_s3_values() -> tuple[str, str, str, str] | None:
    values = (
        settings.S3_ENDPOINT_URL,
        settings.S3_BUCKET,
        settings.S3_ACCESS_KEY_ID,
        settings.S3_SECRET_ACCESS_KEY,
    )
    if not any(values):
        return None
    if not all(values):
        raise DocumentStorageUnavailable("S3-compatible storage configuration is incomplete.")
    return (values[0] or "", values[1] or "", values[2] or "", values[3] or "")


def _s3_client() -> Any:
    values = _configured_s3_values()
    if not values:
        raise DocumentStorageUnavailable("Private document storage is not configured.")

    import boto3

    endpoint_url, _, access_key_id, secret_access_key = values
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        region_name=settings.S3_REGION,
    )


def _local_path(key: str) -> str:
    if os.path.basename(key) != key or key in ("", ".", ".."):
        raise DocumentStorageUnavailable("Invalid local document key.")
    path = os.path.abspath(os.path.join(settings.UPLOADS_DIR, key))
    if os.path.commonpath((os.path.abspath(settings.UPLOADS_DIR), path)) != os.path.abspath(settings.UPLOADS_DIR):
        raise DocumentStorageUnavailable("Invalid local document key.")
    return path


def store_document(key: str, content: bytes, content_type: str) -> None:
    values = _configured_s3_values()
    if values:
        _, bucket, _, _ = values
        try:
            _s3_client().put_object(
                Bucket=bucket,
                Key=key,
                Body=content,
                ContentType=content_type,
            )
        except (BotoCoreError, ClientError) as exc:
            raise DocumentStorageUnavailable("Private document storage could not save the file.") from exc
        return
    if settings.is_production:
        raise DocumentStorageUnavailable("Private document storage is not configured.")

    with open(_local_path(key), "wb") as file:
        file.write(content)


def read_document(key: str) -> bytes:
    values = _configured_s3_values()
    if values:
        _, bucket, _, _ = values
        try:
            response = _s3_client().get_object(Bucket=bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404", "NotFound"):
                raise DocumentNotFound("Document file was not found.") from exc
            raise DocumentStorageUnavailable("Private document storage could not retrieve the file.") from exc
        except BotoCoreError as exc:
            raise DocumentStorageUnavailable("Private document storage could not retrieve the file.") from exc
        body = response["Body"]
        try:
            return body.read()
        finally:
            body.close()
    if settings.is_production:
        raise DocumentStorageUnavailable("Private document storage is not configured.")

    with open(_local_path(key), "rb") as file:
        return file.read()


def delete_document(key: str) -> None:
    values = _configured_s3_values()
    if values:
        _, bucket, _, _ = values
        try:
            _s3_client().delete_object(Bucket=bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise DocumentStorageUnavailable("Private document storage could not delete the file.") from exc
        return
    if settings.is_production:
        raise DocumentStorageUnavailable("Private document storage is not configured.")

    path = _local_path(key)
    if os.path.exists(path):
        os.remove(path)


def generate_presigned_download_url(key: str, expires_in: int = 900) -> str:
    """
    Generates a secure presigned download URL for Backblaze B2 / S3 storage.
    Defaults to 900 seconds (15 minutes) validity.
    """
    values = _configured_s3_values()
    if not values:
        raise DocumentStorageUnavailable("Private document storage is not configured.")

    _, bucket, _, _ = values
    try:
        url = _s3_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires_in,
        )
        return url
    except (BotoCoreError, ClientError) as exc:
        raise DocumentStorageUnavailable("Failed to generate presigned download URL.") from exc
