# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Count exact positions revisited by consecutive four-ply reversible cycles."""

from board_geom import SIDE, SLOTS, group, name, named_lookup
from chess_last_move import active

COUNTS = tuple(f"repetitionCount{i}" for i in range(5))
SQUARES = tuple(f"repetitionSquare{i:02}" for i in range(SLOTS))
TESTS = tuple(f"repetitionTest{i}" for i in range(5))
SEED, PARTIAL = "repetitionSeed", "repetitionPartial"
BARRIER, EP_BARRIER = "repetitionBarrier", "repetitionEnPassantBarrier"
EP_SEED = "repetitionDoublePush"
RIGHTS_LOST = "repetitionRightsLost"
CLAIM, DRAW = "repetitionClaim", "repetitionDraw"
STOP = ("repetitionStopW", "repetitionStopB")
PANELS = {
    "panelDrawClaimThree": "THREEFOLD CLAIM",
    "panelCheckDrawClaimThree": "CHECK / THREEFOLD CLAIM",
    "panelDrawFivefold": "FIVEFOLD DRAW",
}
TAPE = "UseMarkFilteringSet @RepetitionTape"
RECORD = "UseMarkFilteringSet @RepetitionRecordScope"


def glyphs():
    """These are standard zero-advance marks, removed before display."""
    yield from ((name, None, 0) for name in (
        *COUNTS, *SQUARES, *TESTS, SEED, PARTIAL, BARRIER, EP_BARRIER, EP_SEED,
        RIGHTS_LOST, CLAIM, DRAW, *STOP,
    ))


def _lookup(label, rules, flag="0"):
    return named_lookup(label, rules, lookup_flag=flag, extension=False)


def _memory():
    quiet = "[sanKind.N sanKind.B sanKind.R sanKind.Q sanKind.K]"
    commits = "[sanCommitW sanCommitB]"
    yield from _lookup("repetitionSeedMove", [
        *(f"    sub {commit} by {SEED} {commit};" for commit in ("sanCommitW", "sanCommitB")),
        *(f"    sub {commit} by {EP_SEED} {commit};" for commit in ("sanCommitWEP", "sanCommitBEP")),
    ])
    for slot, square in enumerate(SQUARES):
        yield from _lookup(f"repetitionLow{slot:02}", [f"    sub {SEED} by {PARTIAL} {square};"])
        yield from _lookup(f"repetitionHigh{slot:02}", [f"    sub {PARTIAL} by {TESTS[0]} {square};"])

    # The true source and destination marks are ordered by square in the
    # board run. For a quiet move, an unordered pair suffices: the opponent
    # cannot put a piece of the mover's color back on the vacated square.
    # The rights-loss mark blocks both contexts if castling rights changed.
    yield from _lookup("repetitionRememberLow", [
        f"    sub {active(slot)} @LastMoveActive {SEED}' lookup repetitionLow{slot:02} {commits} {quiet};"
        for slot in range(SLOTS)
    ], RECORD)
    yield from _lookup("repetitionRememberHigh", [
        f"    sub @LastMoveActive {active(slot)} {PARTIAL}' lookup repetitionHigh{slot:02} {commits} {quiet};"
        for slot in range(SLOTS)
    ], RECORD)


def _possible_en_passant():
    """Keep a separate boundary only if a neighboring pawn could take."""
    for rank, source_offset, pawn, neighbor in ((3, -16, "P", "p"), (4, 16, "p", "P")):
        for file in range(SIDE):
            landing = rank * SIDE + file
            origin = landing + source_offset
            for other_file in (file - 1, file + 1):
                if not 0 <= other_file < SIDE:
                    continue
                other = rank * SIDE + other_file
                known = {landing: name("tile", landing, pawn), other: name("tile", other, neighbor)}
                backtrack = []
                for square in range(min(known), SLOTS):
                    backtrack.append(known.get(square, f"@Sq{square:02}"))
                    if square in (origin, landing):
                        backtrack.append(active(square))
                yield f"    sub {' '.join(backtrack)} {EP_SEED}' by {EP_BARRIER};"


def _compare():
    record = "@RepetitionCounts @RepetitionSquares @RepetitionSquares"
    same_high = "@RepetitionCounts {square} @RepetitionSquares"
    same_low = "@RepetitionCounts @RepetitionSquares {square}"
    targets = ("{test}' @RepetitionSquares @RepetitionSquares",
               "{test}' {square} @RepetitionSquares",
               "{test}' @RepetitionSquares {square}")
    comparisons = (
        ("repetitionEarlierHigh", f"{same_high} {record} {same_high}", targets[0]),
        ("repetitionEarlierLow", f"{same_low} {record} {same_low}", targets[0]),
        ("repetitionLatestHigh", f"{same_high} {record}", targets[1]),
        ("repetitionLatestLow", f"{same_low} {record}", targets[2]),
    )
    for step, (label, backtrack, tail) in enumerate(comparisons):
        yield from _lookup(label, [
            f"    sub {backtrack.format(square=square)} {tail.format(test=TESTS[step], square=square)} "
            f"by {TESTS[step + 1]};"
            for square in SQUARES
        ], TAPE)

    # Four proven inverse moves restore the previous board and side to move.
    # No qualifying move changes castling rights or can grant en passant.
    # A neighboring enemy pawn after a double push might have a legal en
    # passant capture. Skip that boundary rather than infer its king safety.
    three = " ".join([record] * 3)
    target = f"{TESTS[-1]}' @RepetitionSquares @RepetitionSquares"
    yield from _lookup("repetitionCountMatch", [
        *(f"    sub {older} @RepetitionSquares @RepetitionSquares {three} {target} by {later};"
          for older, later in zip(COUNTS, (*COUNTS[1:], COUNTS[-1]))),
        f"    ignore sub {EP_BARRIER} {three} {target};",
        f"    sub {three} {target} by {COUNTS[1]};",
    ], TAPE)
    yield from _lookup("repetitionNormalize", [
        *(f"    sub {test} by {COUNTS[0]};" for test in TESTS),
        f"    sub {SEED} by {BARRIER};",
        f"    sub {PARTIAL} by {BARRIER};",
        f"    sub {EP_SEED} by {BARRIER};",
    ])


def definitions():
    return [
        f"@RepetitionSquares = {group(SQUARES)};",
        f"@RepetitionCounts = {group(COUNTS)};",
        f"@RepetitionTape = [scoreOpened @RepetitionSquares @RepetitionCounts {' '.join(TESTS)} {BARRIER} {EP_BARRIER}];",
        f"@RepetitionRecordScope = [@LastMoveActive {SEED} {PARTIAL} {RIGHTS_LOST}];",
        f"@RepetitionEpScan = [@Board @LastMoveActive {EP_SEED}];",
        f"@RepetitionReport = [{CLAIM} {DRAW}];",
        f"@RepetitionMarks = {group(name for name, _, _ in glyphs())};",
        *_memory(),
        *_lookup("repetitionMarkEnPassant", _possible_en_passant(), "UseMarkFilteringSet @RepetitionEpScan"),
        *_compare(),
        *_lookup("repetitionStop", [
            f"    sub {COUNTS[-1]} @RepetitionSquares @RepetitionSquares @SANWhiteQueue' by {STOP[0]};",
            f"    sub {COUNTS[-1]} @RepetitionSquares @RepetitionSquares @SANBlackQueue' by {STOP[1]};",
        ], TAPE),
    ]


def record(ply):
    """Record the actual accepted move after rights review, before its score."""
    stages = (
        "repetitionSeedMove", "repetitionRememberLow", "repetitionRememberHigh",
        "repetitionMarkEnPassant",
        "repetitionEarlierHigh", "repetitionEarlierLow",
        "repetitionLatestHigh", "repetitionLatestLow",
        "repetitionCountMatch", "repetitionNormalize",
    )
    applications = " ".join(f"lookup {stage}" for stage in stages)
    return [
        *_lookup(f"repetitionRecord{ply:02}", [f"    sub @SANCommit' {applications};"]),
        *_lookup(f"repetitionRightsClear{ply:02}", [f"    sub {RIGHTS_LOST} by NULL;"]),
    ]


def stop(ply):
    """Keep the fifth occurrence as the final position before another move."""
    return _lookup(f"repetitionStop{ply:02}", ["    sub @SANQueues' lookup repetitionStop;"])


def clear_stopped():
    return _lookup("repetitionRestoreQueue", [
        f"    sub {STOP[0]} by queueW;",
        f"    sub {STOP[1]} by queueB;",
    ])


def report():
    """Report the final repetition without replacing checkmate or errors."""
    return [
        *_lookup("repetitionFinalCount", [
            f"    sub {group(COUNTS[2:4])}' @RepetitionSquares @RepetitionSquares @Queue by {CLAIM};",
            f"    sub {COUNTS[-1]}' @RepetitionSquares @RepetitionSquares @Queue by {DRAW};",
        ], TAPE),
        *_lookup("repetitionReport", [
            f"    sub panel' {CLAIM} by panelDrawClaimThree;",
            f"    sub panelCheck' {CLAIM} by panelCheckDrawClaimThree;",
            f"    sub [panel panelCheck panelLimit panelCheckLimit]' {DRAW} by panelDrawFivefold;",
        ], "UseMarkFilteringSet @RepetitionReport"),
        *_lookup("repetitionCleanup", ["    sub @RepetitionMarks by NULL;"]),
    ]
