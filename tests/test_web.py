import io
import json
import os
from pathlib import Path

import pytest
from PIL import Image, ImageChops

pytest.importorskip("rawpy")
pytest.importorskip("pillow_heif")
from starlette.testclient import TestClient

from digikam_mcp.editor import create_app

URL = "http://127.0.0.1:8765"


@pytest.fixture
def editor():
    helper = Path(os.environ.get("DIGIKAM_RENDER", "./digikam-render"))
    with TestClient(create_app(helper, 8765), base_url=URL) as client:
        client.headers.update({"origin": URL, "content-type": "application/octet-stream"})
        yield client


def jpeg():
    photo = Image.new("RGB", (96, 64), (184, 65, 40))
    photo.paste((42, 89, 182), (48, 0, 96, 64))
    exif = Image.Exif()
    exif[274] = 6
    output = io.BytesIO()
    photo.save(output, "JPEG", quality=98, exif=exif)
    return output.getvalue()


def send(editor, action, data, edits=None, **options):
    values = {"edits": edits or {}, **options}
    response = editor.post("/api/" + action, content=data, headers={"x-edit": json.dumps(values)})
    assert response.is_success, response.text[:200]
    return Image.open(io.BytesIO(response.content))


def test_preview_matches_full_size_for_small_inputs(editor):
    source = jpeg()
    opened = editor.post("/api/open", content=source)
    assert opened.headers["x-kind"] == "JPEG"
    assert Image.open(io.BytesIO(opened.content)).size == (64, 96)
    edits = dict(basic={"exposure": 0.25, "temperature": 5500}, shadows=35,
                 rotation=90, crop=[0.25, 0, 0.75, 1], grain=5, curve=[0, 24, 49, 77, 98])
    preview = send(editor, "preview", opened.content, edits)
    export = send(editor, "export", source, edits, format="png")
    assert preview.size == export.size == (48, 64)
    assert ImageChops.difference(preview, export).getbbox() is None
    neutral = send(editor, "export", source, {"rotation": 90, "crop": edits["crop"]}, format="png")
    assert ImageChops.difference(neutral, export).getbbox()
    reduced = send(editor, "export", source, edits, format="jpeg", edge=32)
    assert reduced.format == "JPEG" and reduced.size == (24, 32)
    assert 274 not in reduced.getexif()


def test_heic_color_correction(editor):
    stream = io.BytesIO()
    Image.new("RGB", (160, 96), (144, 79, 60)).save(stream, "HEIF", quality=90)
    source = stream.getvalue()
    opened = editor.post("/api/open", content=source)
    assert opened.headers["x-kind"] == "HEIC"
    export = send(editor, "export", source, {"tint": 25}, format="jpeg")
    assert export.size == (160, 96)
    assert export.getpixel((80, 48))[1] < 79


def test_camera_raw(editor, tmp_path):
    np = pytest.importorskip("numpy")
    tifffile = pytest.importorskip("tifffile")
    pixels = np.tile(np.linspace(200, 3000, 640, dtype=np.uint16), (480, 1))
    pixels[0::2, 0::2] += 500
    pixels[1::2, 1::2] += 200
    matrix = (1, 1, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1, 1, 1)
    path = tmp_path / "bayer.dng"
    tifffile.imwrite(path, pixels, photometric=32803, metadata=None, extratags=[
        (271, "s", 0, "Demo", False), (272, "s", 0, "Camera", False),
        (50706, "B", 4, (1, 4, 0, 0), False), (50707, "B", 4, (1, 1, 0, 0), False),
        (50708, "s", 0, "Test Bayer", False), (33421, "H", 2, (2, 2), False),
        (33422, "B", 4, (0, 1, 1, 2), False), (50717, "I", 1, 4095, False),
        (50721, "2i", 9, matrix, False), (50728, "2I", 3, (1, 1, 1, 1, 1, 1), False),
        (50778, "H", 1, 21, False),
    ])
    raw = path.read_bytes()
    response = editor.post("/api/open", content=raw)
    assert response.headers["x-kind"] == "RAW"
    result = send(editor, "export", raw, {"basic": {"exposure": -0.3}}, format="png")
    assert result.size == (640, 480)
    assert result.getpixel((90, 100))[0] < result.getpixel((550, 100))[0]


def test_selective_color_preserves_neutrals(editor):
    source = Image.new("RGB", (100, 60), "red")
    source.paste((0, 0, 255), (30, 0, 65, 60))
    source.paste((100, 100, 100), (65, 0, 100, 60))
    stream = io.BytesIO()
    source.save(stream, "PNG")
    bands = [[0, -100, 0]] + [[0, 0, 0]] * 7
    result = send(editor, "export", stream.getvalue(), {"mixer": bands}, format="png")
    assert result.getpixel((10, 10)) == (255, 255, 255)
    assert result.getpixel((40, 10))[2] == 255
    assert result.getpixel((90, 10)) == (100, 100, 100)


def test_invalid_input_and_cross_origin_requests(editor):
    assert editor.get("/").status_code == 200
    assert editor.get("/mirror.jpg").headers["content-type"] == "image/jpeg"
    assert editor.post("/api/open", content=b"invalid").status_code == 422
    for edits in ({"crop": [1, 1, 0, 0]}, {"basic": {"temperature": -100}},
                  {"rotation": 42}, {"mixer": [[0, 0]] * 8}, {"path": "/etc/passwd"}):
        assert editor.post("/api/export", headers={"x-edit": json.dumps({"edits": edits})},
                           content=jpeg()).status_code == 422
    assert editor.post("/api/open", content=jpeg(), headers={"origin": "https://example.net"}).status_code == 403
    assert editor.get("/", headers={"host": "example.net"}).status_code == 403


def test_private_editor_requires_session_password(monkeypatch):
    import secrets

    monkeypatch.setattr(secrets, "token_hex", lambda n: "012345abcdef")
    url = "http://100.80.90.10:8765"
    app = create_app(Path("digikam-render"), 8765, tablet="100.80.90.10")
    with TestClient(app, base_url=url) as device:
        device.headers.update({"origin":url,"content-type":"application/octet-stream"})
        for path in ("/", "/editor.js", "/mirror.jpg"):
            challenge = device.get(path)
            assert challenge.status_code == 401
            assert challenge.headers["www-authenticate"].startswith("Basic ")
        assert device.post("/api/open",content=jpeg()).status_code == 401
        assert device.get("/",auth=("ipad","wrong")).status_code == 401
        device.auth = ("ipad", "012345abcdef")
        assert device.get("/").status_code == 200
        assert device.get("/editor.js").status_code == 200
        assert device.post("/api/open",content=jpeg()).headers["x-kind"] == "JPEG"
        assert device.post("/api/open",content=jpeg(),headers={"origin": URL}).status_code == 403
        assert device.get("/",headers={"host":"other.example"}).status_code == 403


def test_ipad_mode_requires_a_connected_private_address(monkeypatch):
    from digikam_mcp.editor import tablet_ip
    import subprocess

    def status(state, ips):
        reply = json.dumps({"BackendState":state,"TailscaleIPs":ips})
        monkeypatch.setattr(subprocess, "run", lambda *a,**kw: subprocess.CompletedProcess(a,0,reply))

    for ip in ("0.0.0.0", "192.168.1.2", "8.8.8.8", "::1"):
        with pytest.raises(ValueError):
            create_app(Path("digikam-render"), 8765, tablet=ip)
    status("Running", ["192.168.1.4", "fd7a:115c:a1e0::1", "100.80.90.10"])
    assert tablet_ip() == "100.80.90.10"
    status("Stopped", ["100.80.90.10"])
    with pytest.raises(ValueError):
        tablet_ip()
