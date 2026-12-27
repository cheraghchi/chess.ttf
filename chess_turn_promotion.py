# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Keep promotion variants in the existing bounded shortlist probes."""

from dataclasses import dataclass

from board_geom import SIDE, SLOTS, at, axis_between, group, name, named_lookup, rule, shifted, single_lookup
import chess_turn_display as display
import chess_turn_geom as geometry
import chess_turn_threat as threat


@dataclass(frozen=True)
class Choice:
    origin: int
    target: int
    pawn: str
    direction: int

    @property
    def mark(self):
        return f"turnPromotionChoice{self.origin:02}{self.target:02}"

    @property
    def capture(self):
        return self.direction != 0


def _choices():
    for start, step, pawn in ((SLOTS - 2 * SIDE, 1, "P"), (SIDE, -1, "p")):
        for origin in range(start, start + SIDE):
            for direction in (-1, 0, 1):
                target = shifted(origin, direction, step)
                if target is not None:
                    yield Choice(origin, target, pawn, direction)


CHOICES = tuple(_choices())
FOCUSED = {piece: f"turnPromotionFocused{piece}" for piece in display.PROMOTION_PIECES}


def glyphs():
    yield from ((glyph, None, 0) for glyph in (*FOCUSED.values(), *(choice.mark for choice in CHOICES)))


def _source_states(choice):
    return geometry.ORIGIN, geometry.PINS[axis_between(choice.origin, choice.target)]


def _lookup(choice, stage):
    return f"turnPromotion{stage}{choice.origin:02}{choice.target:02}"


def definitions(panels):
    from chess_turn_rank import POSITION

    result = [
        f"@TurnPromotionChoices = {group(choice.mark for choice in CHOICES)};",
        f"@TurnPromotionFocused = {group(FOCUSED.values())};",
        "@TurnPromotionMarks = [@TurnPromotionChoices @TurnPromotionFocused];",
        single_lookup("turnPromotionFocus", "@TurnMovePromotionBase", "@TurnPromotionFocused"),
        single_lookup("turnPromotionUnfocus", "@TurnPromotionFocused", "@TurnMovePromotionBase"),
    ]
    for choice in CHOICES:
        result += named_lookup(_lookup(choice, "Mark"), [
            f"    sub {glyph} by {glyph} {choice.mark};"
            for state in _source_states(choice)
            for glyph in (name(state, choice.origin, choice.pawn),)
        ], extension=False)
        for tier, from_codes in (("Forcing", display.FORCING_FROM), ("Regular", display.FROM)):
            fields = (POSITION[0], from_codes[choice.origin], display.HEADS["P", choice.capture],
                      display.TO[choice.target])
            records = " ".join(" ".join((*fields, display.PROMOTIONS[piece])) for piece in display.PROMOTION_PIECES)
            result += named_lookup(_lookup(choice, tier), [
                f"    sub {panel} by {panel} {records};" for panel in panels
            ], extension=False)
    return result


def find_choices():
    result = []
    for direction, label in ((-1, "Left"), (0, "Advance"), (1, "Right")):
        entries = []
        for choice in CHOICES:
            if choice.direction != direction:
                continue
            white = choice.pawn == "P"
            targets = ("pnbrq" if white else "PNBRQ") if choice.capture else "."
            conditions = {
                choice.origin: at(choice.origin, choice.pawn, _source_states(choice)),
                choice.target: at(choice.target, targets, (threat.SAFE[white],)),
            }
            entries.append(rule(conditions, choice.origin, lookup=_lookup(choice, "Mark")))
        result += named_lookup(f"turnPromotionFind{label}", entries,
                               lookup_flag="UseMarkFilteringSet @Board", extension=False)
    return result


def turn_choices():
    # Each chosen destination keeps all four replacements in the probe budget.
    # One group uses forcing slots and up to two use regular slots.
    result = []
    for i, tier in enumerate(("Forcing", "Regular", "Regular")):
        previous = "@TurnPromotionChoices " * i
        result += named_lookup(f"turnPromotionChoose{i}", [
            f"    sub @TurnMoveAnchorPanels' lookup {_lookup(choice, tier)} {previous}{choice.mark};"
            for choice in CHOICES
        ], lookup_flag="UseMarkFilteringSet @TurnPromotionChoices", extension=False)
    return result + named_lookup("turnPromotionClearChoices", ["    sub @TurnPromotionChoices by NULL;"], extension=False)
