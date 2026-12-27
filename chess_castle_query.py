# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Check and render castling in the two ordinary hint queries."""

from board_geom import group, name, named_lookup, single_lookup
from chess_castle import BACK_RANKS, CASTLES, _board_context
import chess_legal_display as squares
import chess_turn_display as display

CHOICES = {castle: "castleHintChoice" + castle.key for castle in CASTLES}
PENDING = {castle: "castleHintPending" + castle.key for castle in CASTLES}
FOCUSED = {castle: "castleHintFocused" + castle.key for castle in CASTLES}


def glyphs():
    yield from ((glyph, None, 0) for marks in (CHOICES, PENDING, FOCUSED) for glyph in marks.values())


def definitions(panels):
    from chess_turn_rank import POSITION

    result = [
        f"@CastleHintChoices = {group(CHOICES.values())};",
        f"@CastleHintPending = {group(PENDING.values())};",
        f"@CastleHintFocused = {group(FOCUSED.values())};",
        "@CastleHintMarks = [@CastleHintChoices @CastleHintPending @CastleHintFocused];",
        "@CastleHintPath = [@CastleBackRanks @CastleRights];",
        "@CastleHintRookScan = [@CastleBackRanks @CastleHintFocused];",
        single_lookup("castleHintFocus", "@CastleHintPending", "@CastleHintFocused"),
        single_lookup("castleHintUnfocus", "@CastleHintFocused", "@CastleHintPending"),
    ]
    for castle in CASTLES:
        result += named_lookup("castleHintTry" + castle.key, [
            f"    sub {queue} by {castle.trial} {queue};"
            for queue in ("queue" + castle.side, "queue" + castle.side + "EP")
        ], extension=False)
        fields = (POSITION[2], display.FORCING_FROM[castle.king], display.CASTLE_HEADS[castle.short],
                  display.TO[castle.landing], PENDING[castle])
        result += named_lookup("castleHintRecord" + castle.key, [
            f"    sub {panel} by {panel} {' '.join(fields)};" for panel in panels
        ], extension=False)
    for undo, phase in ((False, "Place"), (True, "Restore")):
        contexts = []
        for castle in CASTLES:
            old, new = (castle.transit, castle.rook) if undo else (castle.rook, castle.transit)
            occupied = name("tile", old, castle.rook_piece)
            vacancy = name("tile", new, ".")
            mover = "castleHintRook" + phase + castle.key
            result += named_lookup(mover, [
                f"    sub {occupied} by {name('tile', old, '.')};",
                f"    sub {vacancy} by {name('tile', new, castle.rook_piece)};",
            ], extension=False)
            known = {BACK_RANKS[0]: "@Sq00", old: occupied, new: vacancy}
            layout = _board_context(known, 0, {old: mover, new: mover})
            contexts.append(f"    sub {FOCUSED[castle]}' {layout};")
        result += named_lookup("castleHint" + phase + "Rooks", contexts,
                               lookup_flag="UseMarkFilteringSet @CastleHintRookScan", extension=False)
    return result


def program():
    """Run the replay's king-path checks without consuming the queue or rights."""
    result = []
    for wing, short in (("Short", True), ("Long", False)):
        castles = tuple(castle for castle in CASTLES if castle.short == short)
        rules = []
        for castle in castles:
            known = {castle.king: name("tile", castle.king, castle.king_piece),
                     castle.rook: name("tile", castle.rook, castle.rook_piece),
                     **{i: name("tile", i, ".") for i in castle.corridor}}
            path = (castle.king, castle.transit, castle.landing)
            context = _board_context(known, min(path), dict.fromkeys(path, "castleMarkKingPath"))
            queue = "@WhiteQueue" if castle.side == "W" else "@BlackQueue"
            rules.append(f"    sub {context} @CastleAllows{castle.key}' {queue}' lookup castleHintTry{castle.key}"
                         f" [turnQuery hintQuery{castle.king:02}];")
        result += named_lookup(f"castleHintProbe{wing}", rules,
                               lookup_flag="UseMarkFilteringSet @CastleHintPath", extension=False)
        result += named_lookup(f"castleHintSafety{wing}", ["    sub @SANSafetyInput' lookup sanSharedSafety;"], extension=False)
        result += named_lookup(f"castleHintReject{wing}", [
            f"    sub @SANBadKing {group(castle.trial for castle in castles)}' by NULL;",
        ], lookup_flag="UseMarkFilteringSet @SANBadKing", extension=False)
        result += named_lookup(f"castleHintRestore{wing}", ["    sub @SANScratch' lookup sanSharedRestore;"], extension=False)
        result += named_lookup(f"castleHintAllow{wing}", [
            f"    sub {castle.trial} by {CHOICES[castle]};" for castle in castles
        ], extension=False)
    return result


def turn_choices():
    result = []
    for wing, short in (("Long", False), ("Short", True)):
        result += named_lookup(f"turnIncludeCastle{wing}", [
            f"    sub @TurnMoveAnchorPanels' lookup castleHintRecord{castle.key}"
            f" {before}{CHOICES[castle]} {after}@Queue turnQuery;"
            for castle in CASTLES if castle.short == short
            for before, after in (("", ""), ("@CastleHintChoices ", ""), ("", "@CastleHintChoices "))
        ], lookup_flag="UseMarkFilteringSet @CastleHintChoices", extension=False)
    return result


def square_choices():
    return [
        *named_lookup("hintEmitCastles", [
            f"    sub {choice}' {later}@Queue hintKing{castle.king:02} by {squares.CODES[castle.landing]};"
            for castle, choice in CHOICES.items() for later in ("", "@CastleHintChoices ")
        ], lookup_flag="UseMarkFilteringSet @CastleHintChoices", extension=False),
        *named_lookup("castleHintClearChoices", ["    sub @CastleHintChoices by NULL;"], extension=False),
    ]


def clear_pending():
    return named_lookup("castleHintClearPending", ["    sub @CastleHintPending by NULL;"], extension=False)
