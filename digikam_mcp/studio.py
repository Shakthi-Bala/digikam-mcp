import fcntl
import hashlib
import json
import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from .catalog import Catalog


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    exposure: float = Field(0, ge=-3, le=3, description="Exposure compensation in EV")
    temperature: float = Field(6500, ge=2500, le=10000, description="White balance in kelvin")
    saturation: float = Field(1, ge=0, le=2)
    brightness: float = Field(0, ge=-0.5, le=0.5)
    contrast: float = Field(1, ge=0.5, le=2)
    red: float = Field(1, ge=0.5, le=1.5)
    green: float = Field(1, ge=0.5, le=1.5)
    blue: float = Field(1, ge=0.5, le=1.5)


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    photo_id: str
    settings: Settings
    reason: str = ""


Plan = Annotated[list[Edit], Field(min_length=1, max_length=500)]


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


class Studio:
    def __init__(self, catalog: Catalog, workspace: Path, renderer: Path):
        self.catalog = catalog
        self.workspace = workspace.resolve()
        if self.workspace.is_relative_to(catalog.root) or catalog.root.is_relative_to(self.workspace):
            raise ValueError("Use separate collection and workspace directories")
        self.workspace.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.renderer = renderer.resolve(strict=True)
        if not self.renderer.is_file() or not os.access(self.renderer, os.X_OK):
            raise ValueError("Set DIGIKAM_RENDER to the executable helper")

    def render(self, source, target, settings, edge=0):
        args = [self.renderer, source, target, str(edge),
                *map(str, settings.model_dump().values())]
        result = subprocess.run(args, capture_output=True, timeout=180)
        if result.returncode or not target.is_file():
            raise ValueError(result.stderr.decode(errors="replace")[-500:] or
                             f"digiKam render failed ({result.returncode})")

    def preview(self, photo_id, settings, edge):
        source = self.catalog.source(photo_id)
        with tempfile.TemporaryDirectory(dir=self.workspace) as tmp:
            target = Path(tmp) / "preview.png"
            self.render(source, target, settings, edge)
            return target.read_bytes()

    def folder(self, job_id):
        if not re.fullmatch("[0-9a-f]{32}", job_id):
            raise ValueError("Invalid job ID")
        path = self.workspace / job_id
        if path.is_symlink() or not path.is_dir():
            raise ValueError("Unknown job")
        return path

    def save(self, job):
        folder = self.folder(job["job_id"])
        with tempfile.NamedTemporaryFile(dir=folder, mode="w", delete=False) as stream:
            json.dump(job, stream, indent=2)
        os.replace(stream.name, folder / "plan.json")

    def load(self, job_id):
        job = json.loads((self.folder(job_id) / "plan.json").read_text())
        if job["collection"] != str(self.catalog.root) or job["job_id"] != job_id:
            raise ValueError("Job belongs to another collection or directory")
        return job

    def create(self, edits, prompt):
        items = []
        seen = set()
        for edit in edits:
            if edit.photo_id in seen:
                raise ValueError("Duplicate photo ID")
            seen.add(edit.photo_id)
            source = self.catalog.source(edit.photo_id)
            items.append(dict(**edit.model_dump(), source_sha256=digest(source), status="pending"))
        job_id = uuid.uuid4().hex
        (self.workspace / job_id).mkdir(mode=0o700)
        job = dict(job_id=job_id, prompt=prompt, collection=str(self.catalog.root),
                   engine="digiKam 7.5.0", items=items)
        self.save(job)
        return job

    def status(self, job_id):
        job = self.load(job_id)
        counts = {state: sum(item["status"] == state for item in job["items"])
                  for state in ("pending", "done", "failed")}
        return dict(**job, **counts, remaining=counts["pending"] + counts["failed"])

    def process(self, job_id, limit):
        folder = self.folder(job_id)
        with (folder / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            job = self.load(job_id)
            # Snapshot the queue before updating statuses. Persistent failures
            # must not consume every small chunk while untouched photos wait.
            queue = [(index, item) for index, item in enumerate(job["items"], 1)
                     if item["status"] != "done"]
            queue.sort(key=lambda pair: pair[1]["status"] == "failed")
            for index, item in queue:
                target = folder / f"{index:04}.png"
                try:
                    source = self.catalog.source(item["photo_id"])
                    if digest(source) != item["source_sha256"]:
                        raise ValueError("Source changed since planning")
                    with tempfile.TemporaryDirectory(dir=folder) as tmp:
                        result = Path(tmp) / "result.png"
                        self.render(source, result, Settings(**item["settings"]))
                        if digest(source) != item["source_sha256"]:
                            raise ValueError("Source changed during rendering")
                        checksum = digest(result)
                        if target.exists():
                            if target.is_symlink() or digest(target) != checksum:
                                raise ValueError("Output conflict")
                        else:
                            os.link(result, target)
                    item.update(status="done", output=str(target), output_sha256=checksum)
                    item.pop("error", None)
                except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                    item.update(status="failed", error=str(exc))
                self.save(job)
                limit -= 1
                if limit == 0:
                    break
        return self.status(job_id)

    def export(self, job_id, photos):
        job = self.load(job_id)
        selected = set(photos) if photos is not None else {i["photo_id"] for i in job["items"]}
        ready = {i["photo_id"]: i for i in job["items"] if i["status"] == "done"}
        if not selected or not selected <= ready.keys():
            raise ValueError("Select completed photos from this job")
        folder = self.folder(job_id)
        exports = folder / "exports"
        exports.mkdir(exist_ok=True)
        if exports.is_symlink():
            raise ValueError("Invalid export folder")
        paths = {}
        for photo_id in sorted(selected):
            item = ready[photo_id]
            source = Path(item["output"])
            if source.parent != folder or source.is_symlink() or digest(source) != item["output_sha256"]:
                raise ValueError("Edited copy changed")
            target = exports / (source.stem + "-" + Path(photo_id).stem[:48] + ".png")
            with tempfile.TemporaryDirectory(dir=exports) as tmp:
                copy = Path(tmp) / "copy.png"
                copy.write_bytes(source.read_bytes())
                try:
                    os.link(copy, target)
                except FileExistsError:
                    if target.is_symlink() or digest(target) != item["output_sha256"]:
                        raise ValueError("Export conflict")
            paths[photo_id] = str(target)
        return dict(exports=paths)
