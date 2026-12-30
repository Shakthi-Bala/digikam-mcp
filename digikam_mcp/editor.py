import argparse
import asyncio
import io
import os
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


def create_app(renderer: Path, port: int):
    renderer = renderer.resolve()
    address = f"127.0.0.1:{port}"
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

    async def local_only(request, call_next):
        if request.headers.get("host") != address:
            return Response(status_code=403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.add_middleware(BaseHTTPMiddleware, dispatch=local_only)
    return app


def main():
    parser = argparse.ArgumentParser(description="Open the local digiKam photo editor.")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--renderer", type=Path, default=os.getenv("DIGIKAM_RENDER", "./digikam-render"))
    args = parser.parse_args()
    if not args.renderer.is_file() or not os.access(args.renderer, os.X_OK):
        parser.error("Build digikam-render or set DIGIKAM_RENDER to the helper path.")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", args.port))
        port = listener.getsockname()[1]
        app = create_app(args.renderer.resolve(), port)
        url = f"http://127.0.0.1:{port}/"
        print(f"digiKam editor: {url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        config = uvicorn.Config(app, access_log=False, proxy_headers=False)
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == "__main__":
    main()
