"""File downloads shared by the payroll views."""
import logging

import requests as http_requests
from django.http import HttpResponse, StreamingHttpResponse

from core.responses import error

logger = logging.getLogger(__name__)


def _attachment(name: str) -> str:
    safe = ''.join(ch for ch in name if ch.isascii() and ch.isprintable() and ch not in '"\\;').strip()
    return f'attachment; filename="{safe or "file"}"'


def stream_private_file(file, name: str):
    """A privately stored upload, fetched with the server's own access and passed on (its address is never given out)."""
    try:
        upstream = http_requests.get(file.url, stream=True, timeout=30)
        upstream.raise_for_status()
    except Exception:
        logger.exception('Private payroll file download failed')
        return error('File temporarily unavailable.', http_status=502)
    response = StreamingHttpResponse(upstream.iter_content(chunk_size=8192),
                                     content_type=upstream.headers.get('content-type', 'application/octet-stream'))
    response['Content-Disposition'] = _attachment(name)
    return response


def file_response(content: bytes, content_type: str, name: str) -> HttpResponse:
    response = HttpResponse(content, content_type=content_type)
    response['Content-Disposition'] = _attachment(name)
    return response
