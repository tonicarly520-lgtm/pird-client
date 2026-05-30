"""pird-client — Python SDK for the PIRD product-image API.

Quickstart:

    from pird_client import Client, signup

    info = signup("you@example.com")     # 20 free calls, key shown once
    client = Client(api_key=info["api_key"])
    result = client.process("flower.jpg", tone="ceremonial", language="zh")
    print(result.description.title)
"""

from .client import Client, signup
from .errors import (
    ApiError,
    AuthError,
    InvalidImage,
    QuotaExhausted,
    RateLimited,
    UpstreamError,
)
from .models import CutResult, DescribeResult, Description, ProcessResult, Quota

__version__ = "0.1.0"

__all__ = [
    "Client",
    "signup",
    "Description",
    "ProcessResult",
    "DescribeResult",
    "CutResult",
    "Quota",
    "ApiError",
    "AuthError",
    "InvalidImage",
    "QuotaExhausted",
    "RateLimited",
    "UpstreamError",
]
