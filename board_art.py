"""Monochrome outlines for a coordinate-based board."""

from functools import lru_cache

from pathops import Path as Outline
from pathops import LineCap, LineJoin, PathOp, op, simplify

from chess_paths import box, ellipse, lettering, polygon, stroke

ADVANCE = 3700
HISTORY_ADVANCE = 5450
BOTH_BOARD_OFFSET = 2107
BOTH_ADVANCE = HISTORY_ADVANCE + BOTH_BOARD_OFFSET
SPLIT_BOARD_OFFSET = 3100
SPLIT_ADVANCE = 7800
SPLIT_SCORE_X = (2320, 5420)
SPLIT_NUMBER_X = (2280, 5380)
SPLIT_FOOTER_X = 6350
CENTER_BOARD_OFFSET = 3900
CENTER_ADVANCE = BOTH_ADVANCE
CENTER_SCORE_SHIFT = -1522
HISTORY_TEXT_SIZE = 111
HISTORY_X = (4031, 4726)
HISTORY_Y = 1567
HISTORY_ROW_STEP = 121
HISTORY_FOOTER_X = 3768
HISTORY_FOOTER_Y = 93
HISTORY_FOOTER_SIZE = 94
TURN_SHORTLIST_STATUS = "MOVE SHORTLIST"
TURN_SHORTLIST_EMPTY_STATUS = "NO MOVES LISTED"
TURN_SHORTLIST_ROWS = 4
TURN_SHORTLIST_X_STEP = 796
TURN_SHORTLIST_Y = 1448
TURN_SHORTLIST_Y_STEP = 240
CELL = 227
MONOCHROME_HATCH_PERIODS = 6
BOARD_X = 163
BOARD_Y = 155
TOKEN_RADIUS = 89


def _rect(left, bottom, width, height):
    shape = Outline()
    box(shape, left, bottom, width, height)
    return shape


def _disk(x, y, radius):
    shape = Outline()
    ellipse(shape, x, y, radius, radius)
    return shape


def _subtract(shape, cutout):
    return op(simplify(shape), simplify(cutout), PathOp.DIFFERENCE)


def _frame(shape, left, bottom, width, height, border):
    edge = _rect(left, bottom, width, height)
    inside = _rect(left + border, bottom + border, width - 2 * border, height - 2 * border)
    shape.addPath(_subtract(edge, inside))


def _piece_icon(kind):
    icon = Outline()
    if kind == "P":
        ellipse(icon, 0, 30, 28, 28)
        polygon(icon, [(-50, -53), (50, -53), (50, -37), (34, -36), (18, 8),
                       (-18, 8), (-34, -36), (-50, -37)])
    elif kind == "N":
        polygon(icon, [(-52, -53), (52, -53), (45, -37), (22, -29), (42, 2),
                       (58, 10), (48, 30), (22, 45), (-11, 54), (-29, 67),
                       (-30, 42), (-48, 19), (-57, -23)])
        icon = _subtract(icon, _disk(23, 24, 6))
    elif kind == "B":
        polygon(icon, [(-47, -53), (47, -53), (47, -39), (27, -35), (17, -19),
                       (37, -3), (44, 16), (29, 39), (0, 61), (-31, 35),
                       (-44, 14), (-34, -6), (-17, -19), (-27, -35), (-47, -39)])
        cutout = Outline()
        stroke(cutout, [(21, 46), (1, 17)], 12)
        icon = _subtract(icon, cutout)
    elif kind == "R":
        polygon(icon, [(-51, -52), (51, -52), (51, -34), (34, -28), (34, 12),
                       (51, 29), (51, 54), (32, 54), (32, 36), (11, 36),
                       (11, 54), (-11, 54), (-11, 36), (-32, 36), (-32, 54),
                       (-51, 54), (-51, 29), (-34, 12), (-34, -28), (-51, -34)])
    elif kind == "Q":
        polygon(icon, [(-47, -51), (47, -51), (47, -34), (41, -23), (56, 34),
                       (20, 9), (0, 53), (-20, 9), (-56, 34), (-41, -23),
                       (-47, -34)])
        for x, y in [(-56, 40), (0, 57), (56, 40)]:
            ellipse(icon, x, y, 9, 9)
        icon = _subtract(icon, _rect(-37, -26, 74, 8))
    elif kind == "K":
        polygon(icon, [(-46, -51), (46, -51), (46, -36), (36, -30), (44, -5),
                       (42, 8), (28, 19), (-28, 19), (-42, 8), (-44, -5),
                       (-36, -30), (-46, -36)])
        box(icon, -9, 15, 18, 51)
        box(icon, -29, 37, 58, 16)
    return icon


def _token(symbol):
    icon = _piece_icon(symbol.upper())
    outer = _disk(0, 0, TOKEN_RADIUS)
    if symbol.islower():
        return _subtract(outer, icon)
    outline = _subtract(outer, _disk(0, 0, TOKEN_RADIUS - 13))
    outline.addPath(icon)
    return outline


@lru_cache(maxsize=26)
def _cell_art(dark, symbol):
    field = Outline()
    center = CELL / 2
    if dark:
        for intercept in range(-CELL, CELL + 1, 29):
            rise = min(CELL, CELL - intercept)
            start_x = max(0, -intercept)
            if rise > start_x:
                stroke(field, [(start_x, start_x + intercept), (rise, rise + intercept)], 8)
        field = op(simplify(field), _rect(5, 5, CELL - 10, CELL - 10), PathOp.INTERSECTION)
    if symbol != ".":
        if dark:
            field = _subtract(field, _disk(center, center, TOKEN_RADIUS + 12))
        field.addPath(_token(symbol).transform(translateX=center, translateY=center))
    return field


@lru_cache(maxsize=26)
def _staunton_piece(kind):
    """Original freestanding piece silhouettes with a shared stepped plinth."""
    shape, seams = Outline(), Outline()
    if kind == "P":
        width = 49
        polygon(shape, [(-38, 25), (-24, 43), (-13, 76), (-23, 76), (-23, 89),
                        (23, 89), (23, 76), (13, 76), (24, 43), (38, 25)])
        ellipse(shape, 0, 107, 23, 25)
    elif kind == "R":
        width = 59
        polygon(shape, [(-47, 24), (-30, 52), (-28, 100), (-47, 118),
                        (-47, 154), (-31, 154), (-31, 137), (-9, 137),
                        (-9, 154), (9, 154), (9, 137), (31, 137),
                        (31, 154), (47, 154), (47, 118), (28, 100),
                        (30, 52), (47, 24)])
        box(seams, -29, 104, 58, 5)
    elif kind == "N":
        width = 59
        shape.moveTo(-44, 26)
        shape.quadTo(-37, 55, -8, 80)
        shape.quadTo(1, 88, 10, 108)
        shape.quadTo(-6, 97, -20, 96)
        shape.lineTo(-43, 77)
        shape.quadTo(-59, 74, -64, 88)
        shape.lineTo(-62, 98)
        shape.lineTo(-35, 126)
        shape.lineTo(-38, 160)
        shape.lineTo(-18, 147)
        shape.lineTo(-6, 165)
        shape.lineTo(5, 144)
        shape.quadTo(51, 127, 55, 84)
        shape.quadTo(60, 55, 47, 26)
        shape.close()
        ellipse(seams, -24, 123, 5.2, 5.2)
        stroke(seams, [(-53, 93), (-43, 97)], 5)
    elif kind == "B":
        width = 58
        polygon(shape, [(-44, 25), (-28, 46), (-18, 78), (-32, 78),
                        (-32, 95), (32, 95), (32, 78), (18, 78),
                        (28, 46), (44, 25)])
        shape.moveTo(0, 174)
        shape.quadTo(38, 146, 37, 124)
        shape.quadTo(36, 102, 23, 92)
        shape.lineTo(-23, 92)
        shape.quadTo(-36, 103, -37, 123)
        shape.quadTo(-39, 145, 0, 174)
        shape.close()
        notch = Outline()
        stroke(notch, [(28, 153), (3, 121)], 13)
        shape = _subtract(shape, notch)
    elif kind == "Q":
        width = 64
        polygon(shape, [(-51, 25), (-33, 52), (-24, 91), (-49, 151),
                        (-25, 126), (-19, 159), (-7, 131), (0, 166),
                        (8, 131), (21, 160), (26, 126), (51, 151),
                        (25, 91), (33, 52), (51, 25)])
        for x, y in [(-50, 154), (-21, 162), (0, 170), (22, 161), (52, 154)]:
            ellipse(shape, x, y, 7.3, 7.3)
        box(seams, -24, 83, 48, 5)
    elif kind == "K":
        width = 65
        shape.moveTo(-51, 25)
        shape.lineTo(-30, 49)
        shape.lineTo(-24, 82)
        shape.quadTo(-38, 100, -39, 114)
        shape.quadTo(-40, 134, -24, 142)
        shape.quadTo(-10, 145, 0, 133)
        shape.quadTo(10, 145, 24, 142)
        shape.quadTo(40, 134, 39, 114)
        shape.quadTo(38, 100, 24, 82)
        shape.lineTo(30, 49)
        shape.lineTo(51, 25)
        shape.close()
        box(shape, -7, 130, 14, 54)
        box(shape, -23, 156, 46, 13)
        box(seams, -23, 82, 46, 5)
    else:
        raise ValueError(f"Unknown piece {kind!r}")
    polygon(shape, [(-width, 2), (width, 2), (width, 13),
                    (width - 7, 20), (width - 13, 20), (width - 13, 29),
                    (-width + 13, 29), (-width + 13, 20), (-width + 7, 20),
                    (-width, 13)])
    box(seams, -width + 10, 16, 2 * width - 20, 4.5)
    return simplify(shape), simplify(seams)


def _expanded(shape, width):
    edge = Outline()
    edge.addPath(shape)
    edge.stroke(width, LineCap.ROUND_CAP, LineJoin.ROUND_JOIN, 3)
    # Skia's rounded stroke corners produce conics. Lower them before path ops.
    edge.convertConicsToQuads(0.3)
    return op(simplify(edge), shape, PathOp.UNION)


def make_color_square() -> Outline:
    """Return a complete square's silhouette in local cell coordinates."""
    return _rect(0, 0, CELL, CELL)


def make_color_piece(symbol: str) -> tuple[Outline, Outline]:
    """Return the outlined and filled layers of one upright piece in local cell coordinates."""
    silhouette, seams = _staunton_piece(symbol.upper())
    outer = _expanded(silhouette, 11.5 if symbol.isupper() else 7.5)
    fill = _subtract(silhouette, seams)
    x, y = CELL / 2, 21
    return outer.transform(translateX=x, translateY=y), fill.transform(translateX=x, translateY=y)


def _monochrome_piece(symbol):
    outer, fill = make_color_piece(symbol)
    if symbol.isupper():
        return _subtract(outer, fill)
    _, seams = _staunton_piece(symbol.upper())
    return _subtract(outer, seams.transform(translateX=CELL / 2, translateY=21))


@lru_cache(maxsize=2)
def _chess_square_ground(dark):
    field = Outline()
    if dark:
        band = 6
        for step in range(MONOCHROME_HATCH_PERIODS):
            # Evenly phase the bands across the square, then round each
            # intercept once so both edges stay parallel in the glyf outline.
            low = round((step + 0.5) * CELL / MONOCHROME_HATCH_PERIODS - band / 2)
            high = low + band
            points = [(0, low), (CELL - low, CELL), (CELL - high, CELL), (0, high)]
            polygon(field, points)
            polygon(field, [(y, x) for x, y in reversed(points)])
    return field


@lru_cache(maxsize=26)
def _chess_cell_art(dark, symbol):
    field = _chess_square_ground(dark)
    if symbol == ".":
        return field
    silhouette, _ = _staunton_piece(symbol.upper())
    halo_width = 46 if symbol.islower() else 18
    halo = _expanded(silhouette, halo_width).transform(translateX=CELL / 2, translateY=21)
    result = _subtract(field, halo) if dark else Outline()
    result.addPath(_monochrome_piece(symbol))
    return result


def make_square(file: int, rank: int, symbol: str, chess: bool = False) -> Outline:
    art = _chess_cell_art if chess else _cell_art
    return art((file + rank) % 2 == 0, symbol).transform(
        translateX=BOARD_X + file * CELL - ADVANCE,
        translateY=BOARD_Y + rank * CELL,
    )


def _status_label(shape, status: str):
    status = status.strip().upper() or "READY"
    px = min(17, 1260 // (max(len(status), 1) * 6))
    bar = _rect(2235, 1090, 1288, 208)
    knockout = Outline()
    lettering(knockout, status, 2260, 1194 - 7 * px / 2, px)
    shape.addPath(_subtract(bar, knockout))


def history_origin(ply: int):
    """Return the left position and baseline of a zero-based accepted half-move."""
    return HISTORY_X[ply % 2], HISTORY_Y - (ply // 2) * HISTORY_ROW_STEP


def _round_rect(x, y, width, height, radius):
    shape = Outline()
    right, top = x + width, y + height
    shape.moveTo(x + radius, y)
    shape.lineTo(right - radius, y)
    shape.quadTo(right, y, right, y + radius)
    shape.lineTo(right, top - radius)
    shape.quadTo(right, top, right - radius, top)
    shape.lineTo(x + radius, top)
    shape.quadTo(x, top, x, top - radius)
    shape.lineTo(x, y + radius)
    shape.quadTo(x, y, x + radius, y)
    shape.close()
    return shape


def _new_status(panel, label, write_text, text_width):
    display = label.strip().upper() or "READY"
    size = min(112, 1138 * 1000 / text_width(display, 1000, weight="semibold"))
    chip = _round_rect(2246, 1132, 1248, 173, 21)
    if display == "AWAITING MOVE":
        inner = _round_rect(2253, 1139, 1234, 159, 15)
        panel.addPath(_subtract(chip, inner))
        write_text(panel, display, 2287, 1217 - size * 0.36, size, weight="semibold")
    else:
        knockout = Outline()
        write_text(knockout, display, 2287, 1217 - size * 0.36, size, weight="semibold")
        panel.addPath(_subtract(chip, knockout))


def _draw_chess_board(panel, black_down, write_text, text_width, caption=False):
    size = 8 * CELL
    _frame(panel, BOARD_X, BOARD_Y, size, size, 7)
    for n in range(1, 8):
        box(panel, BOARD_X + n * CELL - 1, BOARD_Y, 3, size)
        box(panel, BOARD_X, BOARD_Y + n * CELL - 1, size, 3)
    for n in range(8):
        label = 7 - n if black_down else n
        rank, file = str(label + 1), chr(ord("a") + label)
        write_text(panel, rank, 102 - text_width(rank, 84) / 2, BOARD_Y + n * CELL + 84, 84)
        write_text(panel, file, BOARD_X + (n + 0.5) * CELL - text_width(file, 84) / 2, 66, 84)
    if caption:
        label = "Black at bottom" if black_down else "White at bottom"
        width = text_width(label, 86, weight="semibold")
        write_text(panel, label, BOARD_X + (size - width) / 2, 2014, 86, weight="semibold")


def _draw_shared_score(panel, status, write_text):
    if status in {TURN_SHORTLIST_STATUS, TURN_SHORTLIST_EMPTY_STATUS}:
        write_text(panel, "Suggested moves", HISTORY_FOOTER_X, 1837, 178, weight="display")
        if status == TURN_SHORTLIST_STATUS:
            write_text(panel, "Highest scores first", HISTORY_FOOTER_X, 1692, 106)
        box(panel, HISTORY_FOOTER_X, 1650, 1545, 7)
        if status == TURN_SHORTLIST_EMPTY_STATUS:
            write_text(panel, "No ordinary moves listed", HISTORY_FOOTER_X, 1479, 116)
        else:
            for row in range(TURN_SHORTLIST_ROWS):
                y = TURN_SHORTLIST_Y - row * TURN_SHORTLIST_Y_STEP - 52
                for column in range(2):
                    x = HISTORY_FOOTER_X + column * TURN_SHORTLIST_X_STEP
                    box(panel, x, y, 735, 3)
        return
    if status in {"LEGAL MOVES", "NO LEGAL MOVES"}:
        write_text(panel, "Destinations", 3768, 1837, 211, weight="display")
        write_text(panel, "Ordinary moves for this piece", 3768, 1692, 99)
        box(panel, 3768, 1650, 1545, 7)
        if status == "NO LEGAL MOVES":
            write_text(panel, "None from this square", 3768, 1479, 116)
        return
    write_text(panel, "Moves", 3768, 1837, 214, weight="display")
    write_text(panel, "No.", 3768, 1692, 94, weight="semibold")
    for x, label in zip(HISTORY_X, ("White", "Black")):
        write_text(panel, label, x, 1692, 101, weight="semibold")
    box(panel, 3768, 1650, 1545, 7)
    for row in range(12):
        _, baseline = history_origin(row * 2)
        box(panel, 3768, baseline - 31, 1545, 3)


def _chess_sidebar(status, black_down, history, both, show_score, write_text, text_width):
    panel = Outline()
    write_text(panel, "Chess", 2246, 1575, 355, weight="display")
    _new_status(panel, status, write_text, text_width)
    if not both:
        write_text(panel, "Black at bottom" if black_down else "White at bottom", 2246, 961, 116)
    if history:
        if status == TURN_SHORTLIST_STATUS:
            tips = ("Type a listed move", "after ? and add ;")
        elif status in {"LEGAL MOVES", "NO LEGAL MOVES", TURN_SHORTLIST_EMPTY_STATUS}:
            tips = ("Delete the ? query", "to return to play")
        elif status == "CHECKMATE":
            tips = ("Game complete", "Edit moves to review")
        elif status in {"STALEMATE", "DEAD POSITION", "75-MOVE DRAW", "FIVEFOLD DRAW", "50-MOVE DRAW", "THREEFOLD DRAW"}:
            tips = ("Game drawn", "Edit moves to review")
        elif status.endswith("MOVE CLAIM") or status.endswith("THREEFOLD CLAIM"):
            tips = ("You can claim a draw", "Or play the next move")
        elif status in {"MOVE LIMIT", "CHECK / MOVE LIMIT"}:
            tips = ("Score complete", "Edit moves to review")
        elif status in {"FIND MATE IN TWO", "FIND MATE IN ONE", "MATE WITH A BISHOP"}:
            tips = ("Type the solving move", "Use ; to try it")
        elif status == "PUZZLE SOLVED":
            tips = ("Puzzle complete", "Edit moves to retry")
        elif status in {"ADD ORIGIN", "ILLEGAL MOVE", "SPECIAL MOVE"}:
            tips = ("Edit the last move", "Use ; to play")
        else:
            tips = ("Type a move", "Use ; to play")
        for tip, baseline in zip(tips, (698, 542)):
            write_text(panel, tip, 2246, baseline, 111)
    box(panel, 2246, 427, 1248, 6)
    for x, symbol, label in [(2312, "P", "White"), (2951, "p", "Black")]:
        scale = 0.67
        panel.addPath(_monochrome_piece(symbol).transform(
            scale, 0, 0, scale, x - CELL / 2 * scale, 226 - 21 * scale,
        ))
        write_text(panel, label, x + 88, 235, 114)

    if history and show_score:
        box(panel, 3625, 148, 6, 1829)
        _draw_shared_score(panel, status, write_text)
    return panel


def _draw_split_scores(panel, write_text, text_width):
    for title, number_x, move_x in zip(("White moves", "Black moves"), SPLIT_NUMBER_X, SPLIT_SCORE_X):
        left = number_x - 145
        width = 830
        write_text(panel, title, left, 1837, 136, weight="display")
        header = "No."
        header_width = text_width(header, 94, weight="semibold")
        write_text(panel, header, number_x - header_width, 1692, 94, weight="semibold")
        write_text(panel, "Move", move_x, 1692, 101, weight="semibold")
        box(panel, left, 1650, width, 7)
        for row in range(12):
            _, baseline = history_origin(row * 2)
            box(panel, left, baseline - 31, width, 3)


def _chess_panel(status, black_down, history, both=False, score_mode="shared"):
    from chess_type import text_width, write_text

    panel = Outline()
    advance = HISTORY_ADVANCE if history else ADVANCE
    if both:
        advance = {"shared": BOTH_ADVANCE, "split": SPLIT_ADVANCE, "center": CENTER_ADVANCE}[score_mode]
    _frame(panel, 39, 29, advance - 91, 2085, 8)
    box(panel, BOTH_BOARD_OFFSET, 148, 6, 1829)
    _draw_chess_board(panel, black_down and not both, write_text, text_width, caption=both)
    sidebar = _chess_sidebar(status, black_down, history, both, not both or score_mode == "shared",
                             write_text, text_width)
    if both:
        right_board = Outline()
        _draw_chess_board(right_board, True, write_text, text_width, caption=True)
        board_offset = BOTH_BOARD_OFFSET
        sidebar_offset = BOTH_BOARD_OFFSET
        if score_mode == "split":
            board_offset = SPLIT_BOARD_OFFSET
            sidebar_offset = SPLIT_FOOTER_X - 2246
            box(panel, board_offset, 148, 6, 1829)
            box(panel, board_offset + BOTH_BOARD_OFFSET, 148, 6, 1829)
            _draw_split_scores(panel, write_text, text_width)
        elif score_mode == "center":
            board_offset = CENTER_BOARD_OFFSET
            sidebar_offset = CENTER_BOARD_OFFSET
            box(panel, board_offset, 148, 6, 1829)
            score = Outline()
            _draw_shared_score(score, status, write_text)
            panel.addPath(score.transform(translateX=CENTER_SCORE_SHIFT))
        panel.addPath(right_board.transform(translateX=board_offset))
        box(panel, sidebar_offset + BOTH_BOARD_OFFSET, 148, 6, 1829)
        sidebar = sidebar.transform(translateX=sidebar_offset)
    panel.addPath(sidebar)
    return panel


def make_panel(status: str, black_down: bool = False, chess: bool = False,
               history: bool = False, both: bool = False, score_mode: str = "shared") -> Outline:
    if chess or history or both:
        return _chess_panel(status, black_down, history or both, both, score_mode)
    panel = Outline()
    _frame(panel, 39, 29, 3609, 2085, 9)
    box(panel, 39, 2092, 3609, 22)
    box(panel, 2115, 121, 7, 1892)
    size = 8 * CELL
    _frame(panel, BOARD_X, BOARD_Y, size, size, 7)
    for n in range(1, 8):
        box(panel, BOARD_X + n * CELL - 2, BOARD_Y, 4, size)
        box(panel, BOARD_X, BOARD_Y + n * CELL - 2, size, 4)
    for n in range(8):
        label = 7 - n if black_down else n
        lettering(panel, str(label + 1), 76, BOARD_Y + n * CELL + 91, 7)
        lettering(panel, chr(ord("A") + label), BOARD_X + n * CELL + 96, 74, 7)

    lettering(panel, "POSITION VIEW", 2235, 1896, 11)
    lettering(panel, "MOVE", 2235, 1587, 32)
    lettering(panel, "RELAY", 2235, 1343, 32)
    _status_label(panel, status)
    lettering(panel, "BLACK AT BOTTOM" if black_down else "WHITE AT BOTTOM", 2235, 970, 11)
    box(panel, 2235, 388, 1288, 7)
    for x, symbol, mark in [(2310, "P", "LIGHT"), (2910, "p", "DARK")]:
        panel.addPath(_token(symbol).transform(0.57, 0, 0, 0.57, x, 235))
        lettering(panel, mark, x + 90, 199, 10)
    return panel
