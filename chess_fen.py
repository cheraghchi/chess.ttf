# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Open a position from a six-field FEN using standard GSUB substitutions."""

from board_geom import PIECES, SIDE, SLOTS, board_class, group, name, named_lookup, single_lookup
from chess_castle import CASTLES
from chess_draw_clock import TENS, UNITS
from chess_last_move import active
from san_game import UNASSISTED
from san_lex import scoped_glyph

START = "fenInput"
START_SOLO = "fenInputSolo"
PROMPT = "fenSetupPrompt"
READY = "fenReady"
READY_SOLO = "fenReadySolo"
DATA = "fenData"
END = "fenBodyEnd"
SIZED = "fenSized"
VALID = "fenValid"
DROP = "fenDrop"
SLASH = "fenSlash"
RANK_BOUNDARIES = tuple(f"fenRank{rank}" for rank in range(SIDE, 1, -1))
DIGIT_KEEPERS = tuple(f"fenRun{count}" for count in range(1, SIDE + 1))
SIDES = {"w": "fenTurnWhite", "b": "fenTurnBlack"}
RIGHTS = tuple(f"fenRights{mask:02}" for mask in range(16))
NO_EP = "fenNoEp"
EP_SQUARES = tuple(range(2 * SIDE, 3 * SIDE)) + tuple(range(5 * SIDE, 6 * SIDE))
EP_FIELDS = {square: f"fenEp{square:02}" for square in EP_SQUARES}
BLACK_QUEUE = ("fenQueueBlack", "fenQueueBlackEP")
FINISH = {
    (True, False): ("fenFinishWhite", "sanQueueW"),
    (True, True): ("fenFinishWhiteEP", "sanQueueWEP"),
    (False, False): ("fenFinishBlack", BLACK_QUEUE[0]),
    (False, True): ("fenFinishBlackEP", BLACK_QUEUE[1]),
}
MATERIAL = PIECES[1:] + "/12345678"
COMMANDS = (("fen", START), ("no-eval-fen", START_SOLO))


def _raw(char):
    return f"uni{ord(char):04X}"


def _class(label, glyphs):
    return f"@{label} = [{' '.join(glyphs)}];"


def _lookup(label, lines, flag="0"):
    return named_lookup(label, lines, lookup_flag=flag, extension=False)


def _keyword(text):
    return [group([_raw(char.lower()), _raw(char.upper())]) for char in text]


def _prompt_glyph():
    import pathops
    from chess_type import text_width, write_text

    outline = pathops.Path()
    lines = (
        ("Load a FEN position", 1260, 430, "display"),
        ("Paste six FEN fields after the command.", 850, 272, "regular"),
        ("Type ; to open the board.", 530, 272, "regular"),
    )
    for text, baseline, size, weight in lines:
        write_text(outline, text, 100, baseline, size, weight=weight)
    width = max(text_width(text, size, weight=weight) for text, _, size, weight in lines)
    return PROMPT, outline, round(width + 200)


def glyphs():
    yield _prompt_glyph()
    controls = (START, START_SOLO, READY, READY_SOLO, DATA, END, SIZED, VALID, DROP, SLASH, *RANK_BOUNDARIES,
                *DIGIT_KEEPERS, *SIDES.values(), *RIGHTS, NO_EP, *EP_FIELDS.values(), *BLACK_QUEUE,
                *(marker for marker, _ in FINISH.values()))
    yield from ((glyph, None, 0) for glyph in controls)


def _rights_text(mask):
    return "".join(castle.key[-1] if castle.side == "W" else castle.key[-1].lower()
                   for castle in CASTLES if mask & castle.bit) or "-"


def _ep_text(square):
    return chr(ord("a") + square % SIDE) + str(1 + square // SIDE)


def _castling():
    return _lookup("fenDecodeRights", [
        f"    sub {' '.join(_raw(char) for char in _rights_text(mask) + ' ')} by {marker};"
        for mask, marker in enumerate(RIGHTS)
    ])


def _en_passant():
    result = []
    for white, side in ((True, "White"), (False, "Black")):
        squares = EP_SQUARES[SIDE:] if white else EP_SQUARES[:SIDE]
        result += _lookup("fenDecodeEp" + side, [
            f"    sub {_raw('-')} {_raw(' ')} by {NO_EP};",
            *(f"    sub {' '.join(_raw(char) for char in _ep_text(square) + ' ')} by {EP_FIELDS[square]};"
              for square in squares),
        ])
    return result


def _clock():
    digits = [_raw(char) for char in "0123456789"]
    return [
        *_lookup("fenClockSingle", [
            f"    sub {source} by {TENS[0]} {unit};" for source, unit in zip(digits, UNITS)
        ]),
        single_lookup("fenClockTens", "@FenDigits", group(TENS[:10])),
        single_lookup("fenClockHundred", group(digits[:5]), group(TENS[10:15])),
        single_lookup("fenClockUnits", "@FenDigits", group(UNITS)),
        single_lookup("fenClockClampTens", "@FenDigits", TENS[15]),
        single_lookup("fenClockClampUnits", "@FenDigits", UNITS[0]),
        single_lookup("fenDropToken", "@FenDigits", DROP),
    ]


def _indices():
    result = []
    for rank in range(SIDE):
        squares = range(rank * SIDE, (rank + 1) * SIDE)
        blanks = [name("tile", square, ".") for square in squares]
        scan = f"FenCopyScan{rank}"
        result.append(_class(f"FenCopyTargets{rank}", blanks))
        result.append(_class(scan, [f"@FenCopyTargets{rank}",
                                    *(name("sanTarget", square, piece) for square in squares for piece in PIECES)]))
        copies = []
        for file, (square, blank) in enumerate(zip(squares, blanks)):
            tail = " ".join([*[f"@{scan}"] * (SIDE - 1 - file), DATA, *[f"@{scan}"] * file])
            copies.extend(f"    sub {blank}' lookup fenPut{piece} {tail} {name('sanTarget', square, piece)};"
                          for piece in PIECES[1:])
        result += _lookup(f"fenCopyRank{rank}", copies, f"UseMarkFilteringSet @{scan}")
    return result


def _starting_highlights():
    decorate = []
    side_checks = []
    for side, rank, step, pawn in (("White", 5, -SIDE, "p"), ("Black", 2, SIDE, "P")):
        scan = f"FenEpScan{side}"
        squares = range((rank - 1) * SIDE, (rank + 2) * SIDE)
        targets = []
        checks = []
        for square in range(rank * SIDE, (rank + 1) * SIDE):
            victim, origin = square + step, square - step
            position = {origin: name("tile", origin, "."), square: name("tile", square, "."),
                        victim: name("tile", victim, pawn)}
            # A regular FEN may have an EP square without an adjacent enemy
            # pawn, but the double push must still fit the loaded board.
            for index in (origin, victim):
                glyph = position[index]
                decorate.append(f"    sub {glyph} by {glyph} {active(index)};")
                targets.append(glyph)
                cells = " ".join(position.get(slot, f"@Sq{slot:02}") +
                                 ("' lookup fenDecoratePrevious" if slot == index else "") for slot in squares)
                checks.append(f"    sub {cells} {DATA} @FenSides {_raw(' ')} @FenRights {EP_FIELDS[square]};")
        side_checks.extend((_class(scan, [f"@Sq{slot:02}" for slot in squares]),
                            _class(f"FenEpTargets{side}", targets)))
        side_checks += _lookup(f"fenMarkEp{side}", checks, f"UseMarkFilteringSet @{scan}")
    return [*_lookup("fenDecoratePrevious", decorate), *side_checks]


def definitions(extra_spaces=()):
    digits = [_raw(char) for char in "0123456789"]
    body = [scoped_glyph(char) for char in MATERIAL]
    recorded = board_class(("sanTarget",), PIECES)
    return [
        _class("FenPromptContinuation", ("@SANCommandContinuation", ".notdef", _raw(" "),
                                         _raw(";"), _raw("?"), *extra_spaces)),
        single_lookup("fenShowSetupPrompt", _raw(chr(92)), PROMPT),
        _class("FenMarks", [DROP, SLASH, *RANK_BOUNDARIES, *DIGIT_KEEPERS]),
        _class("FenStarts", [START, START_SOLO]),
        _class("FenReadies", [READY, READY_SOLO]),
        _class("FenRawMaterial", [_raw(char) for char in MATERIAL]),
        _class("FenScopedMaterial", body),
        _class("FenOuterRank", ["cell.empty", *("cell." + p for p in PIECES[1:] if p not in "Pp")]),
        _class("FenDigits", digits),
        _class("FenPositiveDigit", digits[1:]),
        _class("FenSides", SIDES.values()),
        _class("FenRights", RIGHTS),
        _class("FenRightsInitial", [_raw(char) for char in "-KQkq"]),
        _class("FenEpInitial", [_raw(char) for char in "-abcdefgh"]),
        _class("FenEpWhite", [EP_FIELDS[square] for square in EP_SQUARES[SIDE:]]),
        _class("FenEpBlack", [EP_FIELDS[square] for square in EP_SQUARES[:SIDE]]),
        _class("FenEpFields", [NO_EP, "@FenEpWhite", "@FenEpBlack"]),
        _class("FenRankScan", ["@Normal", SLASH, *RANK_BOUNDARIES]),
        f"@FenIndexed = {recorded};",
        _class("FenBodyCleanup", ["@FenIndexed", *RANK_BOUNDARIES, *DIGIT_KEEPERS, VALID]),
        _class("FenKingScan", ["cell.K", "cell.k"]),
        single_lookup("fenAcceptTape", "@FenStarts", "@FenReadies"),
        *(single_lookup(marker, _raw(";"), marker) for marker, _ in FINISH.values()),
        single_lookup("fenStoreRights", "@FenRights", "@CastleRights"),
        *(single_lookup(f"fenPut{piece}", board_class(("tile",), "."),
                        board_class(("tile",), piece)) for piece in PIECES[1:]),
        *_castling(),
        *_en_passant(),
        *_clock(),
        *_indices(),
        *_starting_highlights(),
    ]


def _ranks():
    boundaries = ("@FenStarts", *RANK_BOUNDARIES)
    for row, begin in enumerate(boundaries):
        cells = " ".join(["@FenOuterRank" if row in (0, SIDE - 1) else "@Normal"] * SIDE)
        end = END if row == SIDE - 1 else SLASH
        next_marker = SIZED if row == SIDE - 1 else RANK_BOUNDARIES[row]
        yield f"    sub {begin} {cells} {end}' by {next_marker};"


def _accept():
    space = _raw(" ")
    semi = _raw(";")
    for (white, ep), (marker, _) in FINISH.items():
        turn = SIDES["w"] if white else SIDES["b"]
        ep_field = ("@FenEpWhite" if white else "@FenEpBlack") if ep else NO_EP
        for half_digits in range(1, 4):
            for full_digits in range(1, 7):
                # Both nested substitutions preserve glyph count and position.
                fields = [VALID, turn, space, "@FenRights", ep_field,
                          *(["@FenDigits"] * half_digits), space, "@FenPositiveDigit",
                          *(["@FenDigits"] * (full_digits - 1)), semi]
                marked = " ".join(field + "'" for field in fields)
                yield f"    sub @FenStarts' lookup fenAcceptTape {marked} lookup {marker};"


def _rank_indices():
    for row in range(SIDE):
        rank = SIDE - 1 - row
        before = " ".join(("@FenReadies", *RANK_BOUNDARIES[:row]))
        cells = " ".join(f"@Normal' lookup paint{i:02} lookup sanMakeTarget{i:02}"
                         for i in range(rank * SIDE, (rank + 1) * SIDE))
        yield f"    sub {before} {cells};"


def _clock_values():
    prefix = f"{DATA} @FenSides {_raw(' ')} @FenRights @FenEpFields"
    space = _raw(" ")
    yield f"    sub {prefix} @FenDigits' lookup fenClockSingle {space};"
    yield f"    sub {prefix} @FenDigits' lookup fenClockTens @FenDigits' lookup fenClockUnits {space};"
    for lead, tens, tens_lookup, unit_lookup in (
        (_raw("0"), "@FenDigits", "fenClockTens", "fenClockUnits"),
        (_raw("1"), group(_raw(c) for c in "01234"), "fenClockHundred", "fenClockUnits"),
        (_raw("1"), group(_raw(c) for c in "56789"), "fenClockClampTens", "fenClockClampUnits"),
        (group(_raw(c) for c in "23456789"), "@FenDigits", "fenClockClampTens", "fenClockClampUnits"),
    ):
        yield f"    sub {prefix} {lead}' lookup fenDropToken {tens}' lookup {tens_lookup} @FenDigits' lookup {unit_lookup} {space};"


def _fallback():
    def clipboard_text(content):
        return " ".join(_raw(char) for char in content)

    # These are used only before the ordinary opening stage; no live board
    # involves unindexed cell glyphs yet.
    return [
        *_lookup("fenFallbackSimple", [
            f"    sub {SLASH} by {_raw('/')};",
            f"    sub {group(RANK_BOUNDARIES)} by {_raw('/')};",
            f"    sub [{END} {SIZED} {VALID}] by {_raw(' ')};",
            f"    sub {SIDES['w']} by {_raw('w')};",
            f"    sub {SIDES['b']} by {_raw('b')};",
            *(f"    sub cell.{piece} by {_raw(piece)};" for piece in PIECES[1:]),
            *(f"    sub {marker} by {_raw(str(count))};" for count, marker in enumerate(DIGIT_KEEPERS, 1)),
        ]),
        *_lookup("fenFallbackEmpties", ["    sub cell.empty by NULL;"]),
        *_lookup("fenFallbackFields", [
            f"    sub {START} by {clipboard_text(chr(92) + 'fen ')};",
            f"    sub {START_SOLO} by {clipboard_text(chr(92) + 'no-eval-fen ')};",
            f"    sub {NO_EP} by {clipboard_text('- ')};",
            *(f"    sub {marker} by {clipboard_text(_rights_text(mask) + ' ')};"
              for mask, marker in enumerate(RIGHTS)),
            *(f"    sub {ep} by {clipboard_text(_ep_text(square) + ' ')};" for square, ep in EP_FIELDS.items()),
        ]),
    ]


def program_before():
    """Build the indexed position before the normal SAN lexer runs."""
    blank_board = " ".join(name("tile", square, ".") for square in range(SLOTS))
    space = _raw(" ")
    commands = []
    prompts = []
    escape = _raw(chr(92))
    for keyword, marker in COMMANDS:
        command = _keyword(keyword)
        commands.append(f"    sub {escape} {' '.join(command)} {space} by {marker};")
        for ending in ((*command, space), command):
            typed = " ".join(f"{glyph}'" for glyph in (escape, *ending))
            erase = " ".join(f"{glyph}' lookup sanEraseCommandGlyph" for glyph in ending)
            prompts.append(f"    ignore sub {typed} @FenPromptContinuation;")
            prompts.append(f"    sub {escape}' lookup fenShowSetupPrompt {erase};")
    return [
        *_lookup("fenPromptWhenEmpty", prompts),
        *_lookup("fenOpenCommand", commands),
        *_lookup("fenScopeMaterial", [
            "    sub [@FenStarts @FenScopedMaterial] @FenRawMaterial' by @FenScopedMaterial;",
            f"    sub [@FenStarts @FenScopedMaterial] {space}' by {END};",
        ]),
        *_lookup("fenMaterialPieces", [
            *(f"    sub {scoped_glyph(piece)} by cell.{piece};" for piece in PIECES[1:]),
            f"    sub {scoped_glyph('/')} by {SLASH};",
        ]),
        *_lookup("fenMaterialCounts", [
            f"    sub {scoped_glyph(str(count))} by {keeper} {' '.join(['cell.empty'] * count)};"
            for count, keeper in enumerate(DIGIT_KEEPERS, 1)
        ]),
        *_lookup("fenCheckRanks", _ranks(), "UseMarkFilteringSet @FenRankScan"),
        *_lookup("fenCheckKings", [
            f"    sub @FenStarts cell.K cell.k {SIZED}' by {VALID};",
            f"    sub @FenStarts cell.k cell.K {SIZED}' by {VALID};",
        ], "UseMarkFilteringSet @FenKingScan"),
        *_lookup("fenReadTurn", [
            f"    sub {VALID} {_raw(char)}' {space} by {turn};" for char, turn in SIDES.items()
        ]),
        *_lookup("fenReadRights", [
            f"    sub @FenSides {space} @FenRightsInitial' lookup fenDecodeRights;",
        ]),
        *_lookup("fenReadEp", [
            f"    sub {turn} {space} @FenRights @FenEpInitial' lookup fenDecodeEp{side};"
            for turn, side in zip(SIDES.values(), ("White", "Black"))
        ]),
        *_lookup("fenValidateRecord", _accept(), "IgnoreMarks"),
        *_lookup("fenNumberSquares", _rank_indices(), "UseMarkFilteringSet @FenRankScan"),
        *_lookup("fenOpenTape", [
            f"    sub {READY} by scoreOpened panel {blank_board} {DATA};",
            f"    sub {READY_SOLO} by {UNASSISTED} scoreOpened panel {blank_board} {DATA};",
        ]),
        *_lookup("fenCopySquares", [
            f"    sub @FenCopyTargets{rank}' lookup fenCopyRank{rank};" for rank in range(SIDE)
        ]),
        *_lookup("fenDiscardMaterial", [f"    sub [{DATA} {DROP}] @FenBodyCleanup' by {DROP};"]),
        *_lookup("fenRemoveMaterial", [f"    sub {DROP} by NULL;"]),
        *_lookup("fenMaybeHighlight", [f"    sub @FenEpTargets{side}' lookup fenMarkEp{side};"
                                       for side in ("White", "Black")]),
        *_lookup("fenClockValues", _clock_values()),
        *_lookup("fenKeepRights", [
            f"    sub {DATA} @FenSides {space} @FenRights' lookup fenStoreRights;",
        ]),
        *_lookup("fenDiscardScalarText", [
            f"    sub {DATA} @FenSides' by {DROP};",
            f"    sub {DATA} {DROP} {space}' by {DROP};",
            f"    sub @CastleRights @FenEpFields' by {DROP};",
            f"    sub @DrawClockUnits {space}' by {DROP};",
            f"    sub {DROP} @FenDigits' by {DROP};",
        ]),
        *_lookup("fenClearFields", [f"    sub [{DATA} {DROP}] by NULL;"]),
        *_lookup("fenOpenQueue", [
            f"    sub {marker} by {queue} sanLexBound;" for marker, queue in FINISH.values()
        ]),
        *_fallback(),
    ]


def open_black():
    return _lookup("fenActivateBlack", [
        f"    sub {BLACK_QUEUE[0]} by score00W sanQueueB;",
        f"    sub {BLACK_QUEUE[1]} by score00W sanQueueBEP;",
    ])
