"""Three-line quickstart: signup → process → print.

    pip install pird-client
    python quickstart.py path/to/your_product.jpg
"""

from __future__ import annotations

import os
import sys

from pird_client import Client, QuotaExhausted, signup


def main(image_path: str) -> None:
    # 1. Get a key (or reuse one from env)
    api_key = os.environ.get("PIRD_API_KEY")
    if not api_key:
        email = input("Email for signup: ").strip()
        info = signup(email)
        api_key = info["api_key"]
        print(f"\n✓ Signed up — save this key:\n  {api_key}\n")
        print("Set PIRD_API_KEY env var next time to skip signup.")

    # 2. Call the API
    client = Client(api_key=api_key)
    try:
        result = client.process(image_path, tone="ceremonial", language="zh")
    except QuotaExhausted as e:
        print(f"Out of credits — buy at {e.buy_url}")
        return

    # 3. Show what came back
    d = result.description
    print(f"\n  Title:    {d.title}")
    print(f"  Short:    {d.short_description}")
    print(f"  Category: {d.detected_category}")
    print(f"  Colors:   {', '.join(d.detected_colors)}")
    print(f"  Tags:     {', '.join(d.suggested_tags)}")
    if result.clean_image_url:
        print(f"\n  Clean image: {result.clean_image_url}")
    print(f"\n  Took {result.elapsed_ms} ms")
    if result.quota.free_remaining is not None:
        print(f"  Free remaining: {result.quota.free_remaining}")
    if result.quota.paid_balance is not None:
        print(f"  Paid balance:   {result.quota.paid_balance:.2f}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])
