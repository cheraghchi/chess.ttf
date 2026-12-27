"""Render two views of one position after the game and score are resolved."""

from dataclasses import dataclass

from fontTools.pens.ttGlyphPen import TTGlyphPen

from board_art import (
    BOTH_ADVANCE,
    BOTH_BOARD_OFFSET,
    CENTER_ADVANCE,
    CENTER_BOARD_OFFSET,
    CENTER_SCORE_SHIFT,
    HISTORY_ADVANCE,
    SPLIT_ADVANCE,
    SPLIT_BOARD_OFFSET,
    make_panel,
)
from board_geom import PIECES, SLOTS, group, name, named_lookup, single_lookup


@dataclass(frozen=True)
class View:
    mode: str
    score_mode: str
    tile_prefix: str
    width: int
    board_offset: int
    advance: int

    def panel(self, status):
        return self.mode + status

    @property
    def left_shift(self):
        return HISTORY_ADVANCE - self.advance

    @property
    def right_shift(self):
        return self.left_shift + self.board_offset


VIEWS = (
    View("both", "shared", "dual", BOTH_ADVANCE, BOTH_BOARD_OFFSET, BOTH_ADVANCE),
    View("split", "split", "split", SPLIT_ADVANCE, SPLIT_BOARD_OFFSET, SPLIT_ADVANCE),
    View("center", "center", "center", CENTER_ADVANCE, CENTER_BOARD_OFFSET, HISTORY_ADVANCE + CENTER_SCORE_SHIFT),
)


def color_projections():
    return [(view.tile_prefix, view.left_shift, view.right_shift) for view in VIEWS]


def _tiles(prefix):
    return [name(prefix, i, piece) for i in range(SLOTS) for piece in PIECES]


def _class(label, glyphs):
    return f"@{label} = [{' '.join(glyphs)}];"


def add_glyphs(glyphs, advances, add_glyph, panels):
    for view in VIEWS:
        for status, label in panels.items():
            drawing = make_panel(label, history=True, both=True, score_mode=view.score_mode)
            add_glyph(view.panel(status), drawing, view.advance)

        for i in range(SLOTS):
            for piece in PIECES:
                pen = TTGlyphPen(glyphs)
                pen.addComponent(name("tile", i, piece), (1, 0, 0, 1, view.left_shift, 0))
                pen.addComponent(name("flip", i, piece), (1, 0, 0, 1, view.right_shift, 0))
                tile = name(view.tile_prefix, i, piece)
                glyphs[tile] = pen.glyph()
                advances[tile] = 0

    center = VIEWS[-1]
    add_glyph("centerScorePad", None, center.width - center.advance)


def definitions(panels, count):
    definitions = [
        _class("DualTiles", [tile for view in VIEWS for tile in _tiles(view.tile_prefix)]),
        "@DualBoardScan = [@Upright @DualTiles];",
    ]
    for view in VIEWS:
        title = view.mode.title()
        definitions += [
            _class(f"{title}ViewPanels", [view.panel(status) for status in panels]),
            _class(f"{title}ViewTiles", _tiles(view.tile_prefix)),
            single_lookup(f"place{title}Tiles", "@Upright", f"@{title}ViewTiles"),
        ]
    # The center panel advances only to the shared table's anchor. Restore the
    # full inline width just after the score and before any editable tail.
    footers = [f"scoreCursor{i:02}" for i in range(count + 1)]
    footers += ["scoreGameOverWhite", "scoreGameOverBlack", "scoreGameOverDraw"]
    return definitions + [
        _class("CenterScoreFooters", footers),
        *named_lookup("appendCenterScorePad", [
            f"    sub {footer} by {footer} centerScorePad;" for footer in footers
        ], extension=False),
    ]


def program(panels):
    shared = VIEWS[0]
    panel_rules = []
    for view in VIEWS:
        for status in panels:
            target = shared if status.startswith("panelHints") else view
            panel_rules.append(f"    sub {view.mode}Flag {status}' by {target.panel(status)};")

    result = named_lookup("selectDualPanel", panel_rules, lookup_flag="IgnoreMarks", extension=False)
    for view in VIEWS:
        title = view.mode.title()
        result += named_lookup(f"draw{title}View", [
            f"    sub [@{title}ViewPanels @{title}ViewTiles] @Upright' lookup place{title}Tiles;",
        ], lookup_flag="UseMarkFilteringSet @DualBoardScan", extension=False)
    result += named_lookup("placeCenterDraft", [
        "    sub @CenterViewPanels @CenterScoreFooters' lookup appendCenterScorePad;",
    ], lookup_flag="IgnoreMarks", extension=False)
    result += named_lookup("clearDualFlags", [f"    sub {view.mode}Flag by NULL;" for view in VIEWS], extension=False)
    return result
