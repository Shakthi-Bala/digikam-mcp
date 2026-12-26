from contextlib import closing
from pathlib import Path
import sqlite3

from PIL import Image, ImageStat


class Catalog:
    def __init__(self, root: Path, database: Path | None = None, root_id: int | None = None):
        self.root = root.resolve(strict=True)
        if not self.root.is_dir() or (database is None) != (root_id is None):
            raise ValueError("Choose a directory and supply database and root ID together")
        self.database = database
        self.root_id = root_id

    def checked(self, name: str) -> Path:
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or str(path) != name:
            raise ValueError("Use a relative ID from the catalog")
        target = self.root / path
        if target.resolve() != target:
            raise ValueError("Symlinks are outside the catalog")
        return target

    def query(self, sql, *args):
        uri = self.database.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            return db.execute(sql, (self.root_id, *args)).fetchall()

    def albums(self):
        if self.database:
            rows = self.query("SELECT relativePath FROM Albums WHERE albumRoot=?")
            return sorted(name for (path,) in rows
                          if self.checked(name := path.lstrip("/") or ".").is_dir())
        return ["."] + sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")
                              if p.is_dir() and not p.is_symlink())

    def photos(self, album, contains=""):
        folder = self.checked(album)
        if self.database:
            rows = self.query(
                """SELECT Images.name FROM Images JOIN Albums ON Images.album=Albums.id
                   WHERE Albums.albumRoot=? AND Albums.relativePath=?
                   AND Images.status=1 AND Images.category=1""",
                "/" if album == "." else "/" + album,
            )
            paths = (folder / name for (name,) in rows if Path(name).name == name)
        else:
            paths = folder.iterdir()
        return sorted(str(p.relative_to(self.root)) for p in paths
                      if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
                      and contains.casefold() in p.name.casefold()
                      and p.is_file() and not p.is_symlink())

    def source(self, photo_id):
        path = self.checked(photo_id)
        if photo_id not in self.photos(str(Path(photo_id).parent), path.name):
            raise ValueError("Unknown photo ID")
        return path

    def inspect(self, photo_id):
        with Image.open(self.source(photo_id), formats=["JPEG", "PNG"]) as image:
            exif = image.getexif()
            metadata = {"width": image.width, "height": image.height,
                        "format": image.format, "camera": str(exif.get(272, "")),
                        "date": str(exif.get(306, "")), "orientation": exif.get(274, 1)}
            image.thumbnail((256, 256))
            sample = image.convert("RGB")
            histogram = sample.convert("L").histogram()
            count = sum(histogram)
            mean = round(sum(i * n for i, n in enumerate(histogram)) / count, 1)
            rgb = [round(v, 1) for v in ImageStat.Stat(sample).mean]
            return dict(photo_id=photo_id, **metadata, mean_rgb=rgb, luma=mean,
                        shadows=round(sum(histogram[:10]) / count, 4),
                        highlights=round(sum(histogram[246:]) / count, 4))

    def groups(self, album):
        groups = {}
        errors = {}
        for photo in self.photos(album):
            try:
                info = self.inspect(photo)
            except (ValueError, OSError, Image.DecompressionBombError) as exc:
                errors[photo] = str(exc)
                continue
            level = info["luma"]
            red, _, blue = info["mean_rgb"]
            light = "dark" if level < 85 else "bright" if level > 170 else "mid"
            cast = "warm" if red - blue > 24 else "cool" if blue - red > 24 else "neutral"
            groups.setdefault(f"{light}-{cast}", []).append((level, photo))
        result = {}
        for key, entries in groups.items():
            photos = [photo for _, photo in sorted(entries)]
            result[key] = dict(representative=photos[len(photos) // 2], photos=photos)
        return dict(groups=result, errors=errors)
