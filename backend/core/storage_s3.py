"""
S3-compatible file storage (self-hosted Garage or SeaweedFS, or AWS S3 / Cloudflare R2), used when FILE_STORAGE='s3'.

Two buckets, because a self-hosted store such as Garage has no per-folder public policy:
  - S3_PRIVATE_BUCKET: every sensitive document (hire documents, leave/expense/separation files, attachments). Never public;
    only a short-lived presigned URL can fetch a file.
  - S3_PUBLIC_BUCKET: profile photos and company logos, which need a permanent URL for <img> tags and emails. Served
    read-only from S3_PUBLIC_BASE_URL (the bucket's website endpoint or a CDN in front of it).

Every stored name gets a short random suffix, so an upload never overwrites another file of the same name (ImageKit did
this on its own; S3 overwrites silently).
"""
from __future__ import annotations

import logging
import mimetypes
import os
import uuid

from django.conf import settings

logger = logging.getLogger(__name__)

_client = None


def _get_client():
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config

        _client = boto3.client(
            's3', endpoint_url=settings.S3_ENDPOINT_URL or None, region_name=settings.S3_REGION or None,
            aws_access_key_id=settings.S3_ACCESS_KEY, aws_secret_access_key=settings.S3_SECRET_KEY,
            # Path-style addressing works on every self-hosted store; bounded timeouts like the ImageKit client.
            config=Config(signature_version='s3v4', s3={'addressing_style': 'path'}, connect_timeout=5, read_timeout=30,
                          retries={'max_attempts': 2}),
        )
    return _client


def bucket(is_private: bool) -> str:
    return settings.S3_PRIVATE_BUCKET if is_private else settings.S3_PUBLIC_BUCKET


def unique_name(name: str) -> str:
    """`docs/2026/12/pan.pdf` -> `docs/2026/12/pan_3f9a1c2b.pdf`."""
    name = name.replace('\\', '/').lstrip('/')
    stem, ext = os.path.splitext(name)
    return f'{stem}_{uuid.uuid4().hex[:8]}{ext}'


def upload(name: str, data: bytes, *, is_private: bool) -> str:
    """Store `data` and return the stored name. Raises core.storage.StorageUnavailable when the store cannot be reached."""
    from botocore.exceptions import BotoCoreError, ClientError

    from core.storage import StorageUnavailable

    key = unique_name(name)
    content_type = mimetypes.guess_type(key)[0] or 'application/octet-stream'
    try:
        _get_client().put_object(Bucket=bucket(is_private), Key=key, Body=data, ContentType=content_type)
    except (BotoCoreError, ClientError) as exc:
        logger.warning('S3 upload did not complete (%s); nothing was stored.', type(exc).__name__)
        raise StorageUnavailable('The file storage did not respond in time.') from exc
    return key


def delete(name: str, *, is_private: bool) -> None:
    _get_client().delete_object(Bucket=bucket(is_private), Key=name)


def read(name: str, *, is_private: bool) -> bytes:
    return _get_client().get_object(Bucket=bucket(is_private), Key=name)['Body'].read()


def size(name: str, *, is_private: bool) -> int:
    return int(_get_client().head_object(Bucket=bucket(is_private), Key=name)['ContentLength'])


def public_url(name: str) -> str:
    return f'{settings.S3_PUBLIC_BASE_URL.rstrip("/")}/{name}'


def signed_url(name: str, ttl: int) -> str:
    return _get_client().generate_presigned_url(
        'get_object', Params={'Bucket': settings.S3_PRIVATE_BUCKET, 'Key': name}, ExpiresIn=ttl,
    )
