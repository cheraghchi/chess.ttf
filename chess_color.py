"""Standard COLR v0 board layers, with ordinary glyf outlines as fallback."""

from functools import cache

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.pens.ttGlyphPen import TTGlyphPen

from board_art import BOARD_X, BOARD_Y, CELL, make_color_piece, make_color_square
from board_geom import PIECES, SLOTS, name

PALETTE = (
    (242, 232, 210),   # Cream light square
    (139, 158, 116),   # Sage dark square
    (56, 69, 57),     # Light piece outline
    (255, 248, 233),  # Light piece fill
    (36, 47, 40),     # Dark piece outline
    (58, 74, 65),     # Dark piece fill
    (223, 153, 34),   # Last-move square outline
)
LAST_MOVE_ACCENT = len(PALETTE) - 1


def color_glyphs(glyphs, advances, add_glyph, advance, *, projections=()):
    """Add reusable pool of outline layers and return the COLR glyph map."""
    square_layer = "colr.square.source"
    add_glyph(square_layer, make_color_square(), 0)
    for piece in PIECES[1:]:
        outside, inside = make_color_piece(piece)
        add_glyph(f"colr.outside.{piece}", outside, 0)
        add_glyph(f"colr.inside.{piece}", inside, 0)

    def position(name_, component, x, y):
        pen = TTGlyphPen(glyphs)
        pen.addComponent(component, (1, 0, 0, 1, x, y))
        glyphs[name_] = pen.glyph()
        advances[name_] = 0

    layers = {}
    for index in range(SLOTS):
        file, rank = index % 8, index // 8
        x, y = BOARD_X + file * CELL - advance, BOARD_Y + rank * CELL
        square = f"colr.square{index:02}"
        position(square, square_layer, x, y)
        dark_square = int((file + rank) % 2 == 0)
        for piece in PIECES:
            colored = [(square, dark_square)]
            if piece != ".":
                border = f"colr.outside{index:02}.{piece}"
                fill = f"colr.inside{index:02}.{piece}"
                position(border, f"colr.outside.{piece}", x, y)
                position(fill, f"colr.inside.{piece}", x, y)
                border_color = 2 if piece.isupper() else 4
                colored += [(border, border_color), (fill, border_color + 1)]
            layers[name("tile", index, piece)] = colored
            layers[name("flip", SLOTS - 1 - index, piece)] = colored

    @cache
    def shifted_layer(layer, offset):
        if not offset:
            return layer
        direction = "left" if offset < 0 else "right"
        shifted = f"colr.{direction}{abs(offset)}.{layer.removeprefix('colr.')}"
        position(shifted, layer, offset, 0)
        return shifted

    for prefix, left_shift, right_shift in projections:
        for index in range(SLOTS):
            for piece in PIECES:
                white = layers[name("tile", index, piece)]
                black = layers[name("flip", index, piece)]
                left = [(shifted_layer(layer, left_shift), palette) for layer, palette in white]
                right = [(shifted_layer(layer, right_shift), palette) for layer, palette in black]
                layers[name(prefix, index, piece)] = left + right
    return layers


def setup_color(font, layers):
    colors = [tuple(channel / 255 for channel in rgb) + (1.0,) for rgb in PALETTE]
    font["CPAL"] = buildCPAL([colors])
    font["COLR"] = buildCOLR(layers, version=0, glyphMap=font.getReverseGlyphMap())
