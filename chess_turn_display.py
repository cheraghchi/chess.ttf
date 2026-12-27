"""Place a bounded list of playable move notation in the query pane."""

from pathops import Path

from board_art import (
    HISTORY_ADVANCE,
    HISTORY_FOOTER_X,
    TURN_SHORTLIST_EMPTY_STATUS,
    TURN_SHORTLIST_ROWS,
    TURN_SHORTLIST_STATUS,
    TURN_SHORTLIST_X_STEP,
    TURN_SHORTLIST_Y,
    TURN_SHORTLIST_Y_STEP,
)
from board_geom import SLOTS, named_lookup, single_lookup
from chess_type import text_width, write_text

VIEW_LABELS = {
    "panelHintsTurn": TURN_SHORTLIST_STATUS,
    "panelHintsTurnEmpty": TURN_SHORTLIST_EMPTY_STATUS,
}
FILES = "abcdefgh"
RANKS = "12345678"
PIECES = "PNBRQK"
CELL = 104
TEXT_SIZE = 134
MAX_MOVES = 2 * TURN_SHORTLIST_ROWS
COORDINATES = tuple(file + rank for rank in RANKS for file in FILES)
FROM = tuple(f"turnMoveFrom{i:02}" for i in range(SLOTS))
TO = tuple(f"turnMoveTo{i:02}" for i in range(SLOTS))
ORDINALS = tuple(f"turnMoveOrdinal{i:02}" for i in range(MAX_MOVES))
FORCING_PROBES = 8
PROBE_ORDINALS = tuple(f"turnProbeOrdinal{i:02}" for i in range(FORCING_PROBES + 16))
FORCING_FROM = tuple(f"turnForcingFrom{i:02}" for i in range(SLOTS))
HEADS = {(piece, capture): f"turnMoveHead{piece}{'x' if capture else ''}"
         for capture in (False, True) for piece in PIECES}
EXPLICIT_PAWN_CAPTURE = "turnMoveHeadExplicitPx"
QUALIFIERS = {
    None: "turnMoveQualNone",
    **{file: f"turnMoveQualFile{file.upper()}" for file in FILES},
    **{rank: f"turnMoveQualRank{rank}" for rank in RANKS},
    **{square: f"turnMoveQualSquare{i:02}" for i, square in enumerate(COORDINATES)},
}
NOTES = {"+": "turnMoveNoteCheck", "#": "turnMoveNoteMate"}
CASTLE_HEADS = {True: "turnMoveCastleK", False: "turnMoveCastleQ"}
PROMOTION_PIECES = "QRBN"
PROMOTIONS = {piece: f"turnMovePromotion{piece}" for piece in PROMOTION_PIECES}
PROMOTION_ANNOTATED = {(piece, note): f"{glyph}{name}"
                       for piece, glyph in PROMOTIONS.items() for note, name in (("+", "Check"), ("#", "Mate"))}


def _class(label, glyphs):
    return f"@{label} = [{' '.join(glyphs)}];"


def _label(raw_glyph):
    return "turnShown" + raw_glyph.removeprefix("turnMove")


HEAD_TEXT = {raw: "" if piece == "P" else piece for (piece, _), raw in HEADS.items()}
HEAD_TEXT[EXPLICIT_PAWN_CAPTURE] = "P"
QUAL_TEXT = {glyph: qualifier or "" for qualifier, glyph in QUALIFIERS.items()}
NOTE_TEXT = {glyph: note for note, glyph in NOTES.items()}
CASTLE_TEXT = {glyph: "O-O" if short else "O-O-O" for short, glyph in CASTLE_HEADS.items()}
PROMOTION_TEXT = {**{glyph: f"={piece}" for piece, glyph in PROMOTIONS.items()},
                  **{glyph: f"={piece}{note}" for (piece, note), glyph in PROMOTION_ANNOTATED.items()}}
QUIET_LABELS = tuple(f"turnMoveLabel{i:02}" for i in range(SLOTS))
CAPTURE_LABELS = tuple(f"turnMoveLabel{i:02}x" for i in range(SLOTS))
VISIBLE_TEXT = {**{_label(raw): text for raw, text in (HEAD_TEXT | QUAL_TEXT | NOTE_TEXT | CASTLE_TEXT | PROMOTION_TEXT).items()},
                **dict(zip(QUIET_LABELS, COORDINATES)),
                **dict(zip(CAPTURE_LABELS, ("x" + coordinate for coordinate in COORDINATES)))}


def definitions(panels=("panelHintsTurn", "flippanelHintsTurn", "bothpanelHintsTurn")):
    """Declare each source field and the pre-query panels that anchor numbering."""
    result = [
        _class("TurnMoveAnchorPanels", panels),
        _class("TurnMoveFromCodes", FROM),
        _class("TurnMoveToCodes", TO),
        _class("TurnMoveOrdinals", ORDINALS),
        _class("TurnProbeOrdinals", PROBE_ORDINALS),
        _class("TurnForcingFrom", FORCING_FROM),
        _class("TurnForcingSlots", PROBE_ORDINALS[:FORCING_PROBES]),
        _class("TurnRegularSlots", PROBE_ORDINALS[FORCING_PROBES:]),
        _class("TurnMoveHeadCodes", HEAD_TEXT),
        _class("TurnMoveQuietHeads", (HEADS[piece, False] for piece in PIECES)),
        _class("TurnMoveCaptureHeads", (*(HEADS[piece, True] for piece in PIECES), EXPLICIT_PAWN_CAPTURE)),
        _class("TurnMovePawnCaptureHeads", (HEADS["P", True], EXPLICIT_PAWN_CAPTURE)),
        _class("TurnMoveQualCodes", QUAL_TEXT),
        _class("TurnMoveNoteCodes", NOTE_TEXT),
        _class("TurnMoveCastleCodes", CASTLE_TEXT),
        _class("TurnMovePromotionBase", PROMOTIONS.values()),
        _class("TurnMovePromotionCodes", PROMOTION_TEXT),
        "@TurnMoveCodes = [@TurnMoveFromCodes @TurnMoveToCodes @TurnMoveHeadCodes @TurnMoveQualCodes @TurnMoveNoteCodes @TurnMoveCastleCodes @TurnMovePromotionCodes];",
        "@TurnRegularStarts = [@TurnMoveFromCodes @TurnRegularSlots];",
        "@TurnForcingStarts = [@TurnForcingFrom @TurnForcingSlots];",
        _class("TurnVisibleHeads", map(_label, HEAD_TEXT)),
        _class("TurnVisibleQuals", map(_label, QUAL_TEXT)),
        _class("TurnVisibleNotes", map(_label, NOTE_TEXT)),
        _class("TurnVisibleCastles", map(_label, CASTLE_TEXT)),
        _class("TurnVisiblePromotions", map(_label, PROMOTION_TEXT)),
        _class("TurnVisibleQuietEnds", QUIET_LABELS),
        _class("TurnVisibleCaptureEnds", CAPTURE_LABELS),
        "@TurnVisibleEnds = [@TurnVisibleQuietEnds @TurnVisibleCaptureEnds];",
        "@TurnMoveMarks = [@TurnMoveCodes @TurnMoveOrdinals @TurnProbeOrdinals @TurnVisibleHeads @TurnVisibleQuals @TurnVisibleNotes @TurnVisibleCastles @TurnVisibleEnds @TurnVisiblePromotions];",
        single_lookup("turnShowQuietEnd", "@TurnMoveToCodes", "@TurnVisibleQuietEnds"),
        single_lookup("turnShowCaptureEnd", "@TurnMoveToCodes", "@TurnVisibleCaptureEnds"),
        single_lookup("turnShowHead", "@TurnMoveHeadCodes", "@TurnVisibleHeads"),
        single_lookup("turnShowQualifier", "@TurnMoveQualCodes", "@TurnVisibleQuals"),
        single_lookup("turnShowNote", "@TurnMoveNoteCodes", "@TurnVisibleNotes"),
        single_lookup("turnShowCastle", "@TurnMoveCastleCodes", "@TurnVisibleCastles"),
        single_lookup("turnShowPromotion", "@TurnMovePromotionCodes", "@TurnVisiblePromotions"),
    ]
    for category, texts in (("Head", HEAD_TEXT), ("Qual", QUAL_TEXT)):
        for width in sorted(set(map(len, texts.values()))):
            result.append(_class(f"TurnVisible{category}{width}",
                                 (_label(raw) for raw, text in texts.items() if len(text) == width)))
    for i, ordinal in enumerate(PROBE_ORDINALS):
        sources = FORCING_FROM if i < FORCING_PROBES else FROM
        result += named_lookup(f"turnMoveAssign{i:02}", [
            f"    sub {code} by {ordinal} {code};" for code in sources
        ], extension=False)
    for index, file in enumerate(FILES):
        result.append(_class(f"TurnMoveFromFile{file.upper()}", FROM[index::8]))
        result += named_lookup(f"turnMoveDefaultFile{file.upper()}", [
            f"    sub {head} by {head} {QUALIFIERS[file]};"
            for head in (HEADS["P", True], EXPLICIT_PAWN_CAPTURE)
        ], extension=False)
    result += named_lookup("turnMoveDefaultQualifier", [
        f"    sub {code} by {code} {QUALIFIERS[None]};" for code in HEAD_TEXT
    ], extension=False)
    return result


def numbering():
    """Reserve probes for checks as well as ordinary source candidates."""
    result = []
    for kind, sources, start, stop in (
        ("Forcing", "@TurnForcingFrom", 0, FORCING_PROBES),
        ("Regular", "@TurnMoveFromCodes", FORCING_PROBES, len(PROBE_ORDINALS)),
    ):
        anchors = ("@TurnMoveAnchorPanels", *(f"{ordinal} {sources}" for ordinal in PROBE_ORDINALS[start:stop - 1]))
        result += named_lookup(f"turnNumber{kind}Moves", [
            f"    sub {anchor} {sources}' lookup turnMoveAssign{i:02};"
            for i, anchor in enumerate(anchors, start)
        ], lookup_flag=f"UseMarkFilteringSet @Turn{kind}Starts", extension=False)
    return result + named_lookup("turnNormalizeForcingOrigins", [
        "    sub @TurnForcingFrom by @TurnMoveFromCodes;",
    ], extension=False)


def program():
    """Render the numbered records and hide every remaining piece of move data."""
    stem = "@TurnMoveOrdinals @TurnMoveFromCodes"
    flags = "UseMarkFilteringSet @TurnMoveMarks"
    return [
        *named_lookup("turnMoveJoinPromotionNote", [
            f"    sub {NOTES[note]} {PROMOTIONS[piece]} by {glyph};"
            for (piece, note), glyph in PROMOTION_ANNOTATED.items()
        ], extension=False),
        *named_lookup("turnMoveFillQualifiers", [
            *(f"    sub @TurnMoveOrdinals @TurnMoveFromFile{file.upper()} @TurnMovePawnCaptureHeads'"
              f" lookup turnMoveDefaultFile{file.upper()} @TurnMoveToCodes;" for file in FILES),
            f"    sub {stem} @TurnMoveHeadCodes' lookup turnMoveDefaultQualifier @TurnMoveToCodes;",
        ], lookup_flag=flags, extension=False),
        *named_lookup("turnMoveShowEnds", [
            f"    sub {stem} @TurnMove{kind}Heads @TurnMoveQualCodes @TurnMoveToCodes' lookup turnShow{kind}End;"
            for kind in ("Quiet", "Capture")
        ], lookup_flag=flags, extension=False),
        *named_lookup("turnMoveShowFields", [
            f"    sub {stem} @TurnMoveHeadCodes' lookup turnShowHead @TurnMoveQualCodes @TurnVisibleEnds;",
            f"    sub {stem} @TurnVisibleHeads @TurnMoveQualCodes' lookup turnShowQualifier @TurnVisibleEnds;",
            f"    sub {stem} @TurnVisibleHeads @TurnVisibleQuals @TurnVisibleEnds @TurnMoveNoteCodes' lookup turnShowNote;",
            f"    sub {stem} @TurnVisibleHeads @TurnVisibleQuals @TurnVisibleEnds @TurnMovePromotionCodes' lookup turnShowPromotion;",
        ], lookup_flag=flags, extension=False),
        *named_lookup("turnMoveShowCastles", [
            f"    sub {stem} @TurnMoveCastleCodes' lookup turnShowCastle @TurnMoveToCodes;",
            f"    sub {stem} @TurnVisibleCastles @TurnMoveToCodes @TurnMoveNoteCodes' lookup turnShowNote;",
        ], lookup_flag=flags, extension=False),
        *named_lookup("turnMoveTrim", ["    sub @TurnMoveCodes by NULL;"], extension=False),
    ]


def positioning():
    """Lay out variable-length notation in fixed character cells."""
    lines = ["feature mark {", "  lookup turnMovePlace useExtension {",
             "    lookupflag UseMarkFilteringSet @TurnMoveMarks;"]
    for i, ordinal in enumerate(ORDINALS):
        row, column = divmod(i, 2)
        x = HISTORY_FOOTER_X + column * TURN_SHORTLIST_X_STEP - HISTORY_ADVANCE
        y = TURN_SHORTLIST_Y - row * TURN_SHORTLIST_Y_STEP

        def offset(length):
            return f"<{x + CELL * length} {y} 0 0>"

        lines.append(f"    pos {ordinal} @TurnVisibleHeads' {offset(0)};")
        lines.append(f"    pos {ordinal} @TurnVisibleCastles' {offset(0)};")
        for glyph, text in CASTLE_TEXT.items():
            lines.append(f"    pos {ordinal} {_label(glyph)} @TurnVisibleNotes' {offset(len(text))};")
        for head in (0, 1):
            head_stem = f"{ordinal} @TurnVisibleHead{head}"
            lines.append(f"    pos {head_stem} @TurnVisibleQuals' {offset(head)};")
            for qualifier in (0, 1, 2):
                stem = f"{head_stem} @TurnVisibleQual{qualifier}"
                total = head + qualifier
                lines.append(f"    pos {stem} @TurnVisibleEnds' {offset(total)};")
                for kind, endpoint_width in (("Quiet", 2), ("Capture", 3)):
                    lines.append(f"    pos {stem} @TurnVisible{kind}Ends @TurnVisibleNotes' {offset(total + endpoint_width)};")
                    lines.append(f"    pos {stem} @TurnVisible{kind}Ends @TurnVisiblePromotions' {offset(total + endpoint_width)};")
    return [*lines, "  } turnMovePlace;", "} mark;"]


def glyphs():
    """Yield the input record and vector notation marks with zero advance."""
    yield from ((glyph, None, 0) for glyph in (*FROM, *FORCING_FROM, *TO, *PROBE_ORDINALS, *ORDINALS,
                                             *HEAD_TEXT, *QUAL_TEXT, *NOTE_TEXT, *CASTLE_TEXT, *PROMOTION_TEXT))
    for glyph, text in VISIBLE_TEXT.items():
        path = Path()
        for i, character in enumerate(text):
            width = text_width(character, TEXT_SIZE, weight="semibold")
            write_text(path, character, i * CELL + (CELL - width) / 2, 0, TEXT_SIZE, weight="semibold")
        yield glyph, path if text else None, 0
