# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Reuse the position diagnostics to look for mate in checking suggestions."""

from itertools import chain

import board_attack
import board_defense
from board_geom import LINES, PIECES, SLOTS, at, board_class, group, name, named_lookup, single_lookup
import chess_turn_display as display

PENDING = "turnMatePending"
SINGLE = "turnMateSingle"
DOUBLE = "turnMateDouble"
REJECTED = "turnMateRejected"
CONFIRMED = "turnMateConfirmed"
PROVED = "turnMateProved"
ANCHORS = (PENDING, SINGLE, DOUBLE, REJECTED, CONFIRMED)
LIFT_BACKUPS = tuple(name("turnMateLiftBackup", square, piece)
                     for square in range(SLOTS) for piece in PIECES[1:])


def glyphs():
    yield from ((glyph, None, 0) for glyph in (*ANCHORS, PROVED, *LIFT_BACKUPS))


def definitions(panels):
    clear_lift = []
    restore_lift = []
    for square in range(SLOTS):
        vacancy = name("tile", square, ".")
        for piece in PIECES[1:]:
            occupied = name("sanLift", square, piece)
            backup = name("turnMateLiftBackup", square, piece)
            clear_lift.append(f"    sub {occupied} by {vacancy} {backup};")
            restore_lift.append(f"    sub {vacancy} {backup} by {occupied};")

    return [
        f"@TurnMatePanels = {group(panels)};",
        f"@TurnMateAnchors = {group(ANCHORS)};",
        f"@TurnMateMarks = [@TurnMateAnchors {PROVED} {' '.join(LIFT_BACKUPS)}];",
        "@TurnMateBoardScan = [@TurnMateAnchors @Board];",
        "@TurnMateCreate = [@SanSafetyBadWatch];",
        "@TurnMateActivate = [@TurnMateAnchors @SanSafetyBadWatch];",
        "@TurnMateVacate = [@TurnMateAnchors @SANLifted];",
        "@TurnMateFlights = [@TurnMateAnchors @AttackEitherFlight];",
        "@TurnMateCheckers = [@TurnMateAnchors @AttackCheckers];",
        "@TurnMateReplies = [@TurnMateAnchors @ReplySquares];",
        "@TurnMateSignal = [@TurnMateAnchors @TurnCheckDestinations];",
        "@TurnMateEp = [@TurnMateAnchors @SANLifted @TurnCheckDestinations];",
        f"@TurnMateScores = [@TurnRankScores @TurnMoveNoteCodes {PROVED}];",
        *named_lookup("turnMateInsert", [
            f"    sub {panel} by {panel} {PENDING};" for panel in panels
        ], extension=False),
        *named_lookup("turnMateVacate", clear_lift, extension=False),
        *named_lookup("turnMateRestoreLift", restore_lift, extension=False),
        single_lookup("turnMateActivateKing", "@SanSafetyBadWatch",
                      board_class(("active",), "Kk")),
        single_lookup("turnMateRestoreKing", board_class(("active",), "Kk"),
                      "@SanSafetyBadWatch"),
        *named_lookup("turnMateAppend", [
            f"    sub {square} by {square} {PROVED};"
            for square in (f"turnCheckDestination{i:02}" for i in range(SLOTS))
        ], extension=False),
    ]


def _scan(label, anchor, lookups):
    """Call the square-specific diagnostics on a single, anchored board."""
    last = SLOTS - 1
    penultimate = last - 1
    filter_flag = "UseMarkFilteringSet @TurnMateBoardScan"
    lookups = [list(calls) for calls in lookups]
    # A glyph matcher accepts up to 64 inputs in HarfBuzz. Use a two-input
    # nested rule at the penultimate square to reach the last square.
    tail = label + "Tail"
    previous = " ".join((anchor, *(f"@Sq{square:02}" for square in range(penultimate))))
    tail_calls = " ".join(f"lookup {lookup}" for lookup in lookups[last])
    tail_rules = named_lookup(tail, [
        f"    sub {previous} @Sq{penultimate:02}' @Sq{last:02}' {tail_calls};",
    ], lookup_flag=filter_flag, extension=False)
    lookups[penultimate].append(tail)
    cells = (
        f"@Sq{square:02}' {' '.join(f'lookup {lookup}' for lookup in lookups[square])}"
        for square in range(last)
    )
    return [
        *tail_rules,
        *named_lookup(label, [f"    sub {anchor}' {' '.join(cells)};"],
                      lookup_flag=filter_flag, extension=False),
    ]


def _per_attack_lane(prefix, final=()):
    lanes = [squares for _, squares in board_attack._lanes()]
    return [
        tuple(chain((f"{prefix}{lane:02}" for lane, squares in enumerate(lanes)
                     if square in squares), final))
        for square in range(SLOTS)
    ]


def _per_defense_axis(prefix, rules):
    axes = dict.fromkeys(axis for axis, _ in rules)
    return [
        tuple(f"{prefix}{axis or 'Jump'}" for axis in axes
              if axis is None or square in LINES[axis])
        for square in range(SLOTS)
    ]


def _ep_sensitive():
    for source_rank, dest_rank, pawn in ((1, 3, "P"), (6, 4, "p")):
        for file in range(8):
            source = name("sanLift", source_rank * 8 + file, pawn)
            target = f"turnCheckDestination{dest_rank * 8 + file:02}"
            yield f"    sub {PENDING}' {source} {target} by {REJECTED};"
            yield f"    sub {PENDING}' {target} {source} by {REJECTED};"


SHARED_PASSES = (
    "SkipEp", "Activate", "Prepare", "Flights", "Unsafe", "CheckFlights", "ClearFlights",
    "Checkers", "CountCheckers", "Blocks", "Pins", "Replies", "Decide",
    "Restore", "ResetOrigin", "Signal", "End",
)


def shared_program():
    """Register nested passes after the ordinary checking geometry is declared."""
    return [
        *named_lookup("turnMateSkipEp", _ep_sensitive(),
                      lookup_flag="UseMarkFilteringSet @TurnMateEp", extension=False),
        *named_lookup("turnMateActivate", [
            f"    sub {PENDING}' @SanSafetyBadWatch' lookup turnMateActivateKing;",
        ], lookup_flag="UseMarkFilteringSet @TurnMateActivate", extension=False),
        *named_lookup("turnMatePrepare", [
            f"    sub {PENDING}' @SANLifted' lookup turnMateVacate;",
        ], lookup_flag="UseMarkFilteringSet @TurnMateVacate", extension=False),
        *_scan("turnMateFlights", PENDING, _per_attack_lane("attackMarkFlight")),
        *_scan("turnMateUnsafe", PENDING,
               _per_attack_lane("attackMarkUnsafe", ("attackKnightDestinations",))),
        *named_lookup("turnMateCheckFlights", [
            f"    sub {PENDING}' @AttackEitherFlight by {REJECTED};",
        ], lookup_flag="UseMarkFilteringSet @TurnMateFlights", extension=False),
        *_scan("turnMateClearFlights", "@TurnMateAnchors", [("attackResetCandidates",)] * SLOTS),
        *_scan("turnMateCheckers", PENDING,
               _per_attack_lane("attackMarkCheckers", ("attackKnightCheckers",))),
        *named_lookup("turnMateCountCheckers", [
            f"    sub {PENDING}' @AttackCheckers @AttackCheckers by {DOUBLE};",
            f"    sub {PENDING}' @AttackCheckers by {SINGLE};",
        ], lookup_flag="UseMarkFilteringSet @TurnMateCheckers", extension=False),
        *_scan("turnMateBlocks", SINGLE,
               _per_defense_axis("findBlockSquares", board_defense.mark_blocks())),
        *_scan("turnMatePins", SINGLE,
               _per_defense_axis("findPinnedDefenders", board_defense.mark_pins())),
        *_scan("turnMateReplies", SINGLE,
               _per_defense_axis("findOrdinaryReplies", board_defense.reply_rules())),
        *named_lookup("turnMateDecide", [
            f"    ignore sub {SINGLE}' @ReplySquares;",
            f"    sub [{SINGLE} {DOUBLE}]' by {CONFIRMED};",
        ], lookup_flag="UseMarkFilteringSet @TurnMateReplies", extension=False),
        *_scan("turnMateRestore", "@TurnMateAnchors",
               [("turnMateRestoreKing", "restoreAnalyzedBoard")] * SLOTS),
        *_scan("turnMateResetOrigin", "@TurnMateAnchors", [("turnMateRestoreLift",)] * SLOTS),
        *named_lookup("turnMateSignal", [
            f"    sub {CONFIRMED}' @TurnCheckDestinations' lookup turnMateAppend;",
        ], lookup_flag="UseMarkFilteringSet @TurnMateSignal", extension=False),
        *named_lookup("turnMateEnd", ["    sub @TurnMateAnchors by NULL;"], extension=False),
    ]


def stages():
    passes = " ".join(f"lookup turnMate{step}" for step in SHARED_PASSES)
    return (
        ("MateBegin", ["    sub @TurnMatePanels' lookup turnMateInsert @SanSafetyBadWatch;"],
         "UseMarkFilteringSet @TurnMateCreate"),
        ("MateProbe", [f"    sub {PENDING}' {passes};"], "0"),
    )


def promote_stages():
    check = display.NOTES["+"]
    mate = display.NOTES["#"]
    return (
        ("MateRank", [
            f"    sub @TurnRankScores' {check} {PROVED} by turnRankScoreMate;",
            f"    sub {check}' {PROVED} by {mate};",
        ], "UseMarkFilteringSet @TurnMateScores"),
        ("MateClear", [f"    sub {PROVED} by NULL;"], "0"),
    )
