# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Cache Black's first solo reply from the standard opening position."""

from board_geom import SIDE, group, named_lookup, single_lookup

DONE = "soloBookDone"
PLAY = "soloBookReply"
RESET = "soloBookReset"

# The native shapers agree on every reply. Values are Black's pawn destinations.
PAWNS = {
    16: 35, 17: 35, 18: 35, 19: 35, 20: 35, 21: 35, 22: 35, 23: 35,
    24: 35, 25: 35, 26: 36, 27: 35, 28: 36, 29: 35, 30: 35, 31: 35,
}
KNIGHTS = {16: 35, 18: 36, 21: 35, 23: 35}


def definitions(park, human_white):
    qualifiers = group((
        "score.sanAny", *(f"score.sanFile{i}" for i in range(SIDE)),
        *(f"score.sanRank{i}" for i in range(SIDE)),
        *(f"score.sanSquare{i:02}" for i in range(SIDE * SIDE)),
    ))
    root = f"{park}' lookup soloBookMarkDone"
    redirections, replies = [], []
    for target in sorted(set(PAWNS.values()) | set(KNIGHTS.values())):
        lookup = f"soloBookOpenBlack{target:02}"
        fields = f"sanKind.P sanAny sanCoord{target:02}"
        replies.extend(named_lookup(lookup, [
            f"    sub {queue} by {queue} {fields};" for queue in ("sanQueueB", "sanQueueBEP")
        ], extension=False))
        for piece, openings in (("P", PAWNS), ("N", KNIGHTS)):
            played = group(f"score.coord{i:02}" for i, reply in openings.items() if reply == target)
            redirections.append(
                f"    sub {human_white} scoreOpened panel {root} [score00W score00WEP]'"
                f" score.sanKind.{piece}' {qualifiers}' {played}' @SANBlackQueue' lookup {lookup};"
            )
    return [
        f"@SoloBookScope = [{human_white} {park} @ScoreAnchors @ScoreFields];",
        single_lookup("soloBookMarkDone", park, DONE),
        single_lookup(RESET, DONE, park),
        *replies,
        *named_lookup(PLAY, redirections, lookup_flag="UseMarkFilteringSet @SoloBookScope", extension=False),
    ]
