# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Probe final-position en passant rights for hints and mate detection."""

from dataclasses import dataclass

from board_geom import SLOTS, board_class, group, name, named_lookup, shifted, single_lookup
from chess_last_move import active


@dataclass(frozen=True)
class Choice:
    side: str
    source: int
    victim: int
    target: int

    @property
    def queue(self):
        return f"queue{self.side}EP"

    @property
    def trial(self):
        return f"epQueryTrial{self.side}"

    @property
    def pawn(self):
        return "P" if self.side == "W" else "p"

    @property
    def opponent(self):
        return self.pawn.swapcase()

    @property
    def mark(self):
        return f"epQueryChoice{self.source:02}{self.target:02}"


def _choices(direction):
    for side, rank, step in (("W", 4, 1), ("B", 3, -1)):
        for victim in range(rank * 8, (rank + 1) * 8):
            source = shifted(victim, direction, 0)
            if source is not None:
                yield Choice(side, source, victim, victim + 8 * step)


BY_DIRECTION = tuple(tuple(_choices(direction)) for direction in (-1, 1))
CHOICES = tuple(choice for direction in BY_DIRECTION for choice in direction)
TRIALS = ("epQueryTrialW", "epQueryTrialB")
VICTIMS = {choice.victim: choice.opponent for choice in CHOICES}


def _pending(square):
    return f"epQueryPending{square:02}"


def focused(square):
    return f"epQueryFocused{square:02}"


def _backup(square):
    return f"epQueryBackup{square:02}"


def glyphs():
    marks = (*TRIALS, *(choice.mark for choice in CHOICES),
             *(mark(square) for mark in (_pending, focused, _backup) for square in VICTIMS))
    yield from ((glyph, None, 0) for glyph in marks)


def _keep(choice):
    return f"epQueryKeep{choice.source:02}{choice.target:02}"


def definitions():
    return [
        f"@EpQueryChoices = {group(choice.mark for choice in CHOICES)};",
        f"@EpQueryPending = {group(_pending(square) for square in VICTIMS)};",
        f"@EpQueryFocused = {group(focused(square) for square in VICTIMS)};",
        f"@EpQueryBackups = {group(_backup(square) for square in VICTIMS)};",
        f"@EpQueryVacancies = {group(name('tile', square, '.') for square in VICTIMS)};",
        "@EpQueryMarks = [@EpQueryChoices @EpQueryPending @EpQueryFocused @EpQueryBackups];",
        # A double push starts outside these ranks, so its origin highlight
        # will not be seen by either lookup.
        f"@EpQueryLastLanding = {group(active(square) for square in range(24, 40))};",
        "@EpQueryScan = [@Board @EpQueryLastLanding];",
        single_lookup("epQueryLift", board_class(("tile",), "Pp"), board_class(("sanLift",), "Pp")),
        single_lookup("epQueryPut", board_class(("tile",), "."), board_class(("sanPut",), ".")),
        single_lookup("epQueryTentative", "[queueWEP queueBEP]", group(TRIALS)),
        single_lookup("epQueryFocusVictim", "@EpQueryPending", "@EpQueryFocused"),
        *named_lookup("epQueryVacateVictim", [
            f"    sub {name('tile', square, pawn)} by {name('tile', square, '.')} {_backup(square)};"
            for square, pawn in VICTIMS.items()
        ], extension=False),
        *named_lookup("epQueryRestoreVictim", [
            f"    sub {name('tile', square, '.')} {_backup(square)} by {name('tile', square, pawn)};"
            for square, pawn in VICTIMS.items()
        ], extension=False),
        *named_lookup("epQueryClearFocus", ["    sub @EpQueryFocused by NULL;"], extension=False),
        *(line for choice in CHOICES for line in named_lookup(_keep(choice), [
            f"    sub {choice.trial} by {choice.mark} {choice.queue};",
        ], extension=False)),
    ]


def _select(choice):
    conditions = {
        choice.source: (name("tile", choice.source, choice.pawn), "epQueryLift"),
        choice.victim: (name("tile", choice.victim, choice.opponent), "epQueryLift"),
        choice.target: (name("tile", choice.target, "."), "epQueryPut"),
    }
    words = []
    for square in range(min(conditions), SLOTS):
        glyph, lookup = conditions.get(square, (f"@Sq{square:02}", None))
        words.append(f"{glyph}' lookup {lookup}" if lookup else f"{glyph}'")
        if square == choice.victim:
            words.append(f"{active(square)}'")
    words.append(f"{choice.queue}' lookup epQueryTentative")
    return f"    sub {' '.join(words)};"


def program():
    from chess_draw import recover_en_passant

    result = recover_en_passant()
    watch = []
    for side, friend, enemy, king in (("W", "White", "Black", "K"), ("B", "Black", "White", "k")):
        watched = board_class(("sanWatch",), king)
        watch.extend([
            f"    sub @SAN{friend}King' @SAN{enemy}King epQueryTrial{side} by {watched};",
            f"    sub @SAN{friend}King' epQueryTrial{side} by {watched};",
        ])
    for i, choices in enumerate(BY_DIRECTION):
        result += [
            *named_lookup(f"epQuerySelect{i}", (_select(choice) for choice in choices),
                          lookup_flag="UseMarkFilteringSet @EpQueryScan"),
            *named_lookup(f"epQueryWatch{i}", watch, lookup_flag="UseMarkFilteringSet @SANBothKings", extension=False),
            *named_lookup(f"epQuerySafety{i}", ["    sub @SANSafetyInput' lookup sanSharedSafety;"], extension=False),
            *named_lookup(f"epQueryReject{i}", [
                "    sub @SanSafetyBadWatch epQueryTrialW' by queueWEP;",
                "    sub @SanSafetyBadWatch epQueryTrialB' by queueBEP;",
            ], lookup_flag="UseMarkFilteringSet @SanSafetyBadWatch", extension=False),
            *named_lookup(f"epQueryRestore{i}", ["    sub @SANScratch' lookup sanSharedRestore;"], extension=False),
            *named_lookup(f"epQueryAccept{i}", [
                f"    sub {active(choice.victim)} {choice.trial}' lookup {_keep(choice)};"
                for choice in choices
            ], lookup_flag="UseMarkFilteringSet @EpQueryLastLanding", extension=False),
        ]
    return result


def check_reply():
    return named_lookup("epQueryCheckReply", [
        "    sub [panelSingle panelDouble]' @EpQueryChoices by panelCheck;",
    ], lookup_flag="UseMarkFilteringSet @EpQueryChoices", extension=False)


def clear_choices():
    return named_lookup("epQueryClearChoices", ["    sub @EpQueryChoices by NULL;"], extension=False)


def turn_definitions(panels):
    import chess_turn_rank as rank
    import chess_turn_display as display

    result = []
    for choice in CHOICES:
        fields = (rank.development(choice.pawn, choice.source, choice.target),
                  display.FORCING_FROM[choice.source], display.HEADS["P", True],
                  display.TO[choice.target], _pending(choice.victim))
        result += named_lookup(_turn_record(choice), [
            f"    sub {panel} by {panel} {' '.join(fields)};" for panel in panels
        ], extension=False)
    return result


def _turn_record(choice):
    return f"epQueryTurnRecord{choice.source:02}{choice.target:02}"


def turn_choices():
    """Reserve room to probe a legal en passant capture in the forcing pool."""
    result = []
    for i, choices in enumerate(BY_DIRECTION):
        result += named_lookup(f"epQueryTurnChoices{i}", [
            f"    sub @TurnMoveAnchorPanels' lookup {_turn_record(choice)} {before}{choice.mark} {after}@Queue @TurnQueries;"
            for choice in choices
            for before, after in (("", ""), ("@EpQueryChoices ", ""), ("", "@EpQueryChoices "))
        ], lookup_flag="UseMarkFilteringSet @EpQueryChoices", extension=False)
    return result
