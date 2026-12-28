# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Commit an explicit draw claim for the current position."""

import chess_proposed_repetition as proposed_repetition
from board_geom import group, named_lookup, single_lookup
from chess_draw_clock import STOPPED, TENS, UNITS
from chess_repetition import COUNTS
from san_lex import CLAIM_TOKEN, PROPOSED_CLAIM_TOKEN

ACCEPTED = {"Three": "drawAcceptedThree", "50": "drawAccepted50"}
PROPOSED_READY = "drawProposedReady"
PROPOSED_ACCEPTED = "drawProposedAccepted"
PANELS = {"panelDrawClaimedThree": "THREEFOLD DRAW", "panelDrawClaimed50": "50-MOVE DRAW"}


def glyphs():
    yield from ((glyph, None, 0) for glyph in (*ACCEPTED.values(), PROPOSED_READY, PROPOSED_ACCEPTED, proposed_repetition.READY, proposed_repetition.ACCEPTED, *proposed_repetition.SHADOW))


def definitions():
    rules = [f"@DrawClaimMarks = {group((*ACCEPTED.values(), PROPOSED_READY, PROPOSED_ACCEPTED, proposed_repetition.READY, proposed_repetition.ACCEPTED, *proposed_repetition.SHADOW))};"]
    for side, stopped in zip(("White", "Black"), STOPPED):
        rules.append(single_lookup(f"drawClaimStop{side}", f"@SAN{side}Queue", stopped))
    eligibility = {
        "Three": (group(COUNTS[2:4]), "@RepeatMeta"),
        "50": (f"{group(TENS[10:15])} @DrawClockUnits", "@DrawClockMarks"),
    }
    for reason, marker in ACCEPTED.items():
        before, filter_set = eligibility[reason]
        label = f"drawMarkClaim{reason}"
        rules.append(single_lookup(label, CLAIM_TOKEN, marker))
        rules += named_lookup(f"drawTryClaim{reason}", [
            f"    sub {before} @SAN{side}Queue' lookup drawClaimStop{side} {CLAIM_TOKEN}' lookup {label};"
            for side in ("White", "Black")
        ], lookup_flag=f"UseMarkFilteringSet {filter_set}", extension=False)
    return rules + _proposed_definitions() + _settle_proposed() + proposed_repetition.definitions()


def _proposed_definitions():
    # Before placement, castle trials are still distinct from ordinary legal moves.
    from chess_castle import CASTLES

    rules = [
        f"@DrawProposedMarker = [{PROPOSED_READY}];",
        "@DrawProposedQuiet = [sanKind.N sanKind.B sanKind.R sanKind.Q sanKind.K];",
        single_lookup("drawAcceptProposed", PROPOSED_READY, PROPOSED_ACCEPTED),
        single_lookup("drawUnarmProposed", PROPOSED_READY, PROPOSED_CLAIM_TOKEN),
        single_lookup("drawEraseProposed", "[@SANAnyKind @SANQualifiers @SANMoveCoordinates @SANAnnotations @CastleNotation]",
                      "sanLexDrop"),
    ]
    for side, stopped in zip(("W", "B"), STOPPED):
        trials = tuple(castle.trial for castle in CASTLES if castle.side == side)
        quiet = f"[sanCommit{side} sanCommit{side}EP]"
        queued = "@SANWhiteQueue" if side == "W" else "@SANBlackQueue"
        rejected = group([queued, *trials, f"sanTrial{side}", f"sanCommit{side}", f"sanCommit{side}EP",
                          f"sanIllegal{side}", f"sanAmbig{side}"])
        rules += [
            single_lookup(f"drawStopProposed{side}", group([f"sanCommit{side}", f"sanCommit{side}EP", *trials]), stopped),
            single_lookup(f"drawRefuseProposed{side}", rejected, f"sanIllegal{side}"),
        ]
    return rules


def replay(ply=None):
    """Stop the eligible side at this queue before consuming later input."""
    suffix = "Initial" if ply is None else f"{ply:02}"
    return named_lookup(f"drawTryClaimAt{suffix}", [
        f"    sub @SANQueues' lookup drawTryClaimThree lookup drawTryClaim50 {CLAIM_TOKEN};",
    ], extension=False)


def arm_proposed(ply, solo=False):
    """Allow a complete announced move into the existing legality trial."""
    clocks = (f"{TENS[9]} {UNITS[-1]}", f"{group(TENS[10:15])} @DrawClockUnits")
    formats = ("@SANAnyKind @SANQualifiers @SANMoveCoordinates", "@CastleNotation")
    entries = []
    marks = "@DrawClockMarks"
    if solo:
        import chess_solo
        # Publish the opponent's notation before the move-selection lookup.
        entries.extend(chess_solo.select(ply))
        marks = f"[@DrawClockMarks {chess_solo.PARK} @SoloSearches]"
    return named_lookup(f"drawArmProposed{ply:02}", entries + [
        f"    sub {before} @SANQueues {PROPOSED_CLAIM_TOKEN}' {notation} by {PROPOSED_READY};"
        for before in clocks for notation in formats
    ] + [
        f"    sub @SANQueues {PROPOSED_CLAIM_TOKEN}' {notation} by {proposed_repetition.READY};"
        for notation in formats
    ], lookup_flag=f"UseMarkFilteringSet {marks}", extension=False)


def _settle_proposed():
    """Resolve the safety trial before any placement, last move, or score writes."""
    from chess_castle import CASTLES

    rules = []
    for side, queued in (("W", "@SANWhiteQueue"), ("B", "@SANBlackQueue")):
        trials = tuple(castle.trial for castle in CASTLES if castle.side == side)
        ordinary = group([f"sanCommit{side}", f"sanCommit{side}EP"])
        accepted = f"' lookup drawStopProposed{side} {PROPOSED_READY}' lookup drawAcceptProposed"
        rules.extend([
            f"    sub {ordinary}{accepted} @DrawProposedQuiet;",
            f"    sub {group(trials)}{accepted} @CastleNotation;",
        ])
        rejected = group([queued, *trials, f"sanTrial{side}", f"sanCommit{side}", f"sanCommit{side}EP",
                          f"sanIllegal{side}", f"sanAmbig{side}"])
        rules.append(f"    sub {rejected}' lookup drawRefuseProposed{side} {PROPOSED_READY}' lookup drawUnarmProposed;")
    return named_lookup("drawSettleProposed", rules,
                        lookup_flag="UseMarkFilteringSet @DrawProposedMarker", extension=False)


def result():
    """Resolve an accepted claim after checkmate and automatic draws."""
    available = "[panel panelCheck panelDrawClaimThree panelCheckDrawClaimThree]"
    stem = f"[{PROPOSED_ACCEPTED} {proposed_repetition.ACCEPTED}] @SANAnyKind' lookup drawEraseProposed @SANQualifiers' lookup drawEraseProposed"
    finish = f"{stem} @SANMoveCoordinates' lookup drawEraseProposed"
    return [
        *named_lookup("drawClearAnnouncedNotation", [
            f"    sub {finish} @SANAnnotations' lookup drawEraseProposed;",
            f"    sub {finish};",
            f"    sub {PROPOSED_ACCEPTED} @CastleNotation' lookup drawEraseProposed @SANAnnotations' lookup drawEraseProposed;",
            f"    sub {PROPOSED_ACCEPTED} @CastleNotation' lookup drawEraseProposed;",
        ], extension=False),
        *named_lookup("drawDropAnnouncedNotation", ["    sub sanLexDrop by NULL;"], extension=False),
        *named_lookup("drawRemoveAnnouncedShadow", [f"    sub {group(proposed_repetition.SHADOW)} by NULL;"], extension=False),
        *named_lookup("drawDeclareClaim", [
            f"    sub {available}' @Queue {marker} by panelDrawClaimed{reason};"
            for reason, marker in (*ACCEPTED.items(), ("50", PROPOSED_ACCEPTED), ("Three", proposed_repetition.ACCEPTED))
        ], lookup_flag="UseMarkFilteringSet @DrawClaimMarks", extension=False),
        *named_lookup("drawClaimClear", ["    sub @DrawClaimMarks by NULL;"], extension=False),
    ]
