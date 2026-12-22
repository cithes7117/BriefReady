#!/usr/bin/env python3
"""One-command launcher for BriefReady (Zero external dependencies required)."""

import argparse
import sys
import webbrowser
from threading import Timer

from backend.config import settings
from backend.server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the BriefReady Project Brief Review web app.")
    parser.add_argument("--host", default=settings.host, help=f"Bind host (default: {settings.host})")
    parser.add_argument("--port", type=int, default=settings.port, help=f"Bind port (default: {settings.port})")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    server = create_server(host=args.host, port=args.port)

    print("=" * 64)
    print(f"  {settings.app_name} v{settings.version} — {settings.team_name}")
    print(f"  Running at: {url}")
    print("  Privacy:    Ephemeral in-memory processing (Zero DB storage)")
    print("  Stop:       Press Ctrl+C")
    print("=" * 64)

    if not args.no_browser and args.host in ("127.0.0.1", "localhost"):
        Timer(0.8, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down BriefReady server cleanly...")
    finally:
        server.server_close()


if __name__ == "__main__":
    if sys.version_info < (3, 9):
        sys.exit("BriefReady requires Python 3.9 or higher.")
    main()
