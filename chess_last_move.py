# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Keep the last accepted move's squares as ordinary OpenType marks."""

from pathops import Path

from board_art import BOARD_X, BOARD_Y, CELL, HISTORY_ADVANCE
from board_geom import PIECES, SIDE, SLOTS, group, name, named_lookup, single_lookup
from chess_color import LAST_MOVE_ACCENT
from chess_paths import polygon
from chess_views import VIEWS


def fresh(square):
    return f"lastMoveFresh{square:02}"


def active(square):
    return f"lastMove{square:02}"


def _styled(style, square):
    return f"lastMove{style}{square:02}"


def _class(label, glyphs):
    return f"@{label} = {group(glyphs)};"


def _style_glyphs(style):
    return [_styled(style, square) for square in range(SLOTS)]


def game_definitions(castles):
    """Record both squares only in the existing legal-commit stages."""
    castle_trials = [castle.trial for castle in castles]
    return [
        _class("LastMoveFresh", [fresh(square) for square in range(SLOTS)]),
        _class("LastMoveActive", _style_glyphs("")),
        _class("LastMoveAccepted", ["@SANCommit", *castle_trials]),
        *named_lookup("lastMoveRemovePrevious", [
            "    sub @LastMoveActive' @LastMoveActive @LastMoveAccepted by NULL;",
            "    sub @LastMoveActive' @LastMoveAccepted by NULL;",
        ], lookup_flag="UseMarkFilteringSet @LastMoveActive", extension=False),
        *named_lookup("lastMoveAddDestination", [
            f"    sub {glyph} by {glyph} {fresh(square)};"
            for state in ("sanPut", "sanKWhite", "sanKBlack")
            for square in range(SLOTS) for piece in PIECES
            for glyph in (name(state, square, piece),)
        ], extension=False),
        *named_lookup("lastMoveRecordDestination", [
            "    sub @SANCombinedLanding' lookup lastMoveAddDestination @SANCommit;",
        ], lookup_flag="UseMarkFilteringSet @SANCombinedLanding", extension=False),
        *named_lookup("lastMoveClearOrigin", [
            f"    sub {name('sanLift', square, piece)} by {name('tile', square, '.')} {fresh(square)};"
            for square in range(SLOTS) for piece in PIECES[1:]
        ], extension=False),
        single_lookup("lastMoveActivate", "@LastMoveFresh", "@LastMoveActive"),
    ]


_VIEWS = {
    "Flipped": None,
    **{view.mode.title(): view for view in VIEWS},
}


def view_definitions(panels):
    lines = []
    classes = ["@LastMoveActive"]
    for style, view in _VIEWS.items():
        category = f"LastMove{style}"
        prefix = view.mode if view else "flip"
        lines.append(_class(category, _style_glyphs(style)))
        classes.append("@" + category)
        lines.append(_class(category + "Previous", [
            *(prefix + panel for panel in panels), "@" + category,
        ]))
        lines.append(single_lookup(f"lastMoveDraw{style}", "@LastMoveActive", "@" + category))
    lines.append(_class("LastMovePainted", classes))
    lines.append("@LastMoveMarks = [@LastMovePainted @LastMoveFresh];")
    return lines


def view_program(panels):
    return named_lookup("lastMoveChooseOrientation", [
        f"    sub @LastMove{style}Previous @LastMoveActive' lookup lastMoveDraw{style};"
        for style in _VIEWS
    ], lookup_flag="UseMarkFilteringSet @LastMovePainted", extension=False)


def flip_program():
    return ["    sub [@LastMoveActive @LastMoveFlipped] by [@LastMoveFlipped @LastMoveActive];"]


def _draw_corners(path, square, advance, shift=0):
    rank, file = divmod(square, SIDE)
    left = BOARD_X + file * CELL - advance + shift
    bottom = BOARD_Y + rank * CELL
    inset, thickness, length = 7, 14, 62
    corner = ((0, 0), (length, 0), (length, thickness), (thickness, thickness),
              (thickness, length), (0, length))
    for dx in (1, -1):
        for dy in (1, -1):
            x = left + (inset if dx == 1 else CELL - inset)
            y = bottom + (inset if dy == 1 else CELL - inset)
            polygon(path, [(x + dx * a, y + dy * b) for a, b in corner])


def glyphs():
    for square in range(SLOTS):
        yield fresh(square), None, 0
        reflected = SLOTS - 1 - square
        for style, view in (("", None), *_VIEWS.items()):
            path = Path()
            if view:
                _draw_corners(path, square, view.advance)
                _draw_corners(path, reflected, view.advance, view.board_offset)
            else:
                _draw_corners(path, reflected if style else square, HISTORY_ADVANCE)
            glyph = _styled(style, square)
            yield glyph, path, 0
            yield f"colr.{glyph}", path, 0


def color_layers():
    return {glyph: [(f"colr.{glyph}", LAST_MOVE_ACCENT)]
            for style in ("", *_VIEWS)
            for glyph in _style_glyphs(style)}
