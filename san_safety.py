"""Reusable GSUB king-safety lookups for a speculative ordinary move.

The lift marker retains its original piece for rollback, but is empty for this
probe. The put marker retains its original occupant for rollback, but it is
now occupied by the moving side and cannot attack the king being tested.
"""

from board_geom import (
    KNIGHT,
    LINES,
    PIECES,
    SLOTS,
    at,
    board_class,
    group,
    name,
    named_lookup,
    rule,
    shifted,
)
import san_ep


def states():
    """Indexed glyph states this probe expects its caller to allocate."""
    return {
        "sanLift": PIECES[1:],
        "sanPut": PIECES,
        "sanWatch": "Kk",
        "sanKWhite": PIECES,
        "sanKBlack": PIECES,
        "sanBadWatch": "Kk",
        "sanBadW": PIECES,
        "sanBadB": PIECES,
    }


def _watched_at(square, side):
    sides = ("White", "Black") if side is None else (side,)
    return group([
        name(state, square, piece)
        for color in sides
        for state, pieces in (
            ("sanWatch", "K" if color == "White" else "k"),
            ("sanK" + color, PIECES),
        )
        for piece in pieces
    ])


def _declarations(board_marks):
    clear = [name("tile", i, ".") for i in range(SLOTS)]
    clear.extend(name("sanLift", i, p) for i in range(SLOTS) for p in PIECES[1:])
    if board_marks:
        clear.extend(san_ep.safety_vacancies())
    result = [
        # During the trial, the moving piece and any en passant victim have left their squares.
        f"@SanSafetyClear = {group(clear)};",
        f"@SanSafetyWatch = {board_class(('sanWatch',), 'Kk')};",
        f"@SanSafetyBadWatch = {board_class(('sanBadWatch',), 'Kk')};",
    ]

    for side in ("White", "Black"):
        convert = str.upper if side == "White" else str.lower
        king = convert("K")
        bad = "sanBadW" if side == "White" else "sanBadB"
        watched_on_square = [name("sanWatch", i, king) for i in range(SLOTS)]
        watched_moving = [name("sanK" + side, i, p) for i in range(SLOTS) for p in PIECES]
        result.extend((
            f"@SanSafetyKing{side} = {group(watched_on_square + watched_moving)};",
            f"@SanSafetyMovedKing{side} = {group(watched_moving)};",
            f"@SanSafetyBadKing{side} = {board_class((bad,), PIECES)};",
        ))
        for kind, pieces in (("Orth", "RQ"), ("Diag", "BQ"), ("King", "K"), ("Pawn", "P")):
            result.append(f"@SanSafety{side}{kind} = {board_class(('tile',), convert(pieces))};")

    return result


def _lane_patterns(lane, length):
    diagonal = lane.startswith(("Diag", "Anti"))
    kind = "Diag" if diagonal else "Orth"
    for side, enemy in (("White", "Black"), ("Black", "White")):
        king = f"@SanSafetyKing{side}' lookup sanFlagUnsafe"
        slider = f"@SanSafety{enemy}{kind}"
        adjacent_king = f"@SanSafety{enemy}King"
        pawn = f"@SanSafety{enemy}Pawn"
        for distance in range(length - 1):
            gap = "@SanSafetyClear " * distance
            yield f"    sub {slider} {gap}{king};"
            yield f"    sub {king} {gap}{slider};"
        yield f"    sub {adjacent_king} {king};"
        yield f"    sub {king} {adjacent_king};"
        if diagonal:
            # Glyphs are in square-index order. Only rank direction matters
            # once the filter limits context to this diagonal.
            tokens = (king, pawn) if side == "White" else (pawn, king)
            yield f"    sub {' '.join(tokens)};"


def _knight_patterns():
    for destination in range(SLOTS):
        for file_offset, rank_offset in KNIGHT:
            origin = shifted(destination, file_offset, rank_offset)
            if origin is None:
                continue
            for side, enemy in (("White", "n"), ("Black", "N")):
                conditions = {
                    origin: at(origin, enemy),
                    destination: _watched_at(destination, side),
                }
                yield rule(conditions, destination, lookup="sanFlagUnsafe")


def definitions(board_marks=False):
    """Declare the geometry once for reuse by each ordinary-move stage."""
    result = [
        *_declarations(board_marks),
        *named_lookup(
            "sanFlagUnsafe",
            [
                "    sub @SanSafetyWatch by @SanSafetyBadWatch;",
                "    sub @SanSafetyMovedKingWhite by @SanSafetyBadKingWhite;",
                "    sub @SanSafetyMovedKingBlack by @SanSafetyBadKingBlack;",
            ],
            extension=False,
        ),
    ]
    for lane, squares in LINES.items():
        result += named_lookup(
            "sanSafety" + lane,
            _lane_patterns(lane, len(squares)),
            lookup_flag=f"UseMarkFilteringSet @Axis{lane}",
            extension=False,
        )
    result += named_lookup("sanSafetyKnights", _knight_patterns(),
                           lookup_flag="UseMarkFilteringSet @Board" if board_marks else "0")
    return result


def dispatch():
    """Rules for one ply's lookup, applied to the indexed watched king."""
    result = []
    for square in range(SLOTS):
        lane_lookups = [
            f"lookup sanSafety{lane}" for lane, squares in LINES.items() if square in squares
        ]
        lookups = " ".join([*lane_lookups, "lookup sanSafetyKnights"])
        result.append(f"    sub {_watched_at(square, None)}' {lookups};")
    return result
