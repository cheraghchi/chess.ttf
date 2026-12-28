# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Recognize stalemate and material that cannot yield checkmate."""

from board_geom import LINES, PIECES, SIDE, SLOTS, at, board_class, group, name, named_lookup
from chess_last_move import active

PANELS = {"panelStalemate": "STALEMATE", "panelDeadPosition": "DEAD POSITION"}
POSITION_PANELS = ("panel", "panelIllegal", "panelAmbiguous", "panelSpecial")
PROBES = ("drawProbeWhite", "drawProbeBlack")
HAS_MOVE = "drawHasMove"
REPLAY_DEAD = "drawReplayDead"
NON_KINGS = "PNBRQpnbrq"


def glyphs():
    yield from ((glyph, None, 0) for glyph in (*PROBES, HAS_MOVE, REPLAY_DEAD))


def _bishop_color(light):
    return {name("tile", square, piece) for square in range(SLOTS) for piece in "Bb"
            if (sum(divmod(square, SIDE)) % 2 == 1) == light}


def _pawn_fences(scored=False):
    # Eight opposed pairs staggered across neighboring files cannot advance
    # or capture. A king stays on its side: any opposing pawn it could reach
    # is guarded by a neighboring pawn. Without EP the wall cannot open.
    for base in range(1, SIDE - 3):
        for parity in (0, 1):
            pawns = {}
            for file in range(SIDE):
                square = (base + (file + parity) % 2) * SIDE + file
                pawns[square] = name("tile", square, "P")
                pawns[square + SIDE] = name("tile", square + SIDE, "p")
            king_states = ("tile", "sanWatch", "sanBadWatch") if scored else ("tile",)
            white_king = group(name(state, square, "K") for state in king_states for square in range(base * SIDE))
            black_king = group(name(state, square, "k") for state in king_states
                               for square in range((base + 3) * SIDE, SLOTS))
            yield " ".join((white_king, *(pawns[i] for i in sorted(pawns)), black_king))


def definitions():
    non_kings = [name("tile", square, piece) for square in range(SLOTS) for piece in NON_KINGS]
    result = [
        f"@DrawPositionPanels = {group(POSITION_PANELS)};",
        f"@DrawProbes = {group(PROBES)};",
        f"@DrawMarks = [@DrawProbes {HAS_MOVE} {REPLAY_DEAD}];",
        "@DrawBoard = [@Board @DrawMarks];",
        "@DrawFlights = [@AttackEitherFlight @EpQueryChoices];",
        "@DrawCheckScan = [@DrawProbes @AttackCheckers];",
        "@DrawReplyScan = [@DrawProbes @ReplySquares];",
        f"@DrawNonKings = {group(non_kings)};",
        f"@DrawKnights = {board_class(('tile',), 'Nn')};",
        f"@DrawFencePieces = {board_class(('tile',), PIECES[1:])};",
    ]
    for light, label in ((True, "Light"), (False, "Dark")):
        bishops = _bishop_color(light)
        result.append(f"@DrawExcept{label}Bishops = {group(n for n in non_kings if n not in bishops)};")
    for side, probe, opponents, block in zip(("White", "Black"), PROBES, ("pnbrq", "PNBRQ"), ("W", "B")):
        result += named_lookup(f"drawInsert{side}", [
            f"    sub {panel} by {panel} {probe};" for panel in POSITION_PANELS
        ], extension=False)
        result += named_lookup(f"drawTarget{side}", [
            entry for i in range(SLOTS) for entry in (
                f"    sub {at(i, '.')}' lookup markBlock{block}{i:02};",
                f"    sub {at(i, opponents)}' lookup attackMakeChecker;",
            )
        ], extension=False)
    result += named_lookup("drawRestoreTarget", [
        f"    sub {board_class((state,), pieces)} by {board_class(('tile',), pieces)};"
        for state, pieces in (("block", "."), ("blockBlack", "."), ("checker", NON_KINGS), ("reply", "." + NON_KINGS))
    ], extension=False)
    for side, landing_rank, origin_rank, pawn in (("W", 4, 6, "p"), ("B", 3, 1, "P")):
        for file in range(SIDE):
            landing, origin = landing_rank * SIDE + file, origin_rank * SIDE + file
            result.append(f"@DrawEp{side}{file} = [{at(landing, pawn)} {active(landing)} {active(origin)}];")
    return result + _replay_definitions() + _initial_definitions()


def _replay_definitions():
    from chess_draw_clock import STOPPED
    from chess_history import SIDES

    result = [
        f"@DrawReplayMark = [{REPLAY_DEAD}];",
        f"@DrawReplayAll = [@DrawNonKings {REPLAY_DEAD}];",
        "@DrawScoredFence = [@DrawFencePieces @SanSafetyWatch @SanSafetyBadWatch];",
        *named_lookup("drawFlagDeadReplay", [
            f"    sub sanCommit{side} by {REPLAY_DEAD} sanCommit{side};" for side in SIDES
        ], extension=False),
        *named_lookup("drawReplayStopQueue", [
            f"    sub {REPLAY_DEAD} @SAN{side}Queue' by {stop};"
            for side, stop in zip(("White", "Black"), STOPPED)
        ], lookup_flag="UseMarkFilteringSet @DrawReplayMark", extension=False),
        *named_lookup("drawReplayFence", [
            f"    sub {fence} [sanCommitW sanCommitB]' lookup drawFlagDeadReplay;"
            for fence in _pawn_fences(scored=True)
        ], lookup_flag="UseMarkFilteringSet @DrawScoredFence", extension=False),
    ]
    for color in ("Light", "Dark"):
        incompatible = f"@DrawExcept{color}Bishops"
        group_name = f"DrawReplayExcept{color}Bishops"
        result += [
            f"@{group_name} = [{incompatible} {REPLAY_DEAD}];",
            *named_lookup(f"drawReplay{color}", [
                f"    ignore sub @{group_name} @SANCommit';",
                "    sub @SANCommit' lookup drawFlagDeadReplay;",
            ], lookup_flag=f"UseMarkFilteringSet @{group_name}", extension=False),
        ]
    return result + named_lookup("drawReplayKnight", [
        "    ignore sub @DrawNonKings @DrawNonKings @SANCommit';",
        "    sub @DrawKnights @SANCommit' lookup drawFlagDeadReplay;",
    ], lookup_flag="UseMarkFilteringSet @DrawReplayAll", extension=False)


def replay_rules():
    """Recheck material only after a capture or promotion changes it."""
    probe = "@SANCommit' lookup drawReplayLight lookup drawReplayDark lookup drawReplayKnight lookup drawReplayFence"
    return [
        f"    sub {probe} @SANCapture;",
        f"    sub {probe} @SANAnyKind @SANQualifiers @SANPromotionCoordinates;",
        "    sub @SANCommit' lookup drawReplayFence sanKind.P;",
    ]


def _initial_definitions():
    from chess_draw_clock import STOPPED

    result = []
    for filter_set, label in (("@DrawExceptLightBishops", "Light"), ("@DrawExceptDarkBishops", "Dark")):
        result += named_lookup(f"drawInitial{label}", [
            f"    ignore sub {filter_set} @SANQueues';",
            *(f"    sub @SAN{side}Queue' by {stop};" for side, stop in zip(("White", "Black"), STOPPED)),
        ], lookup_flag=f"UseMarkFilteringSet {filter_set}", extension=False)
    result += named_lookup("drawInitialKnight", [
        "    ignore sub @DrawNonKings @DrawNonKings @SANQueues';",
        *(f"    sub @DrawKnights @SAN{side}Queue' by {stop};"
          for side, stop in zip(("White", "Black"), STOPPED)),
    ], lookup_flag="UseMarkFilteringSet @DrawNonKings", extension=False)
    result += named_lookup("drawInitialFence", [
        f"    sub {fence} {queue}' by {stop};"
        for fence in _pawn_fences() for queue, stop in zip(("sanQueueW", "sanQueueB"), STOPPED)
    ], lookup_flag="UseMarkFilteringSet @DrawFencePieces", extension=False)
    return result


def replay_initial(stage):
    checks = " ".join(f"lookup drawInitial{label}" for label in ("Light", "Dark", "Knight", "Fence"))
    return named_lookup(f"drawCheckInitial{stage}", [f"    sub @SANQueues' {checks};"], extension=False)


def replay_cleanup():
    return named_lookup("drawReplayCleanup", [f"    sub {REPLAY_DEAD} by NULL;"], extension=False)


def recover_en_passant():
    """Retain an existing EP right after replay rejected the latest input."""
    result = []
    for side, landing_rank, origin_rank, pawn in (("W", 4, 6, "p"), ("B", 3, 1, "P")):
        for file in range(SIDE):
            landing, origin = landing_rank * SIDE + file, origin_rank * SIDE + file
            target = f"{at(landing, pawn)} {active(landing)}"
            source = active(origin)
            history = f"{source} {target}" if origin < landing else f"{target} {source}"
            result += named_lookup(f"drawRecoverEp{side}{file}", [
                f"    sub {history} queue{side}' by queue{side}EP;",
            ], lookup_flag=f"UseMarkFilteringSet @DrawEp{side}{file}", extension=False)
    return result


def prepare():
    """Only probe a position with neither a legal king flight nor legal EP."""
    return named_lookup("drawPrepare", [
        f"    sub @DrawPositionPanels' lookup drawInsert{side} @{side}Queue;"
        for side in ("White", "Black")
    ], lookup_flag="UseMarkFilteringSet @DrawFlights", extension=False)


def skip_check():
    return named_lookup("drawSkipCheck", ["    sub @DrawProbes' @AttackCheckers by NULL;"],
                        lookup_flag="UseMarkFilteringSet @DrawCheckScan", extension=False)


def _scan(label, anchor, calls):
    """Run the supplied nested lookups on the marked board alone."""
    penultimate = SLOTS - 2
    flag = "UseMarkFilteringSet @DrawBoard"
    tail = label + "Tail"
    backtrack = " ".join((anchor, *(f"@Sq{i:02}" for i in range(penultimate))))
    previous = " ".join(f"lookup {call}" for call in (*calls[penultimate], tail))
    last = " ".join(f"lookup {call}" for call in calls[-1])
    cells = " ".join(f"@Sq{i:02}' " + " ".join(f"lookup {call}" for call in calls[i]) for i in range(penultimate))
    # HarfBuzz accepts up to 64 inputs, including the anchor itself.
    return [
        *named_lookup(tail, [f"    sub {backtrack} @Sq{penultimate:02}' @Sq{SLOTS - 1:02}' {last};"],
                      lookup_flag=flag, extension=False),
        *named_lookup(label, [f"    sub {anchor}' {cells} @Sq{penultimate:02}' {previous};"],
                      lookup_flag=flag, extension=False),
    ]


def stalemate():
    """Reuse the ordinary check replies with every valid destination marked."""
    replies = [tuple(f"findOrdinaryReplies{lane}" for lane, cells in LINES.items() if i in cells)
               + ("findOrdinaryRepliesJump",) for i in range(SLOTS)]
    return [
        *_scan("drawMarkWhite", PROBES[0], [("drawTargetWhite",)] * SLOTS),
        *_scan("drawMarkBlack", PROBES[1], [("drawTargetBlack",)] * SLOTS),
        *_scan("drawFindReply", "@DrawProbes", replies),
        *named_lookup("drawNoteReply", [f"    sub @DrawProbes' @ReplySquares by {HAS_MOVE};"],
                      lookup_flag="UseMarkFilteringSet @DrawReplyScan", extension=False),
        *_scan("drawRestoreTargets", "@DrawMarks", [("drawRestoreTarget",)] * SLOTS),
        *named_lookup("drawDeclareStalemate", ["    sub @DrawPositionPanels' @DrawProbes by panelStalemate;"],
                      lookup_flag="UseMarkFilteringSet @DrawMarks", extension=False),
        *named_lookup("drawClearProbe", ["    sub @DrawMarks by NULL;"], extension=False),
    ]


def dead_position():
    """Recognize bare kings, one minor, and bishops confined to one color."""
    panels = "[@DrawPositionPanels panelCheck]"
    result = []
    for color in ("Light", "Dark"):
        incompatible = f"@DrawExcept{color}Bishops"
        result += named_lookup(f"drawDead{color}", [
            f"    ignore sub {panels}' {incompatible};",
            f"    sub {panels}' by panelDeadPosition;",
        ], lookup_flag=f"UseMarkFilteringSet {incompatible}", extension=False)
    result += named_lookup("drawDeadKnight", [
        f"    ignore sub {panels}' @DrawNonKings @DrawNonKings;",
        f"    sub {panels}' @DrawKnights by panelDeadPosition;",
    ], lookup_flag="UseMarkFilteringSet @DrawNonKings", extension=False)
    result += named_lookup("drawDeadFence", [
        f"    sub {panels}' {fence} [queueW queueB] by panelDeadPosition;" for fence in _pawn_fences()
    ], lookup_flag="UseMarkFilteringSet @DrawFencePieces", extension=False)
    return result
