"""Read from an empty database initialized with digiKam's shipped SQLite DDL."""
import os
from pathlib import Path
import sqlite3
from xml.etree import ElementTree

import pytest

from digikam_mcp.catalog import Catalog


def test_digikam_tables(tmp_path):
    config = Path(os.getenv("DIGIKAM_SCHEMA", "/usr/share/digikam/database/dbconfig.xml"))
    if not config.is_file():
        pytest.skip("Install digikam-data to exercise the distribution schema")
    tables = {"AlbumRoots", "Albums", "Images"}
    database = tmp_path / "digikam4.db"
    with sqlite3.connect(database) as db:
        for node in ElementTree.parse(config).iter("statement"):
            sql = (node.text or "").strip()
            if sql.startswith("CREATE TABLE ") and "INTEGER PRIMARY KEY" in sql:
                name = sql.split()[2]
                if name in tables:
                    db.execute(sql)
                    tables.remove(name)
        assert not tables
        db.execute("INSERT INTO AlbumRoots(id,status,type) VALUES(5,0,1)")
        db.execute("INSERT INTO Albums(id,albumRoot,relativePath) VALUES(9,5,'/')")
        db.execute("INSERT INTO Images(album,name,status,category) VALUES(9,'demo.jpg',1,1)")
    root = tmp_path / "album"
    root.mkdir()
    (root / "demo.jpg").touch()
    catalog = Catalog(root, database, 5)
    assert catalog.albums() == ["."]
    assert catalog.photos(".") == ["demo.jpg"]
    assert catalog.source("demo.jpg") == root / "demo.jpg"
