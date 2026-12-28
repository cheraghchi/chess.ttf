# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Offer castling to the solo selector using the replay's king-path tests."""

from board_geom import group, name, named_lookup
from chess_castle import BACK_RANKS, CASTLES, _board_context
import chess_solo_prepare as prepare
import chess_turn_display as display
import chess_turn_rank as rank

WINNER_HEADS = {True: "soloWinnerCastleK", False: "soloWinnerCastleQ"}
SCORE = rank.BUCKETS[5]
WINGS = (("Long", False), ("Short", True))
PASSES = ("Probe", "Safety", "Reject", "Restore", "Publish", "Clean")
SEARCH_LOOKUPS = tuple(f"soloCastle{step}{wing}" for wing, _ in WINGS for step in PASSES)


def _lookup(label, rules, flag="0"):
    return named_lookup(label, rules, lookup_flag=flag, extension=False)


def _back_ranks(actions):
    """Stay in the same board and ignore the score and middle six ranks."""
    return " ".join(
        f"@Sq{square:02}'" + (f" lookup {actions[square]}" if square in actions else "")
        for square in BACK_RANKS
    )


def _probe(castle):
    """Mark the king's starting, crossing, and landing squares for safety."""
    king = name("tile", castle.king, castle.king_piece)
    rook = name("tile", castle.rook, castle.rook_piece)
    required = {castle.king: king, castle.rook: rook,
                **{square: name("tile", square, ".") for square in castle.corridor}}
    path = (castle.king, castle.transit, castle.landing)
    context = _board_context(required, min(path), dict.fromkeys(path, "castleMarkKingPath"))
    queue = "@SANWhiteQueue" if castle.side == "W" else "@SANBlackQueue"
    return (f"    sub {context} @CastleAllows{castle.key}'"
            f" {queue}' lookup soloCastleStart{castle.key};")


def _start_and_publish(castle):
    queues = (f"sanQueue{castle.side}", f"sanQueue{castle.side}EP")
    record = (rank.OPEN, SCORE, display.FROM[castle.king],
              display.CASTLE_HEADS[castle.short], display.TO[castle.landing])
    return [
        *_lookup(f"soloCastleStart{castle.key}", [
            f"    sub {queue} by {castle.trial} {queue};" for queue in queues
        ]),
        *_lookup(f"soloCastleRecord{castle.key}", [
            f"    sub {rank.OPEN} by {' '.join(record)};"
        ]),
    ]


def _wing(wing, castles):
    trials = group(castle.trial for castle in castles)
    starts = {min(castle.king, castle.transit, castle.landing): f"soloCastleMark{wing}"
              for castle in castles}
    watch = sorted({square for castle in castles
                    for square in (castle.king, castle.transit, castle.landing)})
    mark_flag = "UseMarkFilteringSet [@SoloSearches @CastleBackRanks @CastleRights]"
    board_flag = "UseMarkFilteringSet [@SoloSearches @CastleBackRanks]"
    return [
        *_lookup(f"soloCastleMark{wing}", [_probe(castle) for castle in castles],
                 "UseMarkFilteringSet @CastleHintPath"),
        *_lookup(f"soloCastleProbe{wing}", [
            f"    sub {prepare.SEARCH}' {_back_ranks(starts)} @CastleRights @SANQueues;",
        ], mark_flag),
        *_lookup(f"soloCastleSafety{wing}", [
            f"    sub {prepare.SEARCH}' {_back_ranks(dict.fromkeys(watch, 'sanSharedSafety'))}"
            f" {trials} @SANQueues;",
        ], board_flag),
        *_lookup(f"soloCastleRejectTrial{wing}", [
            f"    sub @SANBadKing {trials}' by NULL;",
        ], "UseMarkFilteringSet @SANBadKing"),
        *_lookup(f"soloCastleReject{wing}", [
            f"    sub {prepare.SEARCH}' {trials}' lookup soloCastleRejectTrial{wing} @SANQueues;",
        ], "UseMarkFilteringSet @SoloSearches"),
        *_lookup(f"soloCastleRestore{wing}", [
            f"    sub {prepare.SEARCH}' {_back_ranks(dict.fromkeys(watch, 'sanSharedRestore'))};",
        ], board_flag),
        *_lookup(f"soloCastlePublish{wing}", [
            f"    sub {prepare.SEARCH}' {rank.OPEN}' lookup soloCastleRecord{castle.key}"
            f" {castle.trial} @SANQueues;"
            for castle in castles
        ], f"UseMarkFilteringSet [@SoloSearches {rank.OPEN}]"),
        *_lookup(f"soloCastleClean{wing}", [
            f"    sub {prepare.SEARCH}' {trials}' lookup soloCastleDiscardTrial;",
        ], "UseMarkFilteringSet @SoloSearches"),
    ]


def definitions():
    """Return callable GSUB definitions, without adding feature roots."""
    result = _lookup("soloCastleDiscardTrial", [
        f"    sub {group(castle.trial for castle in CASTLES)} by NULL;",
    ])
    result += [line for castle in CASTLES for line in _start_and_publish(castle)]
    for wing, short in WINGS:
        result += _wing(wing, tuple(castle for castle in CASTLES if castle.short == short))
    return result
