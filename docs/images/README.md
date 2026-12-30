# Photo credits and settings

These three comparisons use photographs from the [Ubuntu wallpapers collection](https://launchpad.net/ubuntu-wallpapers). The original photographs and the comparison layouts here are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The Ubuntu package lists the authors and license in its copyright file.

Each pair shows the same source at the same scale. The left side uses the default settings. The right side uses the digiKam settings below. The layouts include labels, a divider and a crop for the sunset. These recipes illustrate three distinct looks using photos from the [ten-photo trial](../../examples/TRIAL.md).

## [Blue hour](blue-hour.jpg)

*Mirror* by Uday Nakade

**Reproduce with** `compare_versions`

```json
{
  "photo_id": "Day/Mirror_by_Uday_Nakade.jpg",
  "settings": {
    "temperature": 5000,
    "red": 1.17,
    "green": 0.88,
    "blue": 1.12,
    "saturation": 1.15,
    "brightness": 0.04
  },
  "edge": 1600
}
```
The [live preview recording](live-preview.webp) uses *Mirror* from the same collection. It shows an exposure adjustment ending at +0.45 EV and a comparison with the original.

## [Petal detail](petals.jpg)

*Blue flower* by Elena Stravoravdi

**Reproduce with** `compare_versions`

```json
{
  "photo_id": "Day/Blue_flower_by_Elena_Stravoravdi.jpg",
  "settings": {
    "exposure": 0.57,
    "saturation": 0.94
  },
  "edge": 720
}
```

## [Golden hour](golden-hour.jpg)

*DSC2943* by kcpru

**Reproduce with** `compare_versions`

```json
{
  "photo_id": "Day/DSC2943_by_kcpru.jpg",
  "settings": {
    "temperature": 7700,
    "contrast": 1.1,
    "saturation": 1.18,
    "exposure": -0.28
  },
  "edge": 720
}
```
