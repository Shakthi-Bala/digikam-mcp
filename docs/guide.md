# Working with digiKam MCP

[Back to the gallery and setup](../README.md) · [Photo recipes](images/README.md) · [Ten-photo demo](#ten-photo-demo)

## Compatibility

This preview targets the Ubuntu package of digiKam **7.5.0** with Qt 5 and Python 3.10. The helper links to a private, version-specific library. AppImages, Flatpak, Windows, macOS and other digiKam versions need their own builds and verification.

Use 8-bit sRGB JPEG or PNG sources. Qt decodes, applies orientation and writes 8-bit PNG. digiKam handles adjustments and resizing. Allow space for full-size copies and separate exports. RAW development, profile conversion, metadata round trips and importing edits into the desktop catalog are outside this workflow.

## Build and test

Run the [installation commands](../README.md#install-the-server) from a terminal. Keep the binary alongside the checkout. To verify your build, activate the virtual environment and run the integration suite.

```bash
source .venv/bin/activate
python -m pip install pytest
python -m pytest -q
```

The script downloads and checks the Ubuntu source archive, extracts the matching headers in temporary storage and builds `digikam-render` in the current directory. For an existing source tree run `bash native/build.sh /absolute/path/to/digikam-7.5.0/core`. Keep the binary alongside the checkout. The tests start real MCP subprocesses, run the helper, reopen a saved batch and check the packaged SQLite schema.

## Collection settings

```bash
export DIGIKAM_COLLECTION="/absolute/path/to/Pictures"
export DIGIKAM_WORKSPACE="/absolute/path/to/PhotoJobs"
export DIGIKAM_RENDER="$PWD/digikam-render"
```

Use separate, trusted directories for photos and jobs. By default every subdirectory is an album. The root ID for browsing is `.`. Photo IDs are relative, such as `Trip/snow.jpg`. Select photos through the client by ID. The server runs over local stdio. The client can send previews and metadata to the model you choose.

For indexed physical albums, point the collection at the mounted collection folder and supply both optional variables. Identify the matching ID with `sqlite3 -readonly /path/to/digikam4.db 'SELECT id,label,specificPath FROM AlbumRoots'` if you have the SQLite CLI.

```bash
export DIGIKAM_DB="/absolute/path/to/digikam4.db"
export DIGIKAM_ROOT_ID=1
```

The adapter opens SQLite read-only and lists visible indexed stills for that root. MySQL, virtual albums, desktop selection and in-app history are outside this build. Reading a live library requires filesystem access from the server process. Use a dedicated workspace per collection.

## Tool reference

### Find photos

Use `list_albums` and `list_photos` to find IDs. Use `contains` for filename matches and `offset` and `limit` for pages. Inspect EXIF, sampled brightness, clipping and local edits with `get_photo_info`. `group_lighting` selects the median brightness example in each brightness and red/blue group. Subject colors can influence grouping.

### Compare edits

Use `render_preview` or `compare_versions` to see the original followed by the candidate. For example, pass `{"photo_id":"Trip/snow.jpg","settings":{"exposure":0.25,"contrast":0.97}}` to the comparison tool. Preview edge accepts 64–1600 pixels.

### Save and resume

Call `apply_adjustments` with the chosen settings or `process_batch` with a prompt and an array of edits. A batch accepts 1–500 unique photo IDs. A small limit such as 4 bounds work per call. Read `get_job_status` with a job ID for details or omit it to find interrupted jobs. `resume_batch` processes pending photos and retries failures. A changed source requires restoring the planned file or starting a new edit.

### Export copies

Call `export_photos` with the job ID to collect PNGs in `WORKSPACE/<job_id>/exports`. Supply `photos` for a completed subset. Each job has a plan.json with settings, reasons, hashes and paths. Repeat an edit by submitting its photo ID and settings again. Restore a previous look by rerunning its recipe against the original. Empty settings render the original look. Remove unwanted job directories locally after copying out any exports you want to keep.

### Example batch

Pass this object to `process_batch` to render the first photo and save the second for later.

```json
{
  "prompt": "Open the shadows and keep the snow white",
  "edits": [
    {"photo_id": "Trip/snow.jpg", "settings": {"brightness": 0.04}, "reason": "Lift shadow detail"},
    {"photo_id": "Trip/lake.png", "settings": {"blue": 0.96}, "reason": "Reduce blue cast"}
  ],
  "limit": 1
}
```

### Adjustment ranges

| Setting | Range | Default |
| --- | --- | --- |
| exposure (EV) | −3 to 3 | 0 |
| temperature (K) | 2500 to 10000 | 6500 |
| saturation | 0 to 2 | 1 |
| brightness | −0.5 to 0.5 | 0 |
| contrast | 0.5 to 2 | 1 |
| red, green, blue | 0.5 to 1.5 each | 1 |

## Ten-photo demo

Use one physical album called Day with ten varied photos and a fresh review folder outside the collection. Activate the virtual environment and set the variables above. The example is a deterministic MCP client. The assistant supplies the recipes after inspecting previews.

```bash
python examples/demo.py Day /tmp/album-review
```

Inspect the saved originals and statistics. Have the assistant fill each settings object and reason in proposal.json. Compare the first pass, then copy the plan and revise any settings that need another pass.

```bash
python examples/demo.py Day /tmp/album-review --plan /tmp/album-review/proposal.json
cp /tmp/album-review/proposal.json /tmp/album-review/approved.json
```

After revising approved.json, run the export and open the resulting review.html locally.

```bash
python examples/demo.py Day /tmp/album-review --plan /tmp/album-review/approved.json --export
python examples/review.py /tmp/album-review
```

The example records elapsed time including comparisons, rendering and export. To measure hands-on savings, time active editing of the same ten originals manually and with the assistant, including review and revisions. Supply both measurements in seconds to review.py with `--manual` and `--assisted`. See [the trial notes](../examples/TRIAL.md) for the sample run.
