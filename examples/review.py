"""Create a portable, offline before/after gallery from a demo run."""
import argparse
from base64 import b64encode
from html import escape
import json
from pathlib import Path


def report(folder, manual=None, assisted=None):
    def picture(index, label):
        data = (folder / f"{index}-{label}.png").read_bytes()
        return f'<img alt="{label}" src="data:image/png;base64,{b64encode(data).decode()}">'

    proposal = json.loads((folder / "proposal.json").read_text())
    first = {edit["photo_id"]: edit["settings"] for edit in proposal["edits"]}
    records = sorted(folder.glob("????????????????????????????????.json"),
                     key=lambda path: path.stat().st_mtime)
    record = json.loads(records[-1].read_text())
    job = record["job"]
    cards = []
    kept = 0
    for index, item in enumerate(job["items"]):
        photo = item["photo_id"]
        settings = item["settings"]
        initial = first[photo]
        changed = any(settings[key] != value for key, value in initial.items())
        defaults = dict(exposure=0, temperature=6500, saturation=1, brightness=0,
                        contrast=1, red=1, green=1, blue=1)
        final = {k: v for k, v in settings.items() if v != defaults[k]}
        changed |= any(key not in initial for key in final)
        kept += int(not changed)
        verdict = "Revised" if changed else "First pass"
        cards.append(f"""<section><h2>{escape(Path(photo).name)}</h2>
        <div><figure>{picture(index,'before')}<figcaption>Original</figcaption></figure>
        <figure>{picture(index,'after')}<figcaption>Export preview</figcaption></figure></div>
        <p><b>{verdict}</b> · {escape(item['reason'])}</p>
        <p>Proposed <code>{escape(json.dumps(initial))}</code><br>
        Final <code>{escape(json.dumps(final))}</code></p></section>""")
    timing = ""
    if manual is not None and assisted is not None:
        timing = f"<p>Hands-on time saved {manual - assisted:.1f} seconds per album.</p>"
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>digiKam MCP · Album review</title>
    <style>body{{margin:3em auto;padding:0 4%;max-width:990px;color:#202721;
    background:#faf9f5;font:17px/1.5 system-ui}} h1{{font:2.4em Georgia}}
    section{{border-top:1px solid #bbb;padding:1em 0 2em}}h2{{font-size:1.1em;overflow-wrap:anywhere}}
    div{{display:flex;gap:2%}}figure{{margin:0;width:49%}}img{{width:100%;vertical-align:middle}}
    figcaption{{font-size:90%;color:#42604c}}code{{overflow-wrap:anywhere}}</style>
    <h1>Album review</h1><blockquote>{escape(job['prompt'])}</blockquote>
    <p>{kept} of {len(cards)} initial recipes retained · {len(record['exports'])} exports ·
    {record['elapsed_seconds']} seconds for comparisons, rendering and export.</p>
    {timing}{''.join(cards)}</html>"""
    (folder / "review.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--manual", type=float, help="Manual editing hands-on seconds")
    parser.add_argument("--assisted", type=float, help="Assisted hands-on seconds")
    args = parser.parse_args()
    report(args.folder, args.manual, args.assisted)
