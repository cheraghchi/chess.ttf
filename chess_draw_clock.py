"""Count half-moves made without a pawn move or a capture."""

from board_geom import group, named_lookup, single_lookup


TENS = tuple(f"drawClockTens{i:02}" for i in range(16))
UNITS = tuple(f"drawClockUnits{i}" for i in range(10))
STOPPED = ("sanDrawClockStopWhite", "sanDrawClockStopBlack")
PANELS = {
    "panelDrawClaim50": "50-MOVE CLAIM",
    "panelCheckDrawClaim50": "CHECK / 50-MOVE CLAIM",
    "panelDraw75": "75-MOVE DRAW",
}


def glyph_names():
    return (*TENS, *UNITS, *STOPPED)


def definitions():
    advance_tens = single_lookup("drawClockAdvanceTens", group(TENS[:-1]), group(TENS[1:]))
    advance_units = single_lookup("drawClockAdvanceUnits", group(UNITS), group((*UNITS[1:], UNITS[0])))
    return [
        f"@DrawClockTens = {group(TENS)};",
        f"@DrawClockUnits = {group(UNITS)};",
        "@DrawClockMarks = [@DrawClockTens @DrawClockUnits];",
        "@DrawClockResetMoves = [sanKind.P @SANCapture];",
        "@DrawClockQuietMoves = [sanKind.N sanKind.B sanKind.R sanKind.Q sanKind.K @CastleNotation];",
        single_lookup("drawClockResetTens", "@DrawClockTens", TENS[0]),
        single_lookup("drawClockResetUnits", "@DrawClockUnits", UNITS[0]),
        advance_tens,
        advance_units,
        *named_lookup("drawClockSeedPanel", [
            f"    sub panel by panel {TENS[0]} {UNITS[0]};",
        ], extension=False),
        *named_lookup("drawClockStopQueue", [
            f"    sub {TENS[-1]} {UNITS[0]} @SANWhiteQueue' by {STOPPED[0]};",
            f"    sub {TENS[-1]} {UNITS[0]} @SANBlackQueue' by {STOPPED[1]};",
        ], lookup_flag="UseMarkFilteringSet @DrawClockMarks", extension=False),
        *_update_definitions(),
    ]


def initialize():
    return named_lookup("drawClockSeed", [
        "    ignore sub panel' @DrawClockTens;",
        "    sub panel' lookup drawClockSeedPanel;",
    ], lookup_flag="UseMarkFilteringSet @DrawClockMarks", extension=False)


def stop_ready(stage):
    return named_lookup(f"drawClockStopReady{stage}", [
        "    sub @SANQueues' lookup drawClockStopQueue;",
    ], extension=False)


def _update_definitions():
    # Only the accepted move still has an unconsumed commit glyph. Score
    # marks, indexed board squares, and the rights marks are filtered out.
    return named_lookup("drawClockUpdateCommitted", [
        "    sub @DrawClockTens' lookup drawClockResetTens @DrawClockUnits' lookup drawClockResetUnits"
        " @SANCommit @DrawClockResetMoves;",
        f"    sub @DrawClockTens' lookup drawClockAdvanceTens {UNITS[-1]}' lookup drawClockAdvanceUnits"
        " @SANCommit @DrawClockQuietMoves;",
        "    sub @DrawClockTens' @DrawClockUnits' lookup drawClockAdvanceUnits @SANCommit @DrawClockQuietMoves;",
    ], lookup_flag="UseMarkFilteringSet @DrawClockMarks", extension=False)


def restore_queues():
    # A stopped game still needs its side to move for final diagnostics.
    return named_lookup("drawClockRestoreQueue", [
        f"    sub {group(STOPPED)} by [queueW queueB];",
    ], extension=False)


def automatic_result():
    # Checkmate has priority over the 75-move rule, so leave panelMate alone.
    return named_lookup("drawClockAutomaticResult", [
        f"    sub [panel panelCheck]' {TENS[-1]} {UNITS[0]} by panelDraw75;",
    ], lookup_flag="UseMarkFilteringSet @DrawClockMarks", extension=False)


def claim_and_cleanup():
    labels = (
        ("panel", "panelDrawClaim50"), ("panelCheck", "panelCheckDrawClaim50"),
        ("flippanel", "flippanelDrawClaim50"), ("flippanelCheck", "flippanelCheckDrawClaim50"),
    )
    qualified = group(TENS[10:15])
    return [
        *named_lookup("drawClockClaim", [
            f"    sub {panel}' {qualified} @DrawClockUnits by {claim};" for panel, claim in labels
        ], lookup_flag="UseMarkFilteringSet @DrawClockMarks", extension=False),
        *named_lookup("drawClockCleanup", ["    sub @DrawClockMarks by NULL;"], extension=False),
    ]
