# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Find a legal en passant reply when ordinary move search found none."""

from board_geom import group, named_lookup, single_lookup
from chess_ep_query import BY_DIRECTION
from chess_fen import BLACK_QUEUE
from chess_last_move import active
from chess_repetition import POTENTIAL
import chess_solo_moves as moves
import chess_turn_display as display

BLACK_SAN = "sanQueueBEP"
BLACK_EP_QUEUE = BLACK_QUEUE[1]
PROBE_QUEUES = {"W": "sanQueueWEP", "B": BLACK_EP_QUEUE}
CAPTURE = moves.HEADS[list(display.HEADS).index(("P", True))]
PHASES = (
    "soloEpMapBlack", "soloEpSearch0", "soloEpPublish0",
    "soloEpSearch1", "soloEpPublish1", "soloEpRestoreBlack",
)


def _lookup(label, rules, scope):
    return named_lookup(label, rules, lookup_flag=f"UseMarkFilteringSet {scope}", extension=False)


def definitions():
    """Supply exact en passant legality and the ordinary winner fields."""
    queues = group(PROBE_QUEUES.values())
    result = [
        "@SoloEpGate = [@SoloSearches @SoloWinners];",
        "@SoloEpBoard = [@SoloEpGate @Sq00];",
        f"@SoloEpLanding = [@SoloSearches @EpQueryLastLanding {POTENTIAL}];",
        single_lookup("soloEpUseBlackProbe", BLACK_SAN, BLACK_EP_QUEUE),
        single_lookup("soloEpUseBlackSAN", BLACK_EP_QUEUE, BLACK_SAN),
        *_lookup("soloEpMapBlack", [
            f"    sub @SoloSearches' {BLACK_SAN}' lookup soloEpUseBlackProbe;",
        ], "@SoloEpGate"),
    ]
    for direction, choices in enumerate(BY_DIRECTION):
        probe = (
            f"repeatEpTry{direction}", "repeatEpWatchBoard", "repeatEpTestSafety",
            "repeatEpReadSafety", "repeatEpRestore",
        )
        calls = " ".join(f"lookup {lookup}" for lookup in probe)
        result += _lookup(f"soloEpSearch{direction}", [
            f"    sub @SoloSearches' @Sq00' {calls} {queues};",
        ], "@SoloEpBoard")
        publish = []
        for choice in choices:
            label = f"soloEpWinner{choice.source:02}{choice.target:02}"
            record = f"{moves.ORIGINS[choice.source]} {CAPTURE} {moves.DESTINATIONS[choice.target]}"
            result += named_lookup(label, [f"    sub {POTENTIAL} by {record};"], extension=False)
            publish.append(f"    sub @SoloSearches' {active(choice.victim)}' {POTENTIAL}'"
                           f" lookup {label} {PROBE_QUEUES[choice.side]};")
        result += _lookup(f"soloEpPublish{direction}", publish, "@SoloEpLanding")
    return result + _lookup("soloEpRestoreBlack", [
        f"    sub @SoloSearches' {BLACK_EP_QUEUE}' lookup soloEpUseBlackSAN;",
    ], "@SoloSearches")
