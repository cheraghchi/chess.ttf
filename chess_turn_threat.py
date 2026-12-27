# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Read the opponent's attacks on candidate destinations before choosing moves."""

from board_geom import KNIGHT, LINES, PIECES, SLOTS, at, board_class, group, name, named_lookup, rule, shifted

SAFE = {True: "turnSafeWhite", False: "turnSafeBlack"}
RISKY = {True: "turnRiskWhite", False: "turnRiskBlack"}
CLEAR_STATES = ("tile", "block", "blockBlack", "reply", *SAFE.values(), *RISKY.values())


def occupants(white):
    return ".pnbrq" if white else ".PNBRQ"


def states():
    return {state: occupants(white)
            for mapping in (SAFE, RISKY) for white, state in mapping.items()}


def _attackers(pieces, squares=range(SLOTS)):
    possible = {"tile": PIECES, "checker": PIECES[1:], "active": "Kk",
                "reply": PIECES.replace("K", "").replace("k", ""), **states()}
    return group(name(state, i, piece) for state, allowed in possible.items()
                 for piece in pieces if piece in allowed for i in squares)


def definitions():
    result = [f"@TurnThreatClear = {board_class(CLEAR_STATES, '.')};"]
    for white, side in ((True, "White"), (False, "Black")):
        enemy = str.lower if white else str.upper
        targets = board_class((SAFE[white],), occupants(white))
        attacked = board_class((RISKY[white],), occupants(white))
        result += [
            f"@TurnThreat{side} = {targets};",
            *named_lookup(f"turnThreatMark{side}", [
                f"    sub @TurnThreat{side} by {attacked};",
            ], extension=False),
        ]
        for kind, pieces in (("Orth", "RQ"), ("Diag", "BQ"), ("King", "K"), ("Pawn", "P")):
            result.append(f"@TurnThreat{side}{kind} = {_attackers(enemy(pieces))};")
    return result


def _lane_rules(diagonal, length):
    family = "Diag" if diagonal else "Orth"
    for side in ("White", "Black"):
        target = f"@TurnThreat{side}' lookup turnThreatMark{side}"
        slider = f"@TurnThreat{side}{family}"
        king = f"@TurnThreat{side}King"
        for distance in range(length - 1):
            gap = "@TurnThreatClear " * distance
            yield f"    sub {slider} {gap}{target};"
            yield f"    sub {target} {gap}{slider};"
        yield f"    sub {king} {target};"
        yield f"    sub {target} {king};"
        if diagonal:
            pawn = f"@TurnThreat{side}Pawn"
            order = (target, pawn) if side == "White" else (pawn, target)
            yield f"    sub {' '.join(order)};"


def _knight_rules():
    for square in range(SLOTS):
        for df, dr in KNIGHT:
            origin = shifted(square, df, dr)
            if origin is None:
                continue
            for white, side, knight in ((True, "White", "n"), (False, "Black", "N")):
                conditions = {
                    square: at(square, occupants(white), (SAFE[white],)),
                    origin: _attackers(knight, (origin,)),
                }
                yield rule(conditions, square, lookup=f"turnThreatMark{side}")


def program(safe, risky):
    """Classify destinations using a geometric attack map of the current board."""
    result = []
    for lane, squares in LINES.items():
        diagonal = lane.startswith(("Diag", "Anti"))
        result += named_lookup(f"turnThreat{lane}", _lane_rules(diagonal, len(squares)),
                               lookup_flag=f"UseMarkFilteringSet @Axis{lane}", extension=False)
    result += named_lookup("turnThreatKnights", _knight_rules(),
                           lookup_flag="UseMarkFilteringSet @Board", extension=False)
    result += named_lookup("turnThreatNormalize", [
        f"    sub {board_class((source,), occupants(white))} by {board_class((target,), occupants(white))};"
        for white in SAFE for source, target in ((SAFE[white], safe), (RISKY[white], risky))
    ], extension=False)
    return result
