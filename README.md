<h1 align="center">digiKam MCP</h1>

<p align="center"><strong>Give a whole album the look you have in mind.</strong><br>
Describe the light and color you want in Claude or Codex. Preview the edits, then let digiKam render full-size copies.</p>

<p align="center"><a href="#local-photo-editor"><strong>Photo editor</strong></a> &nbsp; · &nbsp; <a href="#get-started"><strong>Get started</strong></a> &nbsp; · &nbsp; <a href="#before-and-after">Before and after</a> &nbsp; · &nbsp; <a href="#connect-your-assistant">Connect your assistant</a> &nbsp; · &nbsp; <a href="examples/TRIAL.md">Ten-photo trial</a></p>

![A sunset reflected in a lake. The original on the left has muted teal tones. The edit on the right brings out blue and violet around the orange horizon.](docs/images/blue-hour.jpg)

> “Bring out the blues in the sky and water. Keep that last strip of orange on the horizon.”

Your MCP client sends the assistant a preview. The assistant suggests exposure and color settings, and digiKam renders the full-size PNG on your computer. Each edit starts from the original and writes a new file.

**Preview release** · Ubuntu 22.04 x86-64 · digiKam 7.5.0 · JPEG and PNG · Camera RAW in the [local editor](#local-photo-editor)

## Before and after

### More light on the petals

![A yellow flower against blue foliage. The original is dark orange in the center. The brighter edit reveals the inner petals and the insect on the left.](docs/images/petals.jpg)

**Exposure +0.57 EV** · Saturation 0.94

A little extra exposure reveals the folds in the petals. Dialing back saturation keeps the yellows from overwhelming the blue background.

### A warmer golden hour

![A path through a field at sunset. The original is pale near the sun. The edited version has a deeper amber sky and more contrast in the grass.](docs/images/golden-hour.jpg)

**Temperature 7700 K** · Exposure −0.28 EV · Contrast 1.10 · Saturation 1.18

Lowering the exposure tones down the bright sky. A warmer white balance brings the late sunlight back into the grass.

[See all three recipes and photo credits](docs/images/README.md)

## One prompt for a whole album

> Open the Trip album and group the photos by lighting. Pick one photo from each group. Warm up the sunsets, lift dim subjects and keep whites natural. Show me each original beside your suggested edit, then wait for my feedback.

If the sky looks right but the water looks too warm, ask for a cooler version of that shot. Once you like the previews, ask the assistant to export the album. You can resume a batch after a disconnect or reuse a saved edit on another photo.

In the [ten-photo trial](examples/TRIAL.md), two shots needed a second pass. A clean install reproduced all ten PNGs byte for byte. [Run the demo](docs/guide.md#ten-photo-demo)

## Local photo editor

Drop a RAW, HEIC, JPEG or PNG into **digiKam Studio**. Drag any of the **44 sliders** or move a point on the tone curve. The browser updates the photo and RGB histogram as you move. Release for the precise digiKam preview. One **Undo** reverses the entire drag.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/editor.png">
  <source type="image/webp" srcset="docs/images/live-preview.webp">
  <img src="docs/editor.png" alt="Dragging Exposure brightens and darkens the lake and sky as the RGB histogram moves. Holding Space shows the original sunset.">
</picture>

Try it on the sunset above. Raise **Exposure** until the reflection brightens, then pull it back until you can see the clouds again. Hold **Space** to check the original, or choose **Compare** and drag the divider. **Export** saves a separate JPEG or PNG at full size or a size you choose.

Once you’ve [built the helper](#install-the-server), run these commands from the repository root.

```bash
.venv/bin/python -m pip install '.[web]'
./start-editor
```

The editor opens at [127.0.0.1:8765](http://127.0.0.1:8765/). It runs on your computer without an MCP client, account or collection database. [Editing controls, RAW support and shortcuts](docs/editor.md)

[Edit photos on an iPad](#edit-photos-on-an-ipad)

## Get started

The tested build uses **Ubuntu 22.04 x86-64**, the Ubuntu **digiKam 7.5.0** package, Qt 5 and Python 3.10. For the MCP tools, start with a folder of 8-bit sRGB JPEG or PNG photos. The helper depends on a version-specific digiKam library. [Check compatibility](docs/guide.md#compatibility)

### Install the server

```bash
git clone https://github.com/Shakthi-Bala/digikam-mcp.git
cd digikam-mcp
sudo apt-get update
sudo apt-get install --no-install-recommends digikam qtbase5-dev g++ pkg-config curl xz-utils python3-venv
bash native/ubuntu.sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

The build script verifies the Ubuntu source archive and compiles the local renderer. [Build options and integration tests](docs/guide.md#build-and-test)

## Connect your assistant

Pick a photo folder and a separate workspace for edits. Replace the paths in **one** of the examples below with absolute paths on the machine running digiKam. Run `pwd` in the checkout to find the installation path.

| Variable | What goes here |
| --- | --- |
| `DIGIKAM_COLLECTION` | Your photo folder. Each subfolder appears as an album. |
| `DIGIKAM_WORKSPACE` | A folder outside the collection for saved settings and PNG copies. |
| `DIGIKAM_RENDER` | The full path to the `digikam-render` binary you built. |

<details>
<summary><strong>Codex</strong> · Open the TOML configuration</summary>

Add this to `~/.codex/config.toml`.

```toml
[mcp_servers.digikam]
command = "/opt/digikam-mcp/.venv/bin/digikam-mcp"
[mcp_servers.digikam.env]
DIGIKAM_COLLECTION = "/data/Pictures"
DIGIKAM_WORKSPACE = "/data/PhotoJobs"
DIGIKAM_RENDER = "/opt/digikam-mcp/digikam-render"
```

</details>

<details>
<summary><strong>Claude</strong> · Open the JSON configuration</summary>

For a Claude client that can run a local command on the same Linux host, merge this entry into its MCP configuration.

```json
{
  "mcpServers": {
    "digikam": {
      "command": "/opt/digikam-mcp/.venv/bin/digikam-mcp",
      "env": {
        "DIGIKAM_COLLECTION": "/data/Pictures",
        "DIGIKAM_WORKSPACE": "/data/PhotoJobs",
        "DIGIKAM_RENDER": "/opt/digikam-mcp/digikam-render"
      }
    }
  }
}
```

</details>

Already use digiKam’s SQLite catalog? Add the database path and collection ID to the same environment to browse indexed physical albums. [Set up read-only catalog access](docs/guide.md#collection-settings)

### Try your first edit

Restart your client and paste this prompt into a chat that can display images.

> List my albums. Pick a dim photo from the first album that has pictures. Show me the original and a preview with exposure raised by 0.3 EV. Wait for me to choose.

Once you like the preview, ask for a full-size copy and its export path. Look in `DIGIKAM_WORKSPACE/<job_id>/exports/` for the finished PNG. The job’s `plan.json` records how to reproduce it.

**Where photos go** · The server renders locally. Your MCP client can send previews and metadata to the model you use.

---

[All 11 tools and adjustment ranges](docs/guide.md#tool-reference) · [Batch example](docs/guide.md#example-batch) · [Photo credits and license](docs/images/README.md)

## Edit photos on an iPad

Use Safari to adjust photos by touch. Your computer processes the files, so keep it awake while you edit.

1. [Install the local photo editor](#local-photo-editor) on your computer. Connect both devices to the same private Tailscale network. [Get Tailscale for iPad](https://tailscale.com/docs/install/ios)
2. On your computer, run `./start-editor --ipad` from the project directory. Leave the terminal open.
3. In Safari, enter the full address printed in the terminal, including `http://` and the port. Sign in as **ipad** with the password printed alongside it.
4. Tap **Open photos** and choose an HEIC, JPEG or PNG from your library. For a supported camera RAW file, use Files.

### Correct a color cast

Open **Adjust → Color**. If the photo looks too yellow, drag **Temperature** left. If it looks too blue, drag right. Move **Tint** toward pink to counter a green cast. Watch the preview as you drag, then tap **Compare** and slide the divider to check the result against the original.

Tap **Export → JPEG → Download copy**. Open the copy in **Files → Downloads** and choose **Share → Save Image** to add it to Photos alongside the original.

Press **Ctrl+C** in the terminal to end the session. The next launch generates a fresh password. [Safari sign-in help](docs/editor.md#ipad) · [Supported formats and file limits](docs/editor.md#export-a-copy)
