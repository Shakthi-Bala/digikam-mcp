"""Exercise the installed server with a ten-photo album and a saved prompt."""
import argparse
import asyncio
import base64
import json
import os
from pathlib import Path
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def run(args):
    start = perf_counter()
    args.review.mkdir(parents=True, exist_ok=True)
    params = StdioServerParameters(command="digikam-mcp", env=dict(os.environ))
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()

        async def call(tool, **values):
            response = await client.call_tool(tool, values)
            if response.isError:
                raise RuntimeError(response.content[0].text)
            return response.structuredContent or response.content

        selection = await call("list_photos", album=args.album)
        if selection["total"] != 10:
            raise ValueError("Select one album containing exactly ten JPEG or PNG files")
        photos = selection["photos"]
        groups = await call("group_lighting", album=args.album)
        print(json.dumps(groups, indent=2))
        if not args.plan:
            edits = []
            for i, photo in enumerate(photos):
                info = await call("get_photo_info", photo_id=photo)
                print(i, photo, info["luma"], info["mean_rgb"], info["highlights"])
                preview = await call("render_preview", photo_id=photo, edge=args.edge)
                (args.review / f"{i}-original.png").write_bytes(base64.b64decode(preview[0].data))
                edits.append(dict(photo_id=photo, settings={}, reason=""))
            plan = dict(prompt="Lift dim subjects, preserve dark backgrounds and sunset warmth, "
                               "keep whites natural and avoid clipping.", edits=edits)
            with (args.review / "proposal.json").open("x") as out:
                json.dump(plan, out, indent=2)
            return

        plan = json.loads(args.plan.read_text())
        if sorted(edit["photo_id"] for edit in plan["edits"]) != photos:
            raise ValueError("Choose one edit per photo in the album")
        for i, edit in enumerate(plan["edits"]):
            pair = await call("compare_versions", photo_id=edit["photo_id"],
                              settings=edit["settings"], edge=args.edge)
            for label, block in zip(("before", "after"), pair, strict=True):
                (args.review / f"{i}-{label}.png").write_bytes(base64.b64decode(block.data))
        if args.export:
            job = await call("process_batch", **plan, limit=4)
            print("Job", job["job_id"], flush=True)
            while job["pending"]:
                job = await call("resume_batch", job_id=job["job_id"], limit=4)
            if job["failed"]:
                raise RuntimeError(job)
            exports = await call("export_photos", job_id=job["job_id"])
            record = dict(job=job, **exports, elapsed_seconds=round(perf_counter() - start, 2))
            (args.review / f'{job["job_id"]}.json').write_text(json.dumps(record, indent=2))
            print(len(exports["exports"]), "exports in", record["elapsed_seconds"], "seconds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("album")
    parser.add_argument("review", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--edge", type=int, default=720)
    parser.add_argument("--export", action="store_true")
    asyncio.run(run(parser.parse_args()))
