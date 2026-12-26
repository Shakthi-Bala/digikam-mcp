import asyncio
import base64
import io
import os
from pathlib import Path
import sqlite3
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from PIL import Image

from digikam_mcp.catalog import Catalog
from digikam_mcp.studio import Edit, Settings, Studio, digest


@pytest.fixture
def studio(tmp_path):
    root = tmp_path / "photos"
    album = root / "Trip"
    album.mkdir(parents=True)
    for index in range(10):
        image = Image.new("RGB", (160, 100), (30 + index * 20, 45 + index * 15, 80))
        image.save(album / f"{index}.jpg")
    return Studio(Catalog(root), tmp_path / "work",
                  Path(os.environ.get("DIGIKAM_RENDER", "./digikam-render")))


async def workflow(studio):
    def client():
        return stdio_client(StdioServerParameters(
            command=sys.executable, args=["-m", "digikam_mcp.server"],
            env={**os.environ, "DIGIKAM_COLLECTION": str(studio.catalog.root),
                 "DIGIKAM_WORKSPACE": str(studio.workspace),
                 "DIGIKAM_RENDER": str(studio.renderer), "DIGIKAM_DB": "",
                 "DIGIKAM_ROOT_ID": ""}))

    async def call(name, **kwargs):
        response = await session.call_tool(name, kwargs)
        assert not response.isError, response.content
        return response.structuredContent or response.content

    async with client() as streams, ClientSession(*streams) as session:
        await session.initialize()
        assert len((await session.list_tools()).tools) == 11
        assert (await call("list_albums"))["albums"] == [".", "Trip"]
        photos = (await call("list_photos", album="Trip"))["photos"]
        assert len(photos) == 10
        assert (await call("list_photos", album="Trip", contains="4"))["photos"] == [photos[4]]
        hashes = [digest(studio.catalog.source(p)) for p in photos]
        assert len((await call("group_lighting", album="Trip"))["groups"]) >= 3
        first = photos[0]
        assert (await call("get_photo_info", photo_id=first))["width"] == 160
        for bad in ({"photo_id": "../outside.jpg"}, {"photo_id": first, "settings": {"red": 5}},
                    {"photo_id": first, "settings": {"typo": 1}}):
            assert (await session.call_tool("apply_adjustments", bad)).isError
        recipe = {"exposure": 0.5, "contrast": 1.1}
        original = await call("render_preview", photo_id=first, edge=80)
        before, after = await call("compare_versions", photo_id=first, edge=80, settings=recipe)
        assert original[0].data == before.data != after.data
        assert Image.open(io.BytesIO(base64.b64decode(after.data))).size == (80, 50)
        single = await call("apply_adjustments", photo_id=first, settings=recipe)
        assert single["done"] == 1
        assert (await call("get_photo_info", photo_id=first))["edits"][0]["job_id"] == single["job_id"]
        edits = [{"photo_id": p, "settings": {"exposure": 0.5 - i / 10, "contrast": 1.1}}
                 for i, p in enumerate(photos)]
        plan = await call("process_batch", edits=edits, limit=2)
        assert plan["pending"] == 8
        job_id = plan["job_id"]
        assert plan["items"][0]["output_sha256"] == single["items"][0]["output_sha256"]
        assert (await session.call_tool("export_photos", {"job_id": job_id})).isError

    async with client() as streams, ClientSession(*streams) as session:
        await session.initialize()
        assert (await call("get_job_status"))["jobs"][0]["job_id"] == job_id
        assert (await call("get_job_status", job_id=job_id))["done"] == 2
        source = studio.catalog.source(photos[3])
        saved = source.read_bytes()
        source.write_bytes(b"changed")
        partial = await call("resume_batch", job_id=job_id)
        assert partial["failed"] == 1 and partial["done"] == 9
        source.write_bytes(saved)
        final = await call("resume_batch", job_id=job_id)
        assert final["remaining"] == 0
        assert final["items"][:2] == plan["items"][:2]
        copies = (await call("export_photos", job_id=job_id))["exports"]
        assert len(copies) == 10
        for item in final["items"]:
            target = Path(copies[item["photo_id"]])
            assert digest(target) == item["output_sha256"]
            assert Image.open(target).size == (160, 100)
        assert hashes == [digest(studio.catalog.source(p)) for p in photos]
        assert (await call("export_photos", job_id=job_id))["exports"] == copies
        Path(copies[first]).write_bytes(b"external edit")
        assert (await session.call_tool("export_photos", {"job_id": job_id})).isError


def test_stdio(studio):
    asyncio.run(workflow(studio))


def test_album_scope(studio, tmp_path):
    db = tmp_path / "digikam4.db"
    with sqlite3.connect(db) as conn:
        conn.executescript("""
        CREATE TABLE Albums (id, albumRoot, relativePath);
        CREATE TABLE Images (album, name, status, category);
        INSERT INTO Albums VALUES (1, 7, '/Trip'), (2, 8, '/Private');
        INSERT INTO Images VALUES (1,'0.jpg',1,1),(1,'1.jpg',3,1),(1,'2.jpg',1,2);
        """)
    before = digest(db)
    catalog = Catalog(studio.catalog.root, db, 7)
    assert catalog.albums() == ["Trip"]
    assert catalog.photos("Trip") == ["Trip/0.jpg"]
    with pytest.raises(ValueError):
        catalog.source("Trip/1.jpg")
    assert digest(db) == before
    (catalog.root / "escape").symlink_to(tmp_path)
    with pytest.raises(ValueError):
        catalog.photos("escape")
    with pytest.raises(ValueError):
        studio.load("../escape")


def test_filters(studio):
    photo = "Trip/3.jpg"
    neutral = studio.preview(photo, Settings(), 160)
    for key, value in dict(exposure=0.4, temperature=4800, saturation=0.4, brightness=0.1,
                           contrast=1.2, red=1.1, green=1.1, blue=1.1).items():
        assert studio.preview(photo, Settings(**{key: value}), 160) != neutral, key
    with pytest.raises(ValueError):
        studio.create([Edit(photo_id=photo, settings=Settings())] * 2, "")
    (studio.catalog.root / "Trip/broken.png").write_bytes(b"invalid")
    assert "Trip/broken.png" in studio.catalog.groups("Trip")["errors"]
    broken = studio.create([Edit(photo_id="Trip/broken.png", settings=Settings())], "")
    assert studio.process(broken["job_id"], 1)["failed"] == 1


def test_failed_input_does_not_block_queue(studio):
    broken = studio.catalog.root / "Trip/broken.jpg"
    broken.write_bytes(b"broken")
    edits = [Edit(photo_id=name, settings=Settings())
             for name in ("Trip/broken.jpg", "Trip/0.jpg")]
    job = studio.create(edits, "Resume past failed inputs")
    assert studio.process(job["job_id"], 1)["failed"] == 1
    status = studio.process(job["job_id"], 1)
    assert status["done"] == 1 and status["failed"] == 1
    assert status["items"][1]["output"].endswith("0002.png")
