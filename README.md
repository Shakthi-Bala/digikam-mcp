<h1 align="center">digiKam MCP</h1>

<p align="center"><strong>Give a whole album the look you have in mind.</strong><br>
Describe the light and color you want in Claude or Codex. Preview the edits, then let digiKam render full-size copies.</p>

<p align="center"><a href="#get-started"><strong>Get started</strong></a> &nbsp; · &nbsp; <a href="#before-and-after">Before and after</a> &nbsp; · &nbsp; <a href="#connect-your-assistant">Connect your assistant</a> &nbsp; · &nbsp; <a href="examples/TRIAL.md">Ten-photo trial</a></p>

![A sunset reflected in a lake. The original on the left has muted teal tones. The edit on the right brings out blue and violet around the orange horizon.](docs/images/blue-hour.jpg)

> “Bring out the blues in the sky and water. Keep that last strip of orange on the horizon.”

**digiKam MCP** connects your photo collection to an AI assistant through the Model Context Protocol. Your assistant inspects previews and suggests settings for each photo. digiKam applies the edits locally and saves a separate copy of each image. Your originals stay intact.

**Preview release** · Ubuntu 22.04 x86-64 · digiKam 7.5.0 · JPEG and PNG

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

1. **Review a few photos.** The assistant groups similar lighting and picks a representative from each group. You can ask to see any other shot.
2. **Fine-tune the look.** Try “Keep the sky, but make the reflection cooler.” Compare the new preview and ask the assistant to use the settings you like.
3. **Export the album.** Ask for full-size PNGs. Each job saves the prompt, per-photo settings and file hashes. You can resume an interrupted job or replay an earlier edit from the original.

In a ten-photo trial, the assistant kept **8 of 10** first-pass edits and revised two. A fresh installation reproduced all ten exported files byte for byte. [Read the trial notes](examples/TRIAL.md) · [Try the demo](docs/guide.md#ten-photo-demo)

## Get started

The tested build uses **Ubuntu 22.04 x86-64**, the Ubuntu **digiKam 7.5.0** package, Qt 5 and Python 3.10. Start with a folder of 8-bit sRGB JPEG or PNG photos. The helper depends on a version-specific digiKam library. [Check compatibility](docs/guide.md#compatibility)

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
