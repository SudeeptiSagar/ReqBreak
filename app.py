"""Start ReqBreak on this computer and open it in the browser:  python app.py"""
import argparse
import os
import socket
import threading
import webbrowser

import uvicorn


def free_port(first):
    """The first port nobody is using, so a second window does not fail."""
    for port in range(first, first + 20):
        with socket.socket() as test:
            if test.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return first


def main():
    hosted = "PORT" in os.environ  # set by hosting services
    parser = argparse.ArgumentParser(description="Change one requirement and see what breaks.")
    parser.add_argument("--host", default="0.0.0.0" if hosted else "127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 0)))
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    port = args.port or free_port(8600)
    address = f"http://localhost:{port}"
    print(f"\n  ReqBreak is running at {address}\n  Press Ctrl+C to stop it.\n", flush=True)
    if not hosted and not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [address]).start()
    uvicorn.run("reqbreak.web.server:app", host=args.host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
