# Ten photos under mixed light

> Lift dim subjects, preserve dark backgrounds and sunset warmth, keep whites natural and avoid clipping.

The trial used ten photos from Ubuntu wallpapers, account pictures and Matplotlib sample data. Compare the [first proposal](proposal.json) with the [exported settings](approved.json) to see the two revisions. The book page looked too warm, and the surfer’s sky had turned gray.

| Photo | Final adjustment |
| --- | --- |
| Yellow flower | +0.45 EV, saturation 0.97 |
| White blossom | −0.12 EV, contrast 0.98 |
| Sunlit path | −0.14 EV, contrast 0.95 |
| Reflection | Brightness +0.045, contrast 1.02 |
| Optical fibers | Blue 1.04, green 1.03 |
| Bicycle | Contrast 0.96, saturation 0.95 |
| Book | Brightness +0.02 |
| Portrait | Brightness +0.025, contrast 0.96 |
| Surfer | Contrast 0.96, saturation 0.90 |
| Tomatoes | Contrast 1.04, saturation 1.02 |

The client requested 320-pixel previews and rendered the ten photos in groups of four, four and two. Comparison and export took 17.11 seconds. Replaying the settings from a clean clone took 16.42 seconds. All ten PNGs matched the original dimensions and the first run’s SHA-256 hashes. All source hashes stayed the same.

The assistant reviewed the previews. The timings cover processing and export only. To measure hands-on time, pass your own timings to [review.py](review.py) with `--manual` and `--assisted` in seconds.

## Test setup

The trial used folder mode on Ubuntu 22.04. The MCP client supplied a recipe for each photo. A separate process decoded each file with Qt and applied digiKam’s filters through `libdigikamcore.so.7.5.0`. See the [renderer](../native/render.cpp) and [integration tests](../tests/test_workflow.py).
