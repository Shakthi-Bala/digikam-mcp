# digiKam Studio

[Install the native helper](../README.md#install-the-server) on Ubuntu 22.04, then run these commands from the checkout.

```bash
.venv/bin/python -m pip install '.[web]'
./start-editor
```

The server listens on [127.0.0.1:8765](http://127.0.0.1:8765/). Run `./start-editor --port 0` to pick a free port. Use `--no-browser` to print the address without opening a tab. If you built the renderer elsewhere, pass `--renderer /absolute/path/to/digikam-render`. Stop the server with Ctrl+C.

![The local photo editor with a sunset open](editor.png)

## Make an edit

Drop files anywhere on the page or choose **Open photos**. Click a thumbnail to switch photos. Each photo has its own adjustments and undo history. Try the sample photos to explore the controls.

The photo and RGB histogram update as you drag a slider or a curve point. The browser draws a quick approximation during the drag. Release to see the precise local render. Undo reverses the whole drag in one step.

- In **Adjust**, **Auto** estimates a starting exposure and contrast from the current photo. Drag any slider or type an exact value. Double-click a slider to reset it.
- **Light** controls exposure, contrast, highlights, shadows, whites, blacks and brightness. Drag one of the five tone curve handles for a custom response.
- **Color** adjusts white balance, tint, vibrance, saturation and hue. In **Color mixer**, choose a swatch and change that color’s hue, saturation or lightness. Use **Channel balance** to adjust the red, green and blue channels individually.
- **Detail** controls sharpening, clarity and noise reduction. **Effects** adds grain or a light or dark vignette.
- **Crop** lets you move the frame and drag its corners. Pick a ratio to lock the shape. You can rotate in quarter turns and flip either axis. Rotating or flipping resets the crop box. Click **Done** to view the crop.
- **Presets** shows thumbnail previews. Save a custom look, or choose **Copy**, switch to the next photo and choose **Paste**. These operations leave each photo's framing intact.

Use **Compare** and drag the divider to compare both versions at the same crop. Hold **Original** to see the unedited colors. Zoom with the wheel or + and − buttons, drag to pan, and click **Fit** to recenter.

| Shortcut | Action |
| --- | --- |
| Ctrl+O | Open photos |
| Ctrl+Z / Ctrl+Shift+Z | Undo / redo |
| Space, held | Show original colors |
| C | Toggle comparison |
| F | Toggle full screen |
| Left / right arrow | Switch photos |

## Export a copy

Choose **Export**, enter a name and select JPEG or PNG. For JPEG, choose the quality. Leave the longest edge blank for the cropped photo’s full resolution. A smaller number downsizes the image without stretching it. **Download copy** uses the browser’s download location. Each export renders again from the original file.

The editor reads JPEG, PNG and camera files supported by the installed LibRaw build, including many DNG, NEF, CR2, CR3, ARW and RAF files. Support depends on the camera and compression mode. The file limit is 128 MiB and 65 megapixels.

LibRaw demosaics RAW files with camera white balance into an 8-bit sRGB working image. Temperature adjusts this developed image. The editor uses digiKam’s native filters for the basic adjustments and Pillow and NumPy for the additional controls. Previews use a reduced copy up to 1600 pixels on its longest edge. Check fine detail such as sharpening and grain in the full-size export. Exports are flattened 8-bit sRGB files. Keep the source for its sensor data and camera metadata.

## Where edits live

Photos travel between the browser and a temporary directory on this computer over the loopback connection. Each request cleans up its temporary files. The editor opens only the files you select and the four [sample photos](../digikam_mcp/web/credits.txt). It does not require a catalog, MCP connection or external service.

Save presets in the browser to reuse adjustments between sessions. Export before closing a photo or reloading the page. Per-photo history lasts for the current tab session.
