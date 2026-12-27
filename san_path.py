"""Compile ordinary SAN move geometry into reusable GSUB lookups."""

from board_geom import KNIGHT, LINES, PIECES, SIDE, SLOTS, at, board_class, group, name, named_lookup, rule, shifted, single_lookup
import san_ep

MOVERS = PIECES[1:]
TARGETS = ".PNBRQpnbrq"


def states():
    return {"sanTry": MOVERS, "sanYes": MOVERS, "sanTarget": PIECES}


def _class(label, expression):
    return f"@sanPath{label} = {expression};"


def _square_class(state, indices, symbols):
    return group(name(state, index, symbol) for index in indices for symbol in symbols)


def _try(source, tail=()):
    return f"    sub {source}' lookup sanPathMark" + (" " + " ".join(tail) if tail else "") + ";"


def _try_backtrack(head, source):
    return "    sub " + " ".join(head) + f" {source}' lookup sanPathMark;"


def _lane_rules(line, length):
    diagonal = line.startswith(("Diag", "Anti"))
    slider = "@sanPathDiagonal" if diagonal else "@sanPathStraight"
    landing = "@sanPathDestination"
    clear = "@sanPathClear"
    for distance in range(1, length):
        between = (clear,) * (distance - 1)
        yield _try(slider, between + (landing,))
        yield _try_backtrack((landing,) + between, slider)
    yield _try("@sanPathKing", (landing,))
    yield _try_backtrack((landing,), "@sanPathKing")

    if line.startswith("File"):
        yield _try("@sanPathWhitePawn", ("@sanPathWhiteQuiet",))
        yield _try("@sanPathWhiteHome", (clear, "@sanPathWhiteQuiet"))
        yield _try_backtrack(("@sanPathBlackQuiet",), "@sanPathBlackPawn")
        yield _try_backtrack(("@sanPathBlackQuiet", clear), "@sanPathBlackHome")
    if diagonal:
        # Filtered diagonal glyph order is ascending in rank on either slope.
        yield _try("@sanPathWhitePawn", ("@sanPathWhiteCapture",))
        yield _try_backtrack(("@sanPathBlackCapture",), "@sanPathBlackPawn")


def _knight_rules():
    for source in range(SLOTS):
        for df, dr in KNIGHT:
            destination = shifted(source, df, dr)
            if destination is not None:
                yield rule(
                    {source: at(source, "Nn", ("sanTry",)),
                     destination: at(destination, TARGETS, ("sanTarget",))},
                    source,
                    lookup="sanPathMark",
                )


def definitions(board_marks=False):
    """Return declarations for glyph classes and nested geometry lookups."""
    usual_ranks = range(SIDE, SLOTS - SIDE)
    # History's move selector admits a pawn onto its far rank only when the
    # notation specifies the promotion. Geometry then treats it as a pawn.
    white_ranks = range(SIDE, SLOTS) if board_marks else usual_ranks
    black_ranks = range(SLOTS - SIDE) if board_marks else usual_ranks
    white_captures = [name("sanTarget", i, p) for i in white_ranks for p in "pnbrq"]
    black_captures = [name("sanTarget", i, p) for i in black_ranks for p in "PNBRQ"]
    if board_marks:
        white_captures.extend(san_ep.target_glyphs(white=True))
        black_captures.extend(san_ep.target_glyphs(white=False))
    result = [
        _class("Candidates", board_class(("sanTry",), MOVERS)),
        _class("Matching", board_class(("sanYes",), MOVERS)),
        _class("Destination", board_class(("sanTarget",), TARGETS)),
        _class("Clear", board_class(("tile",), ".")),
        _class("Diagonal", board_class(("sanTry",), "BQbq")),
        _class("Straight", board_class(("sanTry",), "RQrq")),
        _class("King", board_class(("sanTry",), "Kk")),
        _class("WhitePawn", board_class(("sanTry",), "P")),
        _class("BlackPawn", board_class(("sanTry",), "p")),
        _class("WhiteHome", _square_class("sanTry", range(SIDE, 2 * SIDE), "P")),
        _class("BlackHome", _square_class("sanTry", range(SLOTS - 2 * SIDE, SLOTS - SIDE), "p")),
        _class("WhiteQuiet", _square_class("sanTarget", white_ranks, ".")),
        _class("BlackQuiet", _square_class("sanTarget", black_ranks, ".")),
        _class("WhiteCapture", group(white_captures)),
        _class("BlackCapture", group(black_captures)),
        single_lookup("sanPathMark", "@sanPathCandidates", "@sanPathMatching"),
    ]
    for line, squares in LINES.items():
        result += named_lookup(
            f"sanPath{line}",
            _lane_rules(line, len(squares)),
            lookup_flag=f"UseMarkFilteringSet @Axis{line}",
            extension=False,
        )
    result += named_lookup("sanPathKnight", _knight_rules(),
                           lookup_flag="UseMarkFilteringSet @Board" if board_marks else "0")
    return result


def dispatch():
    """Return per-source dispatch rules to run the nested lookups once per ply."""
    result = []
    for index in range(SLOTS):
        relevant_lanes = [line for line, squares in LINES.items() if index in squares]
        lookups = " ".join(f"lookup sanPath{line}" for line in relevant_lanes)
        slider_or_pawn = at(index, "PBRQKpbrqk", ("sanTry",))
        knight = at(index, "Nn", ("sanTry",))
        result.append(f"    sub {slider_or_pawn}' {lookups};")
        result.append(f"    sub {knight}' lookup sanPathKnight;")
    return result
