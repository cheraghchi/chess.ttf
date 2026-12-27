"""Inter-derived outlines for the single-file Chess font.

This module is used only during the build. Font rendering needs neither the
reference font nor Python after the glyph outlines are compiled.
"""

from functools import lru_cache
from pathlib import Path

import pathops
import uharfbuzz as hb
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont


_PROJECT = Path(__file__).resolve().parent
_FONT = _PROJECT / "reference" / "InterVariable-v4.1.ttf"
_LICENSE = _PROJECT / "OFL.txt"
_LICENSE_URL = "https://openfontlicense.org/open-font-license-official-text/"
_DESIGNER = "Mahdi Cheraghchi"
_STYLES = {
    "regular": (400, 14),
    "medium": (500, 14),
    "semibold": (600, 14),
    "bold": (700, 14),
    "display": (600, 32),
}


@lru_cache(maxsize=1)
def _source():
    return TTFont(_FONT), hb.Face(_FONT.read_bytes())


@lru_cache(maxsize=len(_STYLES))
def _font_style(weight):
    source, face = _source()
    wght, opsz = _STYLES[weight]
    coordinates = {"wght": wght, "opsz": opsz}
    shaper_font = hb.Font(face)
    shaper_font.set_variations(coordinates)
    return source.getGlyphSet(location=coordinates), shaper_font


@lru_cache(maxsize=600)
def _outline(weight, glyph_name):
    glyphs, _ = _font_style(weight)
    recording = DecomposingRecordingPen(glyphs)
    glyphs[glyph_name].draw(recording)
    return recording


def _shape(text, weight):
    _, font = _font_style(weight)
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer)
    return zip(buffer.glyph_infos, buffer.glyph_positions)


def write_text(path, text, x, baseline, size, weight="regular"):
    """Add shaped Inter outlines at a baseline, using destination-font units."""
    source, _ = _source()
    scale = size / source["head"].unitsPerEm
    pen = path.getPen()
    for glyph, pos in _shape(text, weight):
        glyph_name = source.getGlyphName(glyph.codepoint)
        transform = (scale, 0, 0, scale, x + pos.x_offset * scale,
                     baseline + pos.y_offset * scale)
        _outline(weight, glyph_name).replay(TransformPen(pen, transform))
        x += pos.x_advance * scale
        baseline += pos.y_advance * scale


def text_width(text, size, weight="regular"):
    """Measure the horizontal advance, with Inter's layout and kerning."""
    source, _ = _source()
    return (sum(pos.x_advance for _, pos in _shape(text, weight))
            * size / source["head"].unitsPerEm)


def ordinary_glyph(char):
    """Return a single regular Inter glyph and advance at the 1000-unit em."""
    source, _ = _source()
    glyph_name = source.getBestCmap().get(ord(char), ".notdef")
    glyphs, _ = _font_style("regular")
    scale = 1000 / source["head"].unitsPerEm
    path = pathops.Path()
    _outline("regular", glyph_name).replay(TransformPen(path.getPen(), (scale, 0, 0, scale, 0, 0)))
    return path, round(glyphs[glyph_name].width * scale)


def license_name_fields():
    """Embed the project license, authorship and upstream trademark in the TTF."""
    license_text = _LICENSE.read_text(encoding="utf-8")
    copyright_notices, _, _ = license_text.partition("\n\n")
    source, _ = _source()
    return {
        "copyright": copyright_notices,
        "trademark": source["name"].getDebugName(7),
        "designer": _DESIGNER,
        "licenseDescription": license_text,
        "licenseInfoURL": _LICENSE_URL,
    }
