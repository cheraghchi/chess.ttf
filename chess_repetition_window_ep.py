"""Probe actual legal en passant before an irreversible repetition baseline."""

from board_geom import PIECES, SLOTS, board_class, group, name, named_lookup, single_lookup
from chess_ep_query import BY_DIRECTION
from chess_last_move import active

BY_SIDE = {
    "W": (("sanCommitBEP", "sanQueueWEP"), ("repeatEpTrialW", "repeatEpInitialW")),
    "B": (("sanCommitWEP", "fenQueueBlackEP"), ("repeatEpTrialB", "repeatEpInitialB")),
}
TRIALS = tuple(glyph for _, variants in BY_SIDE.values() for glyph in variants)
TOKENS = tuple(glyph for variants, _ in BY_SIDE.values() for glyph in variants)
INITIAL = tuple(variants[1] for variants, _ in BY_SIDE.values())


def _lookup(label, rules, scope="0"):
    flag = scope if scope == "0" else f"UseMarkFilteringSet {scope}"
    return named_lookup(label, rules, lookup_flag=flag, extension=False)


def _selection(choice):
    conditions = {
        choice.source: (name("tile", choice.source, choice.pawn), "repeatEpLift"),
        choice.victim: (name("tile", choice.victim, choice.opponent), "repeatEpLift"),
        choice.target: (name("tile", choice.target, "."), "repeatEpPlace"),
    }
    words = []
    for square in range(min(conditions), SLOTS):
        glyph, lookup = conditions.get(square, (f"@Sq{square:02}", None))
        words.append(f"{glyph}'" + (f" lookup {lookup}" if lookup else ""))
        if square == choice.victim:
            words.append(f"{active(square)}'")
    words.append(f"{group(BY_SIDE[choice.side][0])}' lookup repeatEpStart")
    return f"    sub {' '.join(words)};"


def _apply_board(label, lookup, touched=range(SLOTS)):
    slots = [f"@Sq{i:02}'" + (f" lookup {lookup}" if i in touched else "") for i in range(SLOTS)]
    return _lookup(label, [f"    sub {' '.join(slots)};"], "@Board")


def definitions(legal_marker):
    lines = [
        f"@RepeatEpLandings = {group(active(square) for square in range(24,40))};",
        f"@RepeatEpSelection = [@Board @RepeatEpLandings {legal_marker}];",
        "@RepeatEpResult = [@Sq00 @SanSafetyBadWatch];",
        single_lookup("repeatEpLift", board_class(("tile",), "Pp"), board_class(("sanLift",), "Pp")),
        single_lookup("repeatEpPlace", board_class(("tile",), "."), board_class(("sanPut",), ".")),
        single_lookup("repeatEpStart", group(TOKENS), group(TRIALS)),
        single_lookup("repeatEpReject", group(TRIALS), group(TOKENS)),
        *_lookup("repeatEpAccept", [f"    sub {trial} by {legal_marker} {commit};" for trial, commit in zip(TRIALS, TOKENS)]),
    ]
    for direction, choices in enumerate(BY_DIRECTION):
        select = f"repeatEpSelect{direction}"
        lines += _lookup(select, map(_selection, choices), "@RepeatEpSelection")
        anchors = {min(choice.source, choice.victim, choice.target) for choice in choices}
        lines += _apply_board(f"repeatEpTry{direction}", select, anchors)
    watches = []
    for side, friend, enemy, piece in zip("WB", ("White", "Black"), ("Black", "White"), "Kk"):
        trial = group(BY_SIDE[side][1])
        mark = "repeatEpWatch" + side
        king = f"@SAN{friend}King"
        lines.append(single_lookup(mark, king, board_class(("sanWatch",), piece)))
        watches.extend([
            f"    sub {king}' lookup {mark} @SAN{enemy}King {trial};",
            f"    sub {king}' lookup {mark} {trial};",
        ])
    lines += _lookup("repeatEpWatchKing", watches, "@SANBothKings")
    lines += _apply_board("repeatEpWatchBoard", "repeatEpWatchKing")
    lines += _apply_board("repeatEpTestSafety", "sanSharedSafety")
    trials = group(TRIALS)
    lines += _lookup("repeatEpReadSafety", [
        f"    sub [sanBadWatch00.K sanBadWatch00.k]' {trials}' lookup repeatEpReject;",
        f"    sub @Sq00' @SanSafetyBadWatch' {trials}' lookup repeatEpReject;",
        f"    sub @Sq00' {trials}' lookup repeatEpAccept;",
    ], "@RepeatEpResult")
    lines += _apply_board("repeatEpRestore", "sanSharedRestore")
    return lines


def applications():
    sequence = [
        lookup for direction in range(2)
        for lookup in (f"repeatEpTry{direction}", "repeatEpWatchBoard", "repeatEpTestSafety", "repeatEpReadSafety", "repeatEpRestore")
    ]
    return " ".join(f"lookup {lookup}" for lookup in sequence)
