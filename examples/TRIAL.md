# Ten photos under mixed light

> Lift dim subjects, preserve dark backgrounds and sunset warmth, keep whites natural and avoid clipping.

I used ten local sample photographs from Ubuntu backgrounds, account pictures and Matplotlib's sample data. The subjects included flowers, a landscape, a reflection at sunset, optical fibers, a bicycle marking, a book, a portrait, a surfer and tomatoes. The [first proposal](proposal.json) and [exported settings](approved.json) contain the per-photo choices. Use these plans for reference when editing your own ten-photo album. Each photo ID must match the local collection.

I checked all ten original previews and all ten proposed versions. I retained eight recipes after the first visual review. The book page looked too warm and the brightest part of the surfer's sky looked gray. I revisited both previews.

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

The MCP client requested 320-pixel comparisons and processed batches of four, four and two. The comparison and export command took 17.11 seconds. All ten PNGs matched source dimensions and recorded SHA-256 values. I verified all ten source hashes. Replaying the saved settings from a clean clone took 16.42 seconds and reproduced all ten export hashes.

The first-pass count reflects assistant review. User acceptance and active time savings require a timed human review and manual baseline. The review script accepts those measurements.

## Integration decision

The digiKam desktop plugin interface exposes the current selection through DInfoInterface::currentSelectedItems(). The standalone server selects physical albums and IDs from the filesystem or read-only SQLite. An assistant converts the prompt into numeric recipes and stores them in a plan. The renderer uses Qt for file I/O and invokes digiKam's DImg filters directly in a separate process. Tests check each adjustment independently, preview ordering, source fingerprints, restart recovery, export collisions and schema compatibility. The trial used folder mode.

The native integration depends on the versioned libdigikamcore.so.7.5.0 in Ubuntu Jammy. Inspect the matched source under core/libs/dimg/filters and core/libs/dplugins/iface when porting. The [KDE MCP request](https://bugs.kde.org/show_bug.cgi?id=524595) and [selection interface](https://fossies.org/dox/digiKam-9.1.0/classDigikam_1_1DInfoInterface.html) give background on collection access.
