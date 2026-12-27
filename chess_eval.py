# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Evaluate material and central occupation using OpenType substitutions."""

from collections import defaultdict

from board_art import BOARD_X, BOARD_Y, CELL, HISTORY_ADVANCE, SPLIT_FOOTER_X, _frame
from board_geom import SIDE, SLOTS, group, name, named_lookup, single_lookup
from chess_paths import box
from chess_type import write_text
from chess_views import VIEWS
from pathops import Path


PIECE_VALUES = {"P": 1, "N": 3, "B": 3, "R": 5, "Q": 9}
UNITS_PER_POINT = 4
# Each of the eight pawns contributes at most the value of a promoted queen,
# even with a positional bonus. The four original minor pieces can add one
# unit each on top of their material value.
EVAL_LIMIT = (39 + 8 * (PIECE_VALUES["Q"] - PIECE_VALUES["P"])) * UNITS_PER_POINT + 4
BALANCES = range(-EVAL_LIMIT, EVAL_LIMIT + 1)
OUTCOMES = ("WhiteMate", "BlackMate", "Draw")
RESULTS = (*BALANCES, *OUTCOMES)
# Keep the full internal balance. Only the extreme labels share a drawing,
# so that the font can retain its glyph names within the TrueType index limit.
DISPLAY_LIMIT = 96 * UNITS_PER_POINT
EXACT_RESULTS = (*range(-DISPLAY_LIMIT, DISPLAY_LIMIT + 1), *OUTCOMES)
DRAWINGS = (*EXACT_RESULTS, "WhiteAhead", "BlackAhead")
BAR_SCALE = 8 * UNITS_PER_POINT
BAR_WIDTH = 67
BAR_BORDER = 7
BAR_HEIGHT = CELL * 8
WHITE_BOTTOM = "WhiteBottom"
BLACK_BOTTOM = "BlackBottom"
STYLES = (WHITE_BOTTOM, BLACK_BOTTOM, *(view.mode.title() for view in VIEWS))
TILE_PREFIXES = ("tile", "flip", *(view.tile_prefix for view in VIEWS))


def _suffix(value):
    if isinstance(value, str):
        return value
    return f"{'N' if value < 0 else 'P' if value > 0 else 'Z'}{abs(value):02}"


def _state(value):
    return "evalBalance" + _suffix(value)


def _drawing(style, value):
    return "eval" + style + _suffix(value)


def _class(label, glyphs):
    return f"@{label} = {group(glyphs)};"


def _position_points(symbol, square):
    rank, file = divmod(square, SIDE)
    if symbol == "P":
        return int(3 <= rank <= 4 and 3 <= file <= 4)
    if symbol in "NB":
        return int(2 <= rank <= 5 and 2 <= file <= 5)
    return 0


def _as_signed_pieces(square):
    pieces = defaultdict(list)
    for symbol, material in PIECE_VALUES.items():
        points = material * UNITS_PER_POINT + _position_points(symbol, square)
        pieces[points].append(symbol)
        pieces[-points].append(symbol.lower())
    return dict(pieces)


def _tiles(square, pieces):
    return [name(prefix, square, piece) for prefix in TILE_PREFIXES for piece in pieces]


def _panels(style, statuses):
    prefix = "" if style == WHITE_BOTTOM else "flip" if style == BLACK_BOTTOM else style.lower()
    return [prefix + status for status in statuses]


def _bar(path, x, white_fraction, white_bottom):
    _frame(path, x, BOARD_Y, BAR_WIDTH, BAR_HEIGHT, BAR_BORDER)
    inner_height = BAR_HEIGHT - 2 * BAR_BORDER
    dark_height = round(inner_height * (1 - white_fraction))
    if dark_height:
        y = BOARD_Y + BAR_BORDER
        if white_bottom:
            y += inner_height - dark_height
        box(path, x + BAR_BORDER, y, BAR_WIDTH - 2 * BAR_BORDER, dark_height)
    middle = BOARD_Y + BAR_HEIGHT // 2
    box(path, x - 10, middle - 2, 10, 4)
    box(path, x + BAR_WIDTH, middle - 2, 10, 4)


def _art(style, value):
    path = Path()
    view = next((view for view in VIEWS if style == view.mode.title()), None)
    # Marks are placed just after the panel advance, like the board tiles.
    # The center view's later padding does not affect this origin.
    advance = view.advance if view else HISTORY_ADVANCE
    x = BOARD_X + BAR_HEIGHT + 30 - advance
    if value == "Draw":
        white_fraction = 0.5
        label = "Eval   Draw"
    elif value in ("WhiteAhead", "BlackAhead"):
        white_fraction = float(value == "WhiteAhead")
        label = f"Eval   {DISPLAY_LIMIT // UNITS_PER_POINT}+ {value.removesuffix('Ahead')}"
    elif isinstance(value, str):
        white_fraction = float(value == "WhiteMate")
        label = f"Eval   {value.removesuffix('Mate')} mate"
    else:
        white_fraction = (max(-BAR_SCALE, min(BAR_SCALE, value)) + BAR_SCALE) / (2 * BAR_SCALE)
        side = "White" if value > 0 else "Black"
        points = f"{abs(value) / UNITS_PER_POINT:.2f}".rstrip("0").rstrip(".")
        label = "Eval   Even" if value == 0 else f"Eval   +{points} {side}"
    _bar(path, x, white_fraction, style != BLACK_BOTTOM)
    sidebar_offset = 0
    if view:
        _bar(path, x + view.board_offset, white_fraction, False)
        sidebar_offset = view.board_offset
        if style == "Split":
            sidebar_offset = SPLIT_FOOTER_X - 2246
    # The dual sidebar has a free line where the single board shows its orientation.
    label_baseline = 961 if view else 75
    write_text(path, label, 2246 + sidebar_offset - advance, label_baseline, 92, weight="semibold")
    return path


def glyphs():
    for result in RESULTS:
        yield _state(result), None, 0
    for style in STYLES:
        for result in DRAWINGS:
            yield _drawing(style, result), _art(style, result), 0


def definitions(panels):
    balances = [_state(points) for points in BALANCES]
    results = [_state(result) for result in RESULTS]
    drawings = {style: [_drawing(style, result) for result in DRAWINGS] for style in STYLES}
    game_panels = [panel for style in STYLES for panel in _panels(style, panels)]
    yields = [
        _class("EvalBalances", balances),
        _class("EvalResults", results),
        _class("EvalMarks", [*results, *(glyph for row in drawings.values() for glyph in row)]),
        _class("EvalPanels", game_panels),
        *named_lookup("evalSeed", [
            f"    sub {panel} by {panel} {_state(0)};" for panel in game_panels
        ], extension=False),
    ]
    exact = group(_state(result) for result in EXACT_RESULTS)
    white_ahead = group(_state(score) for score in range(DISPLAY_LIMIT + 1, EVAL_LIMIT + 1))
    black_ahead = group(_state(score) for score in range(-EVAL_LIMIT, -DISPLAY_LIMIT))
    for style in STYLES:
        yields.extend((
            _class("EvalPanel" + style, _panels(style, panels)),
            *named_lookup("evalDraw" + style, [
                f"    sub {exact} by {group(_drawing(style, result) for result in EXACT_RESULTS)};",
                f"    sub {white_ahead} by {_drawing(style, 'WhiteAhead')};",
                f"    sub {black_ahead} by {_drawing(style, 'BlackAhead')};",
            ], extension=False),
        ))
    signed_values = dict.fromkeys(points for square in range(SLOTS) for points in _as_signed_pieces(square))
    for points in signed_values:
        supported = [score for score in BALANCES if score + points in BALANCES]
        yields.append(single_lookup(f"evalAdd{_suffix(points)}",
                                    group(_state(score) for score in supported),
                                    group(_state(score + points) for score in supported)))
    for square in range(SLOTS):
        pieces = [piece for signed in _as_signed_pieces(square).values() for piece in signed]
        yields.append(f"@EvalScan{square:02} = [@EvalBalances {' '.join(_tiles(square, pieces))}];")
    return yields


def program():
    result = named_lookup("evalStart", [
        "    ignore sub chessUnassisted scoreOpened @EvalPanels';",
        "    ignore sub chessUnassisted reverseFlag scoreOpened @EvalPanels';",
        "    sub @EvalPanels' lookup evalSeed;",
    ], extension=False)
    # The panel creates the only accumulator. Each pass sees it and just
    # one board square, across every orientation, through a mark set.
    # Board glyphs and all text stay in their original order.
    for square in range(SLOTS):
        result += named_lookup(f"evalCount{square:02}", [
            f"    sub @EvalBalances' lookup evalAdd{_suffix(points)} {group(_tiles(square, pieces))};"
            for points, pieces in _as_signed_pieces(square).items()
        ], lookup_flag=f"UseMarkFilteringSet @EvalScan{square:02}", extension=False)
    result += named_lookup("evalMate", [
        f"    sub @EvalBalances' [scoreGameOver{winner} splitScoreGameOver{winner}] by {_state(winner + 'Mate')};"
        for winner in ("White", "Black")
    ], lookup_flag="UseMarkFilteringSet @EvalBalances", extension=False)
    result += named_lookup("evalDrawGame", [
        f"    sub @EvalBalances' [scoreGameOverDraw splitScoreGameOverDraw] by {_state('Draw')};",
    ], lookup_flag="UseMarkFilteringSet @EvalBalances", extension=False)
    result += named_lookup("evalPlace", [
        f"    sub @EvalPanel{style} @EvalResults' lookup evalDraw{style};" for style in STYLES
    ], extension=False)
    return result


def flip_program():
    """Follow the local single-board OpenType flip without changing the score."""
    return named_lookup("evalFlip", [
        f"    sub {_drawing(style, value)} by {_drawing(other, value)};"
        for style, other in ((WHITE_BOTTOM, BLACK_BOTTOM), (BLACK_BOTTOM, WHITE_BOTTOM))
        for value in DRAWINGS
    ], extension=False)
