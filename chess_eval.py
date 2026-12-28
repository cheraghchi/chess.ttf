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
BAR_SCALE = 8 * UNITS_PER_POINT
BAR_LEVELS = (*range(-BAR_SCALE, BAR_SCALE + 1), *OUTCOMES)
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


def _bar_name(style, value):
    return "eval" + style + _suffix(value)


def _label_name(value):
    return "evalLabel" + _suffix(value)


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


def _view(style):
    return next((view for view in VIEWS if style == view.mode.title()), None)


def _bar_level(value):
    return max(-BAR_SCALE, min(BAR_SCALE, value)) if isinstance(value, int) else value


def _bar_art(style, value):
    path = Path()
    view = _view(style)
    # Marks are placed just after the panel advance, like the board tiles.
    # The center view's later padding does not affect this origin.
    advance = view.advance if view else HISTORY_ADVANCE
    x = BOARD_X + BAR_HEIGHT + 30 - advance
    white_fraction = ((value + BAR_SCALE) / (2 * BAR_SCALE) if isinstance(value, int)
                      else {"Draw": 0.5, "WhiteMate": 1.0, "BlackMate": 0.0}[value])
    _bar(path, x, white_fraction, style != BLACK_BOTTOM)
    if view:
        _bar(path, x + view.board_offset, white_fraction, False)
    return path


def _label_art(value):
    if value == "Draw":
        label = "Eval   Draw"
    elif isinstance(value, str):
        label = f"Eval   {value.removesuffix('Mate')} mate"
    elif value == 0:
        label = "Eval   Even"
    else:
        side = "White" if value > 0 else "Black"
        points = f"{abs(value) / UNITS_PER_POINT:.2f}".rstrip("0").rstrip(".")
        label = f"Eval   +{points} {side}"
    path = Path()
    write_text(path, label, 0, 0, 92, weight="semibold")
    return path


def glyphs():
    for result in RESULTS:
        yield _state(result), None, 0
        yield _label_name(result), _label_art(result), 0
    for style in STYLES:
        for level in BAR_LEVELS:
            yield _bar_name(style, level), _bar_art(style, level), 0


def definitions(panels):
    balances = [_state(points) for points in BALANCES]
    results = [_state(result) for result in RESULTS]
    bars = {style: [_bar_name(style, level) for level in BAR_LEVELS] for style in STYLES}
    labels = [_label_name(result) for result in RESULTS]
    game_panels = [panel for style in STYLES for panel in _panels(style, panels)]
    yields = [
        _class("EvalBalances", balances),
        _class("EvalResults", results),
        _class("EvalLabels", labels),
        _class("EvalMarks", [*results, "@EvalLabels", *(glyph for row in bars.values() for glyph in row)]),
        _class("EvalPanels", game_panels),
        *named_lookup("evalSeed", [
            f"    sub {panel} by {panel} {_state(0)};" for panel in game_panels
        ], extension=False),
    ]
    if "panelHintsTurn" in panels:
        yields.append("@EvalSeedScan = [@Upright @Inverted @ChessOptionMarks soloHideEval scoreOpened];")
        yields += named_lookup("evalSeedEvenShortlist", [
            f"    sub {panel} by {panel} {_bar_name(style, 0)} {_label_name(0)};"
            for panel, style in (("panelHintsTurn", WHITE_BOTTOM), ("flippanelHintsTurn", BLACK_BOTTOM))
        ], extension=False)
    for style in STYLES:
        yields.extend((
            _class("EvalPanel" + style, _panels(style, panels)),
            _class("EvalBars" + style, bars[style]),
            *named_lookup("evalDraw" + style, [
                f"    sub {_state(result)} by {_bar_name(style, _bar_level(result))} {_label_name(result)};"
                for result in RESULTS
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


def program(shortlist_start=None):
    hidden = "[chessUnassisted soloHideEval]" if shortlist_start is not None else "chessUnassisted"
    seed = [
        f"    ignore sub {hidden} scoreOpened @EvalPanels';",
        f"    ignore sub {hidden} reverseFlag scoreOpened @EvalPanels';",
    ]
    seed_scope = "0"
    if shortlist_start is not None:
        # A shortlist on the unchanged starting position is exactly even.
        # Supply its finished bar instead of accumulating both armies.
        seed_scope = "UseMarkFilteringSet @EvalSeedScan"
        for panel, prefix in (("panelHintsTurn", "tile"), ("flippanelHintsTurn", "flip")):
            squares = " ".join(name(prefix, square, piece) for square, piece in enumerate(shortlist_start))
            seed.append(f"    sub {panel}' lookup evalSeedEvenShortlist {squares};")
    seed.append("    sub @EvalPanels' lookup evalSeed;")
    result = named_lookup("evalStart", seed, lookup_flag=seed_scope, extension=False)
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
        f"    sub {_bar_name(style, value)} by {_bar_name(other, value)};"
        for style, other in ((WHITE_BOTTOM, BLACK_BOTTOM), (BLACK_BOTTOM, WHITE_BOTTOM))
        for value in BAR_LEVELS
    ], extension=False)


def positioning():
    """Share a single label outline across the five board layouts."""
    positions = []
    for style in STYLES:
        view = _view(style)
        if view is None:
            x, y = 2246 - HISTORY_ADVANCE, 75
        else:
            x = (SPLIT_FOOTER_X if style == "Split" else 2246 + view.board_offset) - view.advance
            y = 961
        positions.append(f"    pos @EvalBars{style} @EvalLabels' <{x} {y} 0 0>;")
    return ["feature mark {", *named_lookup("evalPositionLabel", positions, extension=False), "} mark;"]
