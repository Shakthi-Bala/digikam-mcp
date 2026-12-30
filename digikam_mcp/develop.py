import io
import tempfile
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
import rawpy
from PIL import Image, ImageCms, ImageFilter, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .studio import Settings, render

Amount = Annotated[int, Field(ge=-100, le=100)]
Strength = Annotated[int, Field(ge=0, le=100)]
Fraction = Annotated[float, Field(ge=0, le=1)]
MAX_PIXELS = 65_000_000
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))


class Adjustments(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    basic: Settings = Field(default_factory=Settings)
    highlights: Amount = 0
    shadows: Amount = 0
    whites: Amount = 0
    blacks: Amount = 0
    tint: Amount = 0
    vibrance: Amount = 0
    hue: Amount = 0
    clarity: Amount = 0
    sharpen: Strength = 0
    denoise: Strength = 0
    grain: Strength = 0
    vignette: Amount = 0
    mixer: list[list[Amount]] = Field(
        default_factory=lambda: [[0, 0, 0] for _ in range(8)], min_length=8, max_length=8
    )
    curve: list[Strength] = Field(default_factory=lambda: [0, 25, 50, 75, 100],
                                  min_length=5, max_length=5)
    rotation: Literal[0, 90, 180, 270] = 0
    mirror: bool = False
    crop: list[Fraction] = Field(default_factory=lambda: [0, 0, 1, 1],
                                 min_length=4, max_length=4)

    @model_validator(mode="after")
    def validate_crop(self):
        if any(len(band) != 3 for band in self.mixer):
            raise ValueError("Each color band needs hue, saturation and lightness")
        left, top, right, bottom = self.crop
        if right - left < 0.009 or bottom - top < 0.009:
            raise ValueError("Crop must cover at least 1% of each side")
        return self


register_heif_opener(thumbnails=False, depth_images=False)


def decode(path: Path):
    try:
        source = Image.open(path, formats=("JPEG", "PNG", "HEIF"))
    except UnidentifiedImageError:
        try:
            with rawpy.imread(str(path)) as raw:
                if raw.sizes.width * raw.sizes.height > MAX_PIXELS:
                    raise ValueError("Image exceeds 65 megapixels")
                rgb = raw.postprocess(use_camera_wb=True, output_color=rawpy.ColorSpace.sRGB,
                                      output_bps=8)
                return Image.fromarray(rgb), "RAW"
        except rawpy.LibRawError as exc:
            raise ValueError("Cannot decode this file. Try a JPEG, HEIC, PNG or supported camera RAW.") from exc

    with source:
        if source.width * source.height > MAX_PIXELS:
            raise ValueError("Image exceeds 65 megapixels")
        original = ImageOps.exif_transpose(source)
        profile = source.info.get("icc_profile")
        if profile:
            original = ImageCms.profileToProfile(original, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                                                 SRGB, outputMode="RGB")
        kind = {"HEIF": "HEIC", "PNG": "PNG"}.get(source.format, "JPEG")
        return original.convert("RGB"), kind


def geometry(image, edits):
    if edits.rotation:
        image = image.transpose({90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
                                 270: Image.Transpose.ROTATE_90}[edits.rotation])
    if edits.mirror:
        image = ImageOps.mirror(image)
    if edits.crop != [0, 0, 1, 1]:
        box = [round(f * side) for f, side in zip(edits.crop, image.size * 2)]
        if box[2] <= box[0] or box[3] <= box[1]:
            raise ValueError("Crop is too small")
        image = image.crop(box)
    return image


def tone(image, edits):
    x = np.arange(256, dtype=float) / 255
    value = np.interp(x, [0, .25, .5, .75, 1], edits.curve) / 100
    value += (edits.shadows * x * (1 - x)**3 + edits.highlights * (1 - x) * x**3) / 60
    value += (edits.blacks * (1 - x)**5 + edits.whites * x**5) / 550
    shift = edits.tint * x * (1 - x) / 300
    lut = np.stack([value + shift, value - shift, value + shift])
    return image.point(np.rint(255 * lut.clip(0, 1)).astype(int).ravel().tolist())


def color_mixer(image, edits):
    # Interpolate around the hue circle so adjacent bands blend across red.
    stops = [0, 21, 43, 85, 128, 170, 198, 226]
    bands = np.array(edits.mixer, dtype=np.float32).T / 100
    shift, saturation, light = [
        np.interp(np.arange(256), stops, band, period=256).astype(np.float32)
        for band in bands
    ]
    width, height = image.size
    for row in range(0, height, 256):
        box = (0, row, width, min(row + 256, height))
        pixels = np.array(image.crop(box).convert("HSV"))
        hue = pixels[:, :, 0].copy()
        sat = pixels[:, :, 1].astype(np.float32) / 255
        value = pixels[:, :, 2].astype(np.float32) / 255
        angle = hue + shift[hue] * (255 / 12) + edits.hue * 1.275
        pixels[:, :, 0] = np.rint(angle % 256).astype("uint8")
        value *= 1 + light[hue] * sat * .6
        sat *= (1 + edits.vibrance * (1 - sat) / 100) * (1 + saturation[hue])
        pixels[:, :, 1] = np.rint(sat.clip(0, 1) * 255).astype("uint8")
        pixels[:, :, 2] = np.rint(value.clip(0, 1) * 255).astype("uint8")
        image.paste(Image.frombytes("HSV", (width, pixels.shape[0]), pixels.tobytes()).convert("RGB"), box)


def finish(image, edits):
    image = tone(image, edits)
    if edits.hue or edits.vibrance or any(any(band) for band in edits.mixer):
        color_mixer(image, edits)

    if edits.denoise:
        image = Image.blend(image, image.filter(ImageFilter.SMOOTH_MORE), edits.denoise / 100)
    if edits.clarity:
        radius = max(image.size) / 80
        if edits.clarity > 0:
            image = image.filter(ImageFilter.UnsharpMask(radius, edits.clarity, 3))
        else:
            blurred = image.filter(ImageFilter.GaussianBlur(radius))
            image = Image.blend(image, blurred, -edits.clarity / 250)
    if edits.sharpen:
        image = image.filter(ImageFilter.UnsharpMask(1.3, edits.sharpen * 2, 3))

    if edits.vignette or edits.grain:
        width, height = image.size
        rng = np.random.default_rng(42)
        x = np.linspace(-1, 1, width, dtype=np.float32)**2
        for y in range(0, height, 256):
            box = (0, y, width, min(height, y + 256))
            pixels = np.asarray(image.crop(box), dtype=np.float32)
            if edits.vignette:
                rows = np.arange(y, box[3]) / height * 2 - 1
                distance = ((rows[:, None]**2 + x) / 2)**1.5
                pixels *= 1 - distance[:, :, None] * (edits.vignette / 100)
            if edits.grain:
                pixels += rng.normal(0, edits.grain / 4, (*pixels.shape[:2], 1))
            image.paste(Image.fromarray(pixels.clip(0, 255).astype("uint8")), box)
    return image


def develop(image, edits, renderer):
    image = geometry(image, edits)
    if edits.basic != Settings():
        with tempfile.TemporaryDirectory(prefix="digikam-edit-") as temp:
            src, dest = Path(temp) / "input.png", Path(temp) / "output.png"
            image.save(src, compress_level=1)
            render(renderer, src, dest, edits.basic)
            with Image.open(dest) as result:
                image = result.convert("RGB")
    return finish(image, edits)
