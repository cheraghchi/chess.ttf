"""Lay out legal destination squares with OpenType substitutions and positioning."""

from pathops import Path

from board_art import HISTORY_ADVANCE, HISTORY_FOOTER_X
from board_geom import SLOTS, named_lookup
from chess_type import write_text

# A queen has the largest possible destination list for one selected piece.
MAX_DESTINATIONS = 27
DESTINATION_COLUMNS = 4
DESTINATION_X_STEP = 392
DESTINATION_Y_STEP = 180
DESTINATION_Y = 1498
DESTINATION_SIZE = 145
PANELS = ("panelHints", "flippanelHints")
CODES = tuple(f"hintCode{index:02}" for index in range(SLOTS))
LABELS = tuple(f"hintLabel{index:02}" for index in range(SLOTS))
ORDINALS = tuple(f"hintOrdinal{index:02}" for index in range(MAX_DESTINATIONS))


def definitions():
    """Declare mark classes and each slot's nested substitution."""
    lines = [
        f"@HintListPanels = [{' '.join(PANELS)}];",
        f"@HintListCodes = [{' '.join(CODES)}];",
        f"@HintListOrdinals = [{' '.join(ORDINALS)}];",
        f"@HintListLabels = [{' '.join(LABELS)}];",
        "@HintListScan = [@HintListCodes @HintListOrdinals];",
        "@HintListMarks = [@HintListScan @HintListLabels];",
    ]
    for index, ordinal in enumerate(ORDINALS):
        lines += named_lookup(f"hintAssign{index:02}", [
            f"    sub {code} by {ordinal} {label};"
            for code, label in zip(CODES, LABELS)
        ], extension=False)
    return lines


def program():
    """Assign successive destinations a list slot, skipping the board tiles."""
    anchors = ("@HintListPanels", *ORDINALS[:-1])
    return named_lookup("hintEnumerate", [
        f"    sub {anchor} @HintListCodes' lookup hintAssign{index:02};"
        for index, anchor in enumerate(anchors)
    ], lookup_flag="UseMarkFilteringSet @HintListScan", extension=False)


def positioning():
    """Place the outlined square labels in rows within the query panel."""
    lines = ["feature mark {", "  lookup hintPlaceLabels useExtension {", "    lookupflag 0;"]
    for index, ordinal in enumerate(ORDINALS):
        row, column = divmod(index, DESTINATION_COLUMNS)
        x = HISTORY_FOOTER_X + DESTINATION_X_STEP * column - HISTORY_ADVANCE
        y = DESTINATION_Y - DESTINATION_Y_STEP * row
        lines.append(f"    pos {ordinal} @HintListLabels' <{x} {y} 0 0>;")
    return [*lines, "  } hintPlaceLabels;", "} mark;"]


def glyphs():
    """Yield zero-advance marks for destination labels and their list positions."""
    yield from ((name, None, 0) for name in CODES + ORDINALS)
    for index, label in enumerate(LABELS):
        rank, file = divmod(index, 8)
        path = Path()
        coordinate = chr(ord("a") + file) + str(rank + 1)
        write_text(path, coordinate, 0, 0, DESTINATION_SIZE, weight="semibold")
        yield label, path, 0
