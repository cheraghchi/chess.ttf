"""Score the shortlist using positional tiers and a one-move material probe."""

from bisect import bisect_right

from board_geom import SIDE, SLOTS, group, name, named_lookup, single_lookup
import chess_turn_display as display

PIECE_VALUES = ((1, "Pp"), (3, "NBnb"), (5, "Rr"), (9, "Qq"))
POSITIONS = range(3)
POSITION = tuple(f"turnRankPosition{i}" for i in POSITIONS)
CAPTURE_VALUES = (0, *(value for value, _ in PIECE_VALUES))
PROMOTION_GAINS = {piece: value - 1 for value, symbols in PIECE_VALUES
                   for piece in display.PROMOTION_PIECES if piece in symbols}
MATERIAL = tuple(sorted(set(CAPTURE_VALUES) | {captured + gain for captured in CAPTURE_VALUES
                                               for gain in PROMOTION_GAINS.values()}))
PROBE = {(position, value): f"turnRankProbe{position}m{value}"
         for position in POSITIONS for value in MATERIAL}
MATE_SCORE = "turnRankScoreMate"
BUCKETS = (*[f"turnRankScore{i:02}" for i in range(11)], MATE_SCORE)
OPEN = "turnRankOpen"
PICKED = "turnRankPicked"
CLOSED = "turnRankClosed"


def development(piece, source, destination):
    """Small tie-breaks for central pawns and developing minor pieces."""
    first_rank, first_file = divmod(source, SIDE)
    rank, file = divmod(destination, SIDE)
    central = 2 <= file <= 5 and 2 <= rank <= 5
    if piece.upper() == "P" and 2 <= rank <= 5:
        if file in (3, 4) and rank in (3, 4):
            return POSITION[2]
        return POSITION[int(central)]
    if piece.upper() in "NB":
        improving = abs(2 * file - 7) + abs(2 * rank - 7) < abs(2 * first_file - 7) + abs(2 * first_rank - 7)
        if central and improving:
            return POSITION[2 if first_rank in (0, SIDE - 1) else 1]
    return POSITION[0]


def _bucket(material, position):
    if material > 0:
        return BUCKETS[6 + bisect_right((2, 4, 6, 8), material)]
    if material < 0:
        return BUCKETS[2 - bisect_right((2, 5), -material)]
    return BUCKETS[3 + position]


def _class(label, glyphs):
    return f"@{label} = {group(glyphs)};"


def glyphs():
    yield from ((glyph, None, 0) for glyph in (*POSITION, *PROBE.values(), *BUCKETS, OPEN, PICKED, CLOSED))


def definitions(panels):
    from chess_turn_promotion import FOCUSED

    # Ranking happens after the explicit flip has selected its panel.
    anchors = (*panels, *("flip" + panel for panel in panels))
    result = [
        _class("TurnRankPanels", anchors),
        _class("TurnRankPositions", POSITION),
        _class("TurnRankTrial", PROBE.values()),
        _class("TurnRankScores", BUCKETS),
        "@TurnRankAnchors = [turnRankOpen turnRankClosed];",
        "@TurnRankMarks = [@TurnRankPositions @TurnRankTrial @TurnRankScores @TurnRankAnchors turnRankPicked];",
        "@TurnRankFocus = [@TurnRankPositions @TurnProbeOrdinals];",
        "@TurnRankMaterial = [@TurnRankTrial @TurnCheckBackups];",
        "@TurnRankEpMaterial = [@TurnRankTrial @EpQueryBackups];",
        "@TurnRankPromotionMaterial = [@TurnRankTrial @TurnPromotionFocused];",
        "@TurnRankRisk = [@TurnRankTrial @SANBadKing];",
        *(_class(f"TurnRankBucket{i:02}", (OPEN, BUCKETS[i])) for i in range(len(BUCKETS))),
        single_lookup("turnRankClose", OPEN, CLOSED),
        single_lookup("turnRankPick", "@TurnRankScores", PICKED),
        single_lookup("turnRankActivate", "@TurnRankPositions", group(PROBE[position, 0] for position in POSITIONS)),
        *[single_lookup(f"turnRankCount{value}", group(PROBE[position, 0] for position in POSITIONS),
                        group(PROBE[position, value] for position in POSITIONS)) for value, _ in PIECE_VALUES],
        *named_lookup("turnRankReadEpVictim", [
            "    sub @TurnRankTrial' lookup turnRankCount1 @EpQueryBackups;",
        ], lookup_flag="UseMarkFilteringSet @TurnRankEpMaterial", extension=False),
        *named_lookup("turnRankReadVictim", [
            rule for value, pieces in PIECE_VALUES
            for keep in (group(name("turnCheckBackup", i, piece) for i in range(SLOTS) for piece in pieces),)
            for rule in (f"    sub {keep} @TurnRankTrial' lookup turnRankCount{value};",
                         f"    sub @TurnRankTrial' lookup turnRankCount{value} {keep};")
        ], lookup_flag="UseMarkFilteringSet @TurnRankMaterial", extension=False),
        *[single_lookup(f"turnRankAddPromotion{piece}",
                        group(PROBE[position, captured] for position in POSITIONS for captured in CAPTURE_VALUES),
                        group(PROBE[position, captured + gain] for position in POSITIONS for captured in CAPTURE_VALUES))
          for piece, gain in PROMOTION_GAINS.items()],
        *named_lookup("turnRankReadPromotion", [
            f"    sub @TurnRankTrial' lookup turnRankAddPromotion{piece} {focused};"
            for piece, focused in FOCUSED.items()
        ], lookup_flag="UseMarkFilteringSet @TurnRankPromotionMaterial", extension=False),
        *[single_lookup(f"turnRankSubtract{value}", "@TurnRankTrial",
                        "[" + " ".join(_bucket(material - value, position) for position, material in PROBE) + "]")
          for value, _ in PIECE_VALUES],
        *named_lookup("turnRankChargeAttack", [
            rule for value, pieces in PIECE_VALUES
            for bad in (group(name(state, i, piece) for state in ("sanBadW", "sanBadB")
                              for i in range(SLOTS) for piece in pieces),)
            for rule in (f"    sub {bad} @TurnRankTrial' lookup turnRankSubtract{value};",
                         f"    sub @TurnRankTrial' lookup turnRankSubtract{value} {bad};")
        ], lookup_flag="UseMarkFilteringSet @TurnRankRisk", extension=False),
        *named_lookup("turnRankFinishTrial", [
            f"    sub {glyph} by {_bucket(material, position)};"
            for (position, material), glyph in PROBE.items()
        ], extension=False),
        *named_lookup("turnRankInsertAnchor", [
            f"    sub {panel} by {panel} {OPEN};" for panel in anchors
        ], extension=False),
    ]
    return result + _pick_definitions()


def _pick_definitions():
    result = []
    for priority, bucket in enumerate(BUCKETS):
        result += named_lookup(f"turnRankPickScore{priority:02}", [
            f"    sub {OPEN}' lookup turnRankClose {bucket}' lookup turnRankPick;",
        ], lookup_flag=f"UseMarkFilteringSet @TurnRankBucket{priority:02}", extension=False)
    return result


def program():
    """Give one display slot to the strongest remaining marked move."""
    result = [
        *named_lookup("turnRankStart", [
            "    sub @TurnRankPanels' lookup turnRankInsertAnchor @TurnRankScores;",
        ], lookup_flag="UseMarkFilteringSet @TurnRankScores", extension=False),
    ]
    picks = " ".join(f"lookup turnRankPickScore{priority:02}"
                     for priority in reversed(range(len(BUCKETS))))
    for i, ordinal in enumerate(display.ORDINALS):
        result += named_lookup(f"turnRankPick{i:02}", [
            f"    sub {OPEN}' {picks};",
        ], extension=False)
        result += named_lookup(f"turnRankSet{i:02}", [
            f"    sub {PICKED} by {ordinal};",
            f"    sub {CLOSED} by {OPEN};",
        ], extension=False)
    return result + named_lookup("turnRankClean", [
        "    sub [@TurnRankMarks @TurnProbeOrdinals] by NULL;",
    ], extension=False)
