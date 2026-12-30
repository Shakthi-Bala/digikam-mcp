# digiKam Studio

[Install the native helper](../README.md#install-the-server) on Ubuntu 22.04, then run these commands from the checkout.

```bash
.venv/bin/python -m pip install '.[web]'
./start-editor
```

The server listens on [127.0.0.1:8765](http://127.0.0.1:8765/). Run `./start-editor --port 0` to pick a free port. Use `--no-browser` to print the address without opening a tab. If you built the renderer elsewhere, pass `--renderer /absolute/path/to/digikam-render`. Stop the server with Ctrl+C.

![The local photo editor with a sunset open](editor.png)

## iPad

Your computer runs the editor and processes the photos. Keep it awake while you work in Safari.

1. Connect both devices to the same private Tailscale network. [Install Tailscale on the iPad](https://tailscale.com/docs/install/ios) and sign in with the account you use on your computer.
2. After installing the editor above, run `./start-editor --ipad` from the project directory on your computer. Leave the terminal open.
3. In Safari, enter the full address printed in the terminal, including `http://` and the port. Sign in as **ipad** with the password shown in the terminal. Each launch generates a new password.
4. Turn the iPad sideways and tap **Open photos**. Choose a photo from your library or use Files to select an original camera RAW.
5. Under **Adjust → Color**, drag **Temperature** left to cool a yellow cast or right to warm a blue cast. Drag **Tint** toward pink to correct a green cast. Try **Vibrance** at +10 if colors look muted. Tap **Compare** and slide the divider to judge the result.
6. Tap **Export**, choose **JPEG**, then tap **Download copy**. Open the downloaded file in **Files → Downloads** and choose **Share → Save Image** to add it to Photos. [Find downloads on iPad](https://support.apple.com/en-ca/102440)

Press Ctrl+C in the terminal to end the session. The default `./start-editor` command keeps the editor on the computer. If Safari remembers an old password, start a fresh session with `./start-editor --ipad --port 0` and open the new address.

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

The editor reads JPEG, HEIC/HEIF, PNG and camera files supported by the installed LibRaw build, including many DNG, NEF, CR2, CR3, ARW and RAF files. Support depends on the camera and compression mode. The file limit is 128 MiB and 65 megapixels.

LibRaw demosaics RAW files with camera white balance into an 8-bit sRGB working image. Temperature adjusts this developed image. The editor uses digiKam’s native filters for the basic adjustments and Pillow and NumPy for the additional controls. Previews use a reduced copy up to 1600 pixels on its longest edge. Check fine detail such as sharpening and grain in the full-size export. Exports are flattened 8-bit sRGB files. Keep the source for its sensor data and camera metadata.

## Where edits live

The editor processes selected files in a temporary directory on the host computer. Desktop sessions use the loopback connection. In iPad mode, the browser sends the selected photos to the computer over Tailscale. Each request cleans up its temporary files. The editor opens only the files you select and the four [sample photos](../digikam_mcp/web/credits.txt). Desktop editing works offline without a catalog or MCP client.

Save presets in the browser to reuse adjustments between sessions. Export before closing a photo or reloading the page. Per-photo history lasts for the current tab session.
