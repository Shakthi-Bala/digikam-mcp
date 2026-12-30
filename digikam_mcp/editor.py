import argparse
import asyncio
import base64
import io
import ipaddress
import json
import os
import secrets
import socket
import subprocess
import tempfile
import webbrowser
from pathlib import Path
from typing import Literal

import uvicorn
from PIL import Image, ImageCms
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from .develop import Adjustments, SRGB, decode, develop

WEB = Path(__file__).with_name("web")
MAX_BYTES = 128 * 1024 * 1024


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    edits: Adjustments
    format: Literal["jpeg", "png"] = "jpeg"
    quality: int = Field(94, ge=40, le=100)
    edge: int = Field(0, ge=0, le=32000)


def respond(path, operation, options, renderer):
    image, kind = decode(path)
    width, height = image.size
    if operation == "open":
        image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    else:
        image = develop(image, options.edits, renderer)
        if operation == "export" and options.edge:
            image.thumbnail((options.edge, options.edge), Image.Resampling.LANCZOS)

    output = io.BytesIO()
    if operation == "export" and options.format == "jpeg":
        image.save(output, "JPEG", quality=options.quality, subsampling=0, icc_profile=SRGB.tobytes())
        mime = "image/jpeg"
    else:
        image.save(output, "PNG", compress_level=1, icc_profile=SRGB.tobytes())
        mime = "image/png"
    return Response(output.getvalue(), media_type=mime, headers={
        "X-Width": str(width), "X-Height": str(height), "X-Kind": kind,
        "Cache-Control": "no-store",
    })


TAILNET = ipaddress.ip_network("100.64.0.0/10")


def tablet_ip():
    try:
        result = subprocess.run(["tailscale", "status", "--json"], capture_output=True,
                                check=True, timeout=6)
        status = json.loads(result.stdout)
        if status.get("BackendState") == "Running":
            for value in status.get("TailscaleIPs") or []:
                if ipaddress.ip_address(value) in TAILNET:
                    return value
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValueError("Start Tailscale and sign in on this computer before using --ipad.") from exc
    raise ValueError("Connect this computer to Tailscale before using --ipad.")


def create_app(renderer: Path, port: int, *, tablet: str | None = None):
    renderer = renderer.resolve()
    if tablet is not None and ipaddress.ip_address(tablet) not in TAILNET:
        raise ValueError("Choose a Tailscale IPv4 address")
    address = f"{tablet or '127.0.0.1'}:{port}"
    password = secrets.token_hex(6) if tablet else None
    if password:
        print(f"Safari login — username: ipad   password: {password}", flush=True)
        auth = b"Basic " + base64.b64encode(f"ipad:{password}".encode())
    queue = asyncio.Semaphore(1)

    async def handle(request):
        if request.method == "GET":
            if request.url.path == "/":
                return FileResponse(WEB / "index.html")
            return await static.get_response(request.path_params["file"], request.scope)

        if (request.headers.get("origin") != f"http://{address}"
                or request.headers.get("content-type") != "application/octet-stream"):
            return Response(status_code=403)

        operation = request.path_params["operation"]
        if operation not in ("open", "preview", "export"):
            return Response(status_code=404)
        try:
            settings = Output.model_validate_json(request.headers.get("x-edit", '{"edits":{}}'))
        except ValidationError as exc:
            return JSONResponse({"error": exc.errors()[0]["msg"]}, status_code=422)
        try:
            async with queue:
                with tempfile.TemporaryDirectory(prefix="digikam-web-") as directory:
                    path = Path(directory) / "photo"
                    with path.open("wb") as destination:
                        size = 0
                        async for data in request.stream():
                            size += len(data)
                            if size > MAX_BYTES:
                                return JSONResponse({"error": "File exceeds 128 MiB"}, status_code=413)
                            destination.write(data)
                    if not size:
                        raise ValueError("Choose a non-empty photo")
                    return await run_in_threadpool(respond, path, operation, settings, renderer)
        except (ValueError, OSError, Image.DecompressionBombError, ImageCms.PyCMSError,
                subprocess.TimeoutExpired, SyntaxError) as exc:
            return JSONResponse({"error": str(exc)[:220]}, status_code=422)

    static = StaticFiles(directory=WEB)
    app = Starlette(routes=[
        Route("/", handle),
        Route("/api/{operation}", handle, methods=["POST"]),
        Route("/{file}", handle),
    ])

    async def check_access(request, call_next):
        if request.headers.get("host") != address:
            return Response(status_code=403)
        if password:
            supplied = request.headers.get("authorization", "").encode()
            if not secrets.compare_digest(supplied, auth):
                return Response(status_code=401, headers={
                    "WWW-Authenticate": 'Basic realm="digiKam Studio"',
                    "Cache-Control": "no-store",
                })
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.add_middleware(BaseHTTPMiddleware, dispatch=check_access)
    return app


def main():
    parser = argparse.ArgumentParser(description="Open the local digiKam photo editor.")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--ipad", action="store_true",
                        help="Serve on this computer's private Tailscale address with a temporary password")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--renderer", type=Path, default=os.getenv("DIGIKAM_RENDER", "./digikam-render"))
    args = parser.parse_args()
    if not args.renderer.is_file() or not os.access(args.renderer, os.X_OK):
        parser.error("Build digikam-render or set DIGIKAM_RENDER to the helper path.")
    try:
        host = tablet_ip() if args.ipad else "127.0.0.1"
    except ValueError as exc:
        parser.error(str(exc))
    with socket.socket() as listener:
        try:
            listener.bind((host, args.port))
        except OSError as exc:
            parser.error(f"Cannot listen on {host}:{args.port} ({exc}). Try --port 0.")
        port = listener.getsockname()[1]
        app = create_app(args.renderer.resolve(), port, tablet=host if args.ipad else None)
        url = f"http://{host}:{port}/"
        print(f"digiKam editor: {url}", flush=True)
        if not args.ipad and not args.no_browser:
            webbrowser.open(url)
        config = uvicorn.Config(app, access_log=False, proxy_headers=False)
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == "__main__":
    main()
