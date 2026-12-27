"""Trial a quiet announced repetition move and restore the editable board."""

from board_geom import PIECES, SLOTS, at, board_class, group, name, named_lookup, single_lookup
from chess_castle import CASTLES
from chess_draw_clock import STOPPED
from chess_repetition import FLAGS, WINDOW
from san_lex import PROPOSED_CLAIM_TOKEN

READY = "drawProposedThreeReady"
ACCEPTED = "drawProposedThreeAccepted"
ORIGIN = "drawProposedThreeOrigin"
LANDING = "drawProposedThreeLanding"
SHADOW = (ORIGIN, LANDING)
TAPE = "UseMarkFilteringSet @DrawAnnouncedScope"


def _lookup(label, rules, scope="0"):
    return named_lookup(label, rules, lookup_flag=scope, extension=False)


def _dispatch(label, operation):
    squares = " ".join(f"@Sq{i:02}' lookup {operation}" for i in range(SLOTS))
    return _lookup(label, [f"    sub {squares};"], "UseMarkFilteringSet @Board")


def definitions():
    lines = [
        f"@DrawAnnouncedScope = [@Board @CastleRights @RepeatMeta {READY}];",
        f"@DrawAnnouncedOutcome = [@Sq00 {READY}];",
        f"@DrawAnnouncedQueues = {group(_eligible_queue())};",
        f"@DrawAnnouncedUndo = [@Board @RepeatHeads {ORIGIN} {LANDING}];",
        f"@DrawAnnouncedSuccess = {group(glyph for level in FLAGS[1:] for glyph in level)};",
        single_lookup("drawAcceptAnnouncedThree", READY, ACCEPTED),
        single_lookup("drawRefuseAnnouncedThree", READY, PROPOSED_CLAIM_TOKEN),
    ]
    landing_states = ("sanPut", "sanKWhite", "sanKBlack")
    lines += _lookup("drawRememberAnnouncedLanding", [
        f"    sub {glyph} by {glyph} {LANDING};"
        for state in landing_states for square in range(SLOTS) for piece in PIECES
        for glyph in (name(state, square, piece),)
    ])
    lines += _lookup("drawUseAnnouncedLanding", [
        "    sub @SANCombinedLanding' lookup drawRememberAnnouncedLanding lookup sanSharedDestination;",
    ])
    lines += _dispatch("drawProjectAnnouncedLanding", "drawUseAnnouncedLanding")
    lines += _lookup("drawVacateAnnouncedOrigin", [
        f"    sub {name('sanLift', square, piece)} by {name('tile', square, '.')} {ORIGIN};"
        for square in range(SLOTS) for piece in PIECES[1:]
    ])
    lines += _dispatch("drawProjectAnnouncedOrigin", "drawVacateAnnouncedOrigin")
    lines += _dispatch("drawNormalizeAnnouncedBoard", "sanSharedRestore")
    flags = tuple(glyph for level in FLAGS for glyph in level)
    first = [name("tile", 0, piece) for piece in PIECES] * len(FLAGS)
    lines.append(single_lookup("drawResetAnnouncedFirst", group(flags), "[" + " ".join(first) + "]"))
    vacancies = (name("tile", square, ".") for square in range(SLOTS) for _ in PIECES)
    lines.append(single_lookup("drawRestoreAnnouncedLanding", "@SANBase", "[" + " ".join(vacancies) + "]"))
    for index, piece in enumerate(PIECES[1:], 1):
        lines.append(single_lookup(f"drawRestoreAnnouncedOrigin{index}", board_class(("tile",), "."),
                                   board_class(("tile",), piece)))
    lines += _lookup("drawUndoAnnouncedChange", [
        f"    sub @SANBase' lookup drawRestoreAnnouncedLanding {LANDING};",
        *(f"    sub {board_class(('tile',), '.')}' lookup drawRestoreAnnouncedOrigin{index} {ORIGIN} repeatHead{piece};"
          for index, piece in enumerate(PIECES[1:], 1)),
    ], "UseMarkFilteringSet @DrawAnnouncedUndo")
    lines += _dispatch("drawUndoAnnouncedBoard", "drawUndoAnnouncedChange")
    valid = []
    invalid = []
    for side, stopped in zip("WB", STOPPED):
        commit = f"[sanCommit{side} sanCommit{side}EP]"
        accepted = f"drawAcceptAnnouncedQueue{side}"
        rejected = f"drawRefuseAnnouncedQueue{side}"
        queued = "@SANWhiteQueue" if side == "W" else "@SANBlackQueue"
        trials = tuple(castle.trial for castle in CASTLES if castle.side == side)
        refused = group([queued, *trials, f"sanTrial{side}", f"sanCommit{side}", f"sanCommit{side}EP",
                         f"sanIllegal{side}", f"sanAmbig{side}"])
        lines.extend((single_lookup(accepted, commit, stopped), single_lookup(rejected, refused, f"sanIllegal{side}")))
        valid.append(f"    sub @DrawAnnouncedSuccess' {commit}' lookup {accepted} {READY}' lookup drawAcceptAnnouncedThree;")
        invalid.append(f"    sub @Sq00' {refused}' lookup {rejected} {READY}' lookup drawRefuseAnnouncedThree;")
    lines += _lookup("drawSettleAnnouncedQueue", [*valid, *invalid], "UseMarkFilteringSet @DrawAnnouncedOutcome")
    lines += _lookup("drawRejectAnnouncedQueue", invalid, "UseMarkFilteringSet @DrawAnnouncedOutcome")
    return lines + _trial()


def _would_lose_rights():
    for castle in CASTLES:
        for square, piece in ((castle.king, castle.king_piece), (castle.rook, castle.rook_piece)):
            slots = [f"@Sq{i:02}" if i != square else name("sanLift", square, piece) for i in range(SLOTS)]
            slots[0] += "' lookup drawRejectAnnouncedQueue"
            yield f"    sub {' '.join(slots)} @CastleAllows{castle.key} @SANCommit {READY};"


def _trial():
    comparison = [
        lookup for distance in range(4, WINDOW + 1, 2)
        for lookup in (f"repCheckBoard{distance - 1}", f"repAgree{distance}", "repResetBoard")
    ]
    steps = (
        "drawProjectAnnouncedLanding", "drawProjectAnnouncedOrigin", "drawNormalizeAnnouncedBoard",
        *comparison, "drawSettleAnnouncedQueue", "drawResetAnnouncedFirst", "drawUndoAnnouncedBoard",
    )
    apply = " ".join(f"lookup {lookup}" for lookup in steps)
    tail = " ".join(f"@Sq{i:02}" for i in range(1, SLOTS))
    return _lookup("drawAnnounceThreeStart", [
        *_would_lose_rights(),
        f"    sub @RepeatMeta @Sq00' {apply} {tail} @CastleRights @SANCommit {READY} @DrawProposedQuiet;",
        f"    sub @Sq00' lookup drawRejectAnnouncedQueue {tail} @CastleRights @DrawAnnouncedQueues {READY};",
    ], TAPE)


def selection():
    """Scan the full position only for a complete announced move."""
    return [
        f"    sub @Sq00' lookup drawAnnounceThreeStart {origin}@DrawAnnouncedQueues {READY};"
        for origin in ("@SANLifted ", "")
    ]


def _eligible_queue():
    for side, word in (("W", "White"), ("B", "Black")):
        yield f"@SAN{word}Queue"
        yield f"sanTrial{side}"
        yield f"sanCommit{side}"
        yield f"sanCommit{side}EP"
        yield f"sanIllegal{side}"
        yield f"sanAmbig{side}"
    yield from (castle.trial for castle in CASTLES)
