"""Eliminate SAN sources that would leave an absolute pin line."""

from board_geom import LINES, PIECES, SLOTS, at, board_class, group, name, named_lookup, single_lookup
import san_ep

MOVERS = "PNBRQpnbrq"
AXIS_INDEX = {"File": 0, "Rank": 1, "Diag": 2, "Anti": 3}


def axis(line):
    return line.rstrip("0123456789")


def pin_state(line):
    return f"pin{AXIS_INDEX[axis(line)]}"


def states():
    # SAN cleanup restores these existing chess-analysis states after each move.
    return {f"pin{i}": MOVERS for i in AXIS_INDEX.values()}


def lane_class(line, tag):
    return f"@Pin{line}{tag}"


def restrict(line, tag, symbols, states=("tile",), extra=()):
    glyphs = [name(state, i, symbol) for i in LINES[line] for state in states for symbol in symbols]
    return f"{lane_class(line, tag)} = {group([*glyphs, *extra])};"


def pin_rules(line, length):
    direction = axis(line)
    result = []
    for white in (True, False):
        king = lane_class(line, "WhiteKing" if white else "BlackKing")
        mover = lane_class(line, "WhiteCandidate" if white else "BlackCandidate")
        enemy = lane_class(line, "BlackSlider" if white else "WhiteSlider")
        empty = lane_class(line, "Empty")
        for before in range(length - 2):
            for after in range(length - 2 - before):
                left = [empty] * before
                right = [empty] * after
                subject = f"{mover}' lookup trackSanPin{direction}"
                result.append("    sub " + " ".join([king, *left, subject, *right, enemy]) + ";")
                result.append("    sub " + " ".join([enemy, *right, subject, *left, king]) + ";")
    return result


def definitions(history=False):
    result = []
    for direction, index in AXIS_INDEX.items():
        pinned = f"pin{index}"
        result += [
            single_lookup(f"trackSanPin{direction}", board_class(("sanYes",), MOVERS), board_class((pinned,), MOVERS)),
            single_lookup(f"permitSanPin{direction}", board_class((pinned,), MOVERS), board_class(("sanYes",), MOVERS)),
        ]
    for line, cells in LINES.items():
        if len(cells) < 3:
            continue
        direction = axis(line)
        sliders = "BQ" if direction in ("Diag", "Anti") else "RQ"
        ep = [name(san_ep.TARGET, i, ".") for i in cells if i // 8 in san_ep.LANDING_RANK.values()] if history else []
        result += [
            restrict(line, "WhiteKing", "K"),
            restrict(line, "BlackKing", "k"),
            restrict(line, "WhiteCandidate", "PNBRQ", ("sanYes",)),
            restrict(line, "BlackCandidate", "pnbrq", ("sanYes",)),
            restrict(line, "Empty", ".", ("tile", "sanTarget"), extra=ep),
            restrict(line, "WhiteSlider", sliders, ("tile", "sanTarget")),
            restrict(line, "BlackSlider", sliders.lower(), ("tile", "sanTarget")),
            restrict(line, "Subject", MOVERS, (pin_state(line),)),
            restrict(line, "Landing", PIECES, ("sanTarget",), extra=ep),
        ]
        flag = f"UseMarkFilteringSet @Axis{line}"
        result += named_lookup(f"testSanPin{line}", pin_rules(line, len(cells)), lookup_flag=flag, extension=False)

        # A geometrically valid move whose destination stays on the pin line
        # leaves a blocker there, or captures the pinning slider. The existing
        # line filter lets the substitution recognize that destination.
        subject = f"{lane_class(line, 'Subject')}' lookup permitSanPin{direction}"
        landing = lane_class(line, "Landing")
        confirm = []
        for distance in range(1, len(cells)):
            gap = f"@Axis{line} " * (distance - 1)
            confirm += [f"    sub {subject} {gap}{landing};", f"    sub {landing} {gap}{subject};"]
        result += named_lookup(f"confirmSanPin{line}", confirm, lookup_flag=flag, extension=False)
    return result


def find():
    for i in range(SLOTS):
        lanes = [line for line, slots in LINES.items() if len(slots) >= 3 and i in slots]
        if lanes:
            lookups = " ".join(f"lookup testSanPin{line}" for line in lanes)
            yield f"    sub {at(i, MOVERS, ('sanYes',))}' {lookups};"


def allow():
    for line, cells in LINES.items():
        if len(cells) >= 3:
            yield f"    sub {lane_class(line, 'Subject')}' lookup confirmSanPin{line};"
