"""Entry point for the Voxora – AI Voice Studio desktop application."""

import os


def _normalize_proxy_env() -> None:
    """Convert unsupported 'socks://' proxy scheme to 'socks5://' for httpx."""
    for key in ("ALL_PROXY", "all_proxy", "HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy"):
        val = os.environ.get(key)
        if val and val.lower().startswith("socks://"):
            os.environ[key] = "socks5://" + val[len("socks://"):]


_normalize_proxy_env()

from voxora.app import run_app  # noqa: E402

if __name__ == "__main__":
    run_app()
