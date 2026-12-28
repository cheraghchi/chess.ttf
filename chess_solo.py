# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Insert the selected engine reply into the ordinary SAN replay."""

from board_geom import PIECES, SIDE, at, group, name, named_lookup, single_lookup
import chess_solo_castle as castle
import chess_solo_ep as en_passant
import chess_solo_moves as moves
import chess_solo_opening as opening_book
import chess_solo_prepare as prepare
import chess_turn_display as display
import chess_turn_rank as rank
from san_lex import promotion_coordinate

COMMANDS = (
    ("solo", "sanStartSolo"),
    ("flip-solo", "sanStartFlipSolo"),
    ("eval-solo", "sanStartEvalSolo"),
    ("eval-flip-solo", "sanStartEvalFlipSolo"),
)
SIDES = ("soloHumanWhite", "soloHumanBlack")
HIDE_EVAL = "soloHideEval"
PARK = "soloPark"
IDLE = "soloIdle"
FROZEN = tuple(name("soloFrozen", 0, piece) for piece in PIECES)
STOP = ("soloWaitWhite", "soloWaitBlack", "soloWaitWhiteEP", "soloWaitBlackEP")
QUEUES = ("sanQueueW", "sanQueueB", "sanQueueWEP", "sanQueueBEP")
SLOTS = ("soloKindSlot", "soloOriginSlot", "soloTargetSlot")


def glyph_names():
    return (*SIDES, HIDE_EVAL, PARK, IDLE, opening_book.DONE, *FROZEN, *STOP, *SLOTS,
            *prepare.SEARCHES, *moves.glyph_names())


def orientations():
    white, black = SIDES
    return [
        f"    sub sanStartSolo by {HIDE_EVAL} {white} sanStart;",
        f"    sub sanStartFlipSolo by {HIDE_EVAL} {black} reverseFlag sanStart;",
        f"    sub sanStartEvalSolo by {white} sanStart;",
        f"    sub sanStartEvalFlipSolo by {black} reverseFlag sanStart;",
    ]


def _lookup(label, rules, flag="0"):
    return named_lookup(label, rules, lookup_flag=flag, extension=False)


def _move_fields():
    kind, origin, target = SLOTS
    fields = "@SoloWinnerFrom @SoloWinnerHead @SoloWinnerTo @SANQueues"
    kinds = [f"    sub {fields.replace('@SoloWinnerHead', head)} {kind}' by sanKind.{piece}{'x' if capture else ''};"
             for (piece, capture), head in zip(display.HEADS, moves.HEADS)]
    prefix = f"{fields} @SANAnyKind"
    unqualified = group(head for (piece, capture), head in zip(display.HEADS, moves.HEADS)
                        if piece == "K" or (piece == "P" and not capture))
    origins = [f"    sub {prefix.replace('@SoloWinnerHead', unqualified)} {origin}' by sanAny;"]
    pawn_capture = moves.HEADS[list(display.HEADS).index(("P", True))]
    for file in range(SIDE):
        pawns = group(moves.ORIGINS[file::SIDE])
        origins.append(f"    sub {prefix.replace('@SoloWinnerFrom @SoloWinnerHead', f'{pawns} {pawn_capture}')}"
                       f" {origin}' by sanFile{file};")
    origins.extend(f"    sub {prefix.replace('@SoloWinnerFrom', glyph)} {origin}' by sanSquare{i:02};"
                   for i, glyph in enumerate(moves.ORIGINS))
    before_target = prefix + " @SANQualifiers"
    targets = [f"    sub {before_target.replace('@SoloWinnerTo', glyph)} {target}' by sanCoord{i:02};"
               for i, glyph in enumerate(moves.DESTINATIONS)]
    targets.extend(f"    sub {before_target.replace('@SoloWinnerTo', glyph)} {target}' by {promotion_coordinate(i, 'Q')};"
                   for i, glyph in moves.WINNER_PROMO.items())
    flag = "UseMarkFilteringSet @SoloQueueScan"
    return [
        *_lookup("soloFillKind", kinds, flag),
        *_lookup("soloFillOrigin", origins, flag),
        *_lookup("soloFillTarget", targets, flag),
        *_lookup("soloPublishMove", [
            "    sub @SoloSearches' @SoloWinnerFrom' @SoloWinnerHead' @SoloWinnerTo' @SANQueues'"
            f" {kind}' lookup soloFillKind {origin}' lookup soloFillOrigin {target}' lookup soloFillTarget;",
        ], flag),
    ]


def definitions(diagnostics_program):
    return [
        f"@SoloSides = {group(SIDES)};",
        *prepare.definitions(diagnostics_program),
        *moves.definitions(diagnostics_program),
        *castle.definitions(),
        *en_passant.definitions(),
        f"@SoloMarks = [@SoloSides {HIDE_EVAL} {PARK} {IDLE} {opening_book.DONE} {' '.join(FROZEN)} @SoloSearches @SoloMoveMarks];",
        "@SoloQueueScan = [@SoloSearches @SoloWinners];",
        *_lookup("soloInstallPark", [f"    sub panel by panel {PARK};"]),
        *_lookup("soloMarkSearch", [f"    sub {PARK} by {prepare.SEARCH} {rank.OPEN};"]),
        *_lookup("soloInsertSlots", [f"    sub {queue} by {queue} {' '.join(SLOTS)};" for queue in QUEUES]),
        *(line for wing in ("K", "Q") for line in _lookup(f"soloInsertCastle{wing}", [
            f"    sub {queue} by {queue} sanCastle{wing};" for queue in QUEUES
        ])),
        *_lookup("soloSlotMove", [
            *(f"    sub @SoloSearches' @SoloWinnerFrom' {head}' @SoloWinnerTo'"
              f" @SANQueues' lookup soloInsertCastle{'K' if short else 'Q'};"
              for short, head in castle.WINNER_HEADS.items()),
            "    sub @SoloSearches' @SoloWinnerFrom' @SoloWinnerHead' @SoloWinnerTo' @SANQueues' lookup soloInsertSlots;",
        ], "UseMarkFilteringSet @SoloQueueScan"),
        *_move_fields(),
        single_lookup("soloHoldQueue", group(QUEUES), group(STOP)),
        *_lookup("soloNoMove", ["    sub @SoloSearches' @SANQueues' lookup soloHoldQueue;"],
                 "UseMarkFilteringSet @SoloQueueScan"),
        single_lookup("soloResetSearch", "@SoloSearches", PARK),
        *opening_book.definitions(PARK, SIDES[0]),
        *_reply_definitions(),
        *_idle_definitions(),
    ]


def initialize():
    return _lookup("soloReady", [
        f"    sub {SIDES[0]} panel' lookup soloInstallPark;",
        f"    sub {SIDES[1]} reverseFlag panel' lookup soloInstallPark;",
    ], "UseMarkFilteringSet @SoloSides")


def clear_records():
    return "    sub [@SoloMoveMarks @TurnRankAnchors]' lookup soloDropCandidate;"


def _reply_definitions():
    build = (
        "soloMarkSearch", *castle.SEARCH_LOOKUPS, *prepare.PREPARE_FLIGHTS, *prepare.PREPARE_REPLIES,
        *moves.CANDIDATE_LOOKUPS,
    )
    finish = (
        *moves.WINNER_LOOKUPS, "soloRestoreTargets", prepare.RESTORE, *en_passant.PHASES,
        "soloSlotMove", "soloPublishMove", "soloNoMove", "soloResetSearch",
    )
    generate = " ".join(f"lookup {label}" for label in build)
    publish = " ".join(f"lookup {label}" for label in finish)
    return [
        *_lookup("soloPrepareReply", [
            f"    sub {SIDES[0]} panel {PARK}' {generate} @SANBlackQueue;",
            f"    sub {SIDES[1]} reverseFlag panel {PARK}' {generate} @SANWhiteQueue;",
        ], f"UseMarkFilteringSet [@SoloSides {PARK}]"),
        *_lookup("soloCompleteReply", [f"    sub @SoloSearches' {publish};"]),
    ]


def _idle_rules(roles):
    rules = []
    for side, color, reverse in roles:
        stem = f"{side} {reverse}panel"
        queued = f"@SAN{color}Queue"
        suffix = color[0]
        for committed in ("@SANAnyKind @SANQualifiers @SANMoveCoordinates", "@CastleNotation",
                          "[sanDrawClaim sanProposedDrawClaim]"):
            rules.append(f"    ignore sub {stem} {PARK}' @Sq00' {queued}' {committed};")
        rules.append(f"    sub {stem} {PARK}' lookup soloSetIdle @Sq00' lookup soloFreezeA1"
                     f" {queued}' lookup soloHoldQueue;")
        rules.append(f"    sub {stem} {PARK}' lookup soloSetIdle @Sq00' lookup soloFreezeA1"
                     f" [sanIllegal{suffix} sanAmbig{suffix}];")
    rules.append(f"    sub {PARK}' lookup soloSetIdle @Sq00' lookup soloFreezeA1 {group(STOP)};")
    return rules


def _idle_definitions():
    flag = f"UseMarkFilteringSet [@SoloSides {PARK} @Sq00]"
    white = (SIDES[0], "White", "")
    black = (SIDES[1], "Black", "reverseFlag ")
    opening = (SIDES[1], "White", "reverseFlag ")
    return [
        single_lookup("soloFreezeA1", at(0), group(FROZEN)),
        single_lookup("soloSetIdle", PARK, IDLE),
        *_lookup("soloIdleOpening", _idle_rules((white, opening)), flag),
        *_lookup("soloIdleReplay", _idle_rules((white, black)), flag),
    ]


def select(ply):
    if ply == 0:
        return [f"    sub {PARK}' lookup soloIdleOpening;"]
    if ply == 1:
        return [f"    sub {PARK}' lookup {opening_book.PLAY} lookup {opening_book.RESET} lookup soloIdleReplay;"]
    return [
        "    sub @SoloSearches' lookup soloCompleteReply lookup soloIdleReplay;",
        f"    sub {PARK}' lookup soloIdleReplay;",
    ]


def prepare_next():
    # The next ply publishes the candidate records after this lookup ends.
    return f"    sub {PARK}' lookup soloPrepareReply;"


def finish():
    return _lookup("soloEnd", [
        f"    sub {group(STOP)} by {group(QUEUES)};",
        f"    sub {group((PARK, IDLE))} by NULL;",
        f"    sub {group(FROZEN)} by {at(0)};",
    ])
