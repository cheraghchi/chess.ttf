# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Keep direct checking moves in the trial pool alongside ordinary candidates."""

from board_geom import KNIGHT, LINES, SLOTS, at, board_class, group, name, named_lookup, rule, shifted
import chess_turn_display as display
import chess_turn_threat as threat

SHAPES = ("Orth", "OrthNear", "Diag", "DiagNear", "DiagPawn", "Knight")
CONTACT = ("OrthNear", "DiagNear", "DiagPawn", "Knight")
BY_PIECE = {
    "P": ("DiagPawn",),
    "N": ("Knight",),
    "B": ("Diag", "DiagNear", "DiagPawn"),
    "R": ("Orth", "OrthNear"),
    "Q": ("Orth", "OrthNear", "Diag", "DiagNear", "DiagPawn"),
}
MARKED = {(white, shape): f"turnDirect{side}{shape}"
          for white, side in ((True, "White"), (False, "Black")) for shape in SHAPES}
RESTORE = {key: glyph + "Bookmark" for key, glyph in MARKED.items()}
DROP = "turnForcingDrop"


def states():
    return {state: threat.occupants(white) for (white, _), state in MARKED.items()}


def glyphs():
    return [(glyph, None, 0) for glyph in (DROP, *RESTORE.values())]


def definitions(target, victim):
    result = [
        f"@TurnForcingBookmarks = {group(RESTORE.values())};",
        f"@TurnForcingOpened = [{board_class((target,), '.')[1:-1]} "
        f"{board_class((victim,), 'PNBRQpnbrq')[1:-1]}];",
        f"@TurnForcingMarks = [@TurnForcingFrom {DROP} @TurnForcingBookmarks];",
        "@TurnForcingRecords = [@Board @TurnRankPositions @TurnMoveFromCodes @TurnForcingFrom "
        "@TurnMoveHeadCodes @TurnMoveToCodes];",
        f"@TurnForcingPath = {board_class((*threat.CLEAR_STATES, *MARKED.values()), '.')};",
        f"@TurnForcingHeads = {group(head for (piece, _), head in display.HEADS.items() if piece != 'K')};",
        *named_lookup("turnForcingTagFrom", [
            "    sub @TurnMoveFromCodes by @TurnForcingFrom;",
        ], extension=False),
        *named_lookup("turnForcingDropField", [
            f"    sub [@TurnRankPositions @TurnMoveFromCodes @TurnMoveHeadCodes @TurnMoveToCodes] by {DROP};",
        ], extension=False),
    ]
    for white, side, king in ((True, "White", "k"), (False, "Black", "K")):
        result += [
            f"@TurnForcing{side} = {board_class((threat.SAFE[white],), threat.occupants(white))};",
            f"@TurnForcing{side}King = {board_class(('tile',), king)};",
        ]
        for shape in SHAPES:
            result += named_lookup(f"turnForcingMark{side}{shape}", [
                f"    sub @TurnForcing{side} by {board_class((MARKED[white, shape],), threat.occupants(white))};",
            ], extension=False)
            for captures, phase, stage in ((True, "Capture", victim), (False, "Quiet", target)):
                occupants = threat.occupants(white)[1:] if captures else "."
                marked = MARKED[white, shape]
                bookmark = RESTORE[white, shape]
                class_name = f"TurnDirect{side}{shape}{phase}"
                result.append(f"@{class_name} = {board_class((marked,), occupants)};")
                result += named_lookup(f"turnOpen{side}{shape}{phase}", [
                    f"    sub {name(marked, i, piece)} by {name(stage, i, piece)} {bookmark};"
                    for i in range(SLOTS) for piece in occupants
                ], extension=False)
    return result + named_lookup("turnCloseForcing", [
        f"    sub {name(stage, i, piece)} {bookmark} by {name(MARKED[white, shape], i, piece)};"
        for (white, shape), bookmark in RESTORE.items()
        for i in range(SLOTS) for piece in threat.occupants(white)
        for stage in (target if piece == "." else victim,)
    ], extension=False)


def _lane_rules(diagonal, length):
    family = "Diag" if diagonal else "Orth"
    for side in ("White", "Black"):
        target = f"@TurnForcing{side}' lookup turnForcingMark{side}"
        king = f"@TurnForcing{side}King"
        if diagonal:
            pawn_target = target + "DiagPawn"
            order = (pawn_target, king) if side == "White" else (king, pawn_target)
            yield f"    sub {' '.join(order)};"
        near = target + family + "Near"
        yield f"    sub {king} {near};"
        yield f"    sub {near} {king};"
        for distance in range(1, length - 1):
            gap = "@TurnForcingPath " * distance
            yield f"    sub {king} {gap}{target}{family};"
            yield f"    sub {target}{family} {gap}{king};"


def _knight_rules():
    for square in range(SLOTS):
        for df, dr in KNIGHT:
            king = shifted(square, df, dr)
            if king is None:
                continue
            for white, side, symbol in ((True, "White", "k"), (False, "Black", "K")):
                conditions = {
                    square: at(square, threat.occupants(white), (threat.SAFE[white],)),
                    king: at(king, symbol),
                }
                yield rule(conditions, square, lookup=f"turnForcingMark{side}Knight")


def mark_destinations():
    result = []
    for lane, squares in LINES.items():
        diagonal = lane.startswith(("Diag", "Anti"))
        result += named_lookup(f"turnForcing{lane}", _lane_rules(diagonal, len(squares)),
                               lookup_flag=f"UseMarkFilteringSet @Axis{lane}", extension=False)
    return result + named_lookup("turnForcingKnightTargets", _knight_rules(),
                                 lookup_flag="UseMarkFilteringSet @Board", extension=False)


def candidates(origins):
    """Temporarily open candidate targets to reuse the normal move selector."""
    result = []
    for family, allowed in (("Contact", CONTACT), ("Distant", ("Orth", "Diag"))):
        for phase in ("Capture", "Quiet"):
            for piece, shapes in BY_PIECE.items():
                available = [shape for shape in shapes if shape in allowed]
                if not available:
                    continue
                label = family + phase + piece
                result += named_lookup(f"turnOpenForcing{label}", [
                    f"    sub @TurnDirect{side}{shape}{phase}' lookup turnOpen{side}{shape}{phase};"
                    for side in ("White", "Black") for shape in available
                ], extension=False)
                result += named_lookup(f"turnPickForcing{label}", [
                    f"    sub {board_class(origins, piece + piece.lower())}' lookup turnFind{phase};",
                ], extension=False)
                result += named_lookup(f"turnCloseForcing{label}", [
                    "    sub @TurnForcingOpened' lookup turnCloseForcing @TurnForcingBookmarks';",
                ], extension=False)
    return result


def preserve_candidates():
    """Tag earlier checking records before generating the ordinary pool."""
    return [
        *named_lookup("turnTagForcingMoves", [
            "    sub @TurnMoveFromCodes' lookup turnForcingTagFrom @TurnForcingHeads;",
        ], lookup_flag="UseMarkFilteringSet @TurnMoveMarks", extension=False),
        *named_lookup("turnRestoreCheckingTargets", [
            f"    sub {board_class((state,), threat.occupants(white))} by "
            f"{board_class((threat.SAFE[white],), threat.occupants(white))};"
            for (white, _), state in MARKED.items()
        ], extension=False),
    ]


def remove_duplicate_records():
    fields = ("@TurnRankPositions", "@TurnMoveFromCodes", "@TurnMoveHeadCodes")
    fields = " ".join(f"{field}' lookup turnForcingDropField" for field in fields)
    forced = "@TurnRankPositions @TurnForcingFrom @TurnMoveHeadCodes"
    return [
        *named_lookup("turnDropRepeatedDestinations", [
            f"    sub {fields} {target}' lookup turnForcingDropField {forced} {target};"
            for target in display.TO
        ], lookup_flag="UseMarkFilteringSet @TurnForcingRecords", extension=False),
        *named_lookup("turnClearRepeatedDestinations", [
            f"    sub {DROP} by NULL;",
        ], extension=False),
    ]
