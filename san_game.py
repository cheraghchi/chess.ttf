"""Reusable GSUB stages for interpreting ordinary algebraic position edits."""

from board_geom import PIECES, SLOTS, at, board_class, group, name, named_lookup, single_lookup
import chess_castle
import san_ep
import san_lex
import san_path
import san_pins
import san_safety

KINDS = "PNBRQK"
BOARD_MOVERS = PIECES[1:]
DUAL_MODES = ("both", "split", "center")
UNASSISTED = "chessUnassisted"
PROMOTION_RANKS = {"W": 7, "B": 0}
SAN_QUEUES = ("sanQueueW", "sanQueueB", "sanQueueWEP", "sanQueueBEP")
QUEUE_ROLES = {
    "W": ("sanQueueW", "sanQueueWEP", "sanTrialW", "sanCommitW", "sanCommitWEP", "sanIllegalW", "sanAmbigW"),
    "B": ("sanQueueB", "sanQueueBEP", "sanTrialB", "sanCommitB", "sanCommitBEP", "sanIllegalB", "sanAmbigB"),
}
EXTRA_PANELS = {
    "panelIllegal": "ILLEGAL MOVE",
    "panelAmbiguous": "ADD ORIGIN",
    "panelSpecial": "SPECIAL MOVE",
    "panelLimit": "MOVE LIMIT",
    "panelCheckLimit": "CHECK / MOVE LIMIT",
}


def glyph_names(history=False, solo=False):
    intermediates = [prefix + suffix for prefix in ("sanHalf", "sanLast")
                     for suffix in ("W", "B", "WEP", "BEP")]
    dual = [name for mode in DUAL_MODES for name in (
        f"sanStart{mode.title()}", f"{mode}Flag",
    )] if history else []
    unassisted = [UNASSISTED, *(_unassisted_start(target) for _, target in _command_targets(history))] if history else []
    legacy = ["sanPasteBlack"] if not history else []
    solo_names = []
    if solo:
        import chess_solo
        solo_names = [*[target for _, target in chess_solo.COMMANDS], *chess_solo.glyph_names()]
    return ["sanStart", "sanStartBlack", *legacy, *dual, *unassisted, *solo_names,
            *(chess_castle.glyph_names() if history else []),
            *[v for roles in QUEUE_ROLES.values() for v in roles], *intermediates,
            *san_lex.glyph_names(paste=not history)]


def glyphs_with_text():
    # Input left after an error or the move limit remains visibly readable.
    entries = {"sanAny": ""}
    for i in range(8):
        entries[f"sanFile{i}"] = chr(ord("a") + i)
        entries[f"sanRank{i}"] = str(i + 1)
    for p in KINDS:
        entries[f"sanKind.{p}"] = "" if p == "P" else p
        entries[f"sanKind.{p}x"] = (" " if p == "P" else p) + "x"
    for i in range(SLOTS):
        coordinate = f"{chr(ord('a') + i % 8)}{i // 8 + 1}"
        entries[f"sanCoord{i:02}"] = coordinate
        entries[f"sanSquare{i:02}"] = coordinate
    return entries


def states(filter_pinned=True, history=False):
    return (
        san_path.states() | san_safety.states()
        | (san_pins.states() if filter_pinned else {})
        | (san_ep.states() if history else {})
    )


def _declare(label, glyphs):
    return f"@{label} = {group(glyphs)};"


def _promotion_declarations():
    choices = [san_lex.promotion_coordinate(i, piece)
               for i in range(SLOTS) for piece in san_lex.PROMOTION_PIECES]
    yield _declare("SANPromotionCoordinates", choices)
    yield "@SANMoveCoordinates = [@SANCoordinates @SANPromotionCoordinates];"
    for side, rank in PROMOTION_RANKS.items():
        squares = range(rank * 8, (rank + 1) * 8)
        ordinary = [f"sanCoord{i:02}" for i in range(SLOTS) if i not in squares]
        yield _declare("SANPawnCoordinates" + side, [
            *ordinary, *(san_lex.promotion_coordinate(i, piece)
                         for i in squares for piece in san_lex.PROMOTION_PIECES),
        ])
        yield _declare("SANPromotionPut" + side, [name("sanPut", i, p) for i in squares for p in PIECES])
        for piece in san_lex.PROMOTION_PIECES:
            yield _declare("SANPromotion" + side + piece, [san_lex.promotion_coordinate(i, piece) for i in squares])


def _checked_notation():
    """Probe the enemy king on the committed board before scoring the move."""
    watch = []
    probes = []
    for turn, mover, enemy, king in (("W", "White", "Black", "k"), ("B", "Black", "White", "K")):
        mark = "sanWatchScored" + enemy
        watch.append(single_lookup(mark, f"@SAN{enemy}King", board_class(("sanWatch",), king)))
        for after in (f"@SAN{mover}King ", ""):
            probes.append(f"    sub @SAN{enemy}King' lookup {mark} lookup sanSharedSafety "
                          f"{after}[sanCommit{turn} sanCommit{turn}EP];")
    checked = "@SanSafetyBadWatch"
    ends = [
        ("@SANCommit @SANAnyKind @SANQualifiers", "@SANMoveCoordinates"),
        ("@SANCommit", "@CastleNotation"),
    ]
    coordinates = [
        *(f"sanCoord{i:02}" for i in range(SLOTS)),
        *(san_lex.promotion_coordinate(i, piece) for rank in PROMOTION_RANKS.values()
          for i in range(rank * 8, (rank + 1) * 8) for piece in san_lex.PROMOTION_PIECES),
        *chess_castle.TOKENS,
    ]
    notes = []
    for stem, destination in ends:
        notes.extend([
            f"    sub {checked} {stem} {destination} @SANAnnotations' lookup sanScoredKeepCheck;",
            f"    sub {stem} {destination} @SANAnnotations' lookup sanScoredRemoveNote;",
            f"    ignore sub {stem} {destination}' @SANAnnotations;",
            f"    sub {checked} {stem} {destination}' lookup sanScoredInsertCheck;",
        ])
    return [
        *watch,
        *named_lookup("sanScoredKingSafety", probes,
                      lookup_flag="UseMarkFilteringSet @SANBothKings", extension=False),
        single_lookup("sanScoredKeepCheck", "@SANAnnotations", "sanNotePlus"),
        single_lookup("sanScoredRemoveNote", "@SANAnnotations", "NULL"),
        *named_lookup("sanScoredInsertCheck", [
            f"    sub {coord} by {coord} sanNotePlus;" for coord in coordinates
        ], extension=False),
        *named_lookup("sanScoredNormalizeNote", notes,
                      lookup_flag="UseMarkFilteringSet @SanSafetyBadWatch", extension=False),
    ]


def _simple_declarations(history=False):
    result = [
        _declare("SANQuiet", [f"sanKind.{p}" for p in KINDS]),
        _declare("SANCapture", [*[f"sanKind.{p}x" for p in KINDS], "sanKind.BPx"]),
        "@SANAnyKind = [@SANQuiet @SANCapture];",
        _declare("SANCoordinates", [f"sanCoord{i:02}" for i in range(SLOTS)]),
        *(_promotion_declarations() if history else ["@SANMoveCoordinates = [@SANCoordinates];"]),
        _declare("SANQualifiers", ["sanAny", *[f"sanFile{i}" for i in range(8)], *[f"sanRank{i}" for i in range(8)],
                                    *[f"sanSquare{i:02}" for i in range(SLOTS)]]),
        _declare("SANWhiteQueue", SAN_QUEUES[::2]),
        _declare("SANBlackQueue", SAN_QUEUES[1::2]),
        "@SANQueues = [@SANWhiteQueue @SANBlackQueue];",
        _declare("SANCommit", ["sanCommitW", "sanCommitB", "sanCommitWEP", "sanCommitBEP"]),
        f"@SANBase = {board_class(('tile',), PIECES)};",
        f"@SANYES = {board_class(('sanYes',), BOARD_MOVERS)};",
        f"@SANLifted = {board_class(('sanLift',), BOARD_MOVERS)};",
        f"@SANLiftPawn = {board_class(('sanLift',), 'Pp')};",
        f"@SANLiftBishop = {board_class(('sanLift',), 'Bb')};",
        f"@SANWhiteKingLift = {board_class(('sanLift',), 'K')};",
        f"@SANBlackKingLift = {board_class(('sanLift',), 'k')};",
        f"@SANOtherLift = {board_class(('sanLift',), 'PNBRQpnbrq')};",
        f"@SANLanding = {board_class(('sanTarget',), PIECES)};",
        f"@SANPut = {board_class(('sanPut',), PIECES)};",
        f"@SANKWhite = {board_class(('sanKWhite',), PIECES)};",
        f"@SANKBlack = {board_class(('sanKBlack',), PIECES)};",
        "@SANCombinedLanding = [@SANPut @SANKWhite @SANKBlack];",
        "@SANPair = [@SANLifted @SANLanding @SANCombinedLanding];",
        f"@SANWhiteKing = {board_class(('tile',), 'K')};",
        f"@SANBlackKing = {board_class(('tile',), 'k')};",
        "@SANBothKings = [@SANWhiteKing @SANBlackKing];",
        _declare("SANBadKing", [name(state, i, p)
                               for state, symbols in (("sanBadWatch", "Kk"), ("sanBadW", PIECES), ("sanBadB", PIECES))
                               for i in range(SLOTS) for p in symbols]),
    ]
    for piece in BOARD_MOVERS:
        label = piece if piece.isupper() else "dark" + piece.upper()
        result.append(f"@SANLift{label} = {board_class(('sanLift',), piece)};")
    for i in range(SLOTS):
        result.append(single_lookup(f"sanMakeSource{i:02}", at(i, BOARD_MOVERS), at(i, BOARD_MOVERS, ("sanTry",))))
        result.append(single_lookup(f"sanMakeTarget{i:02}", at(i), at(i, PIECES, ("sanTarget",))))
    return result


def _select(history=False):
    for i in range(SLOTS):
        tail = " ".join(f"@Sq{k:02}" for k in range(i + 1, SLOTS))
        context = f" {tail} " if tail else " "
        qualifier = group(["sanAny", f"sanFile{i % 8}", f"sanRank{i // 8}", f"sanSquare{i:02}"])
        for white in (True, False):
            side = "W" if white else "B"
            queue = "@SANWhiteQueue" if white else "@SANBlackQueue"
            for piece in KINDS:
                symbol = piece if white else piece.lower()
                alternate = ["sanKind.BPx"] if piece == "B" or (piece == "P" and i % 8 == 1) else []
                kinds = group([f"sanKind.{piece}", f"sanKind.{piece}x", *alternate])
                coords = f"@SANPawnCoordinates{side}" if history and piece == "P" else "@SANCoordinates"
                yield f"    sub {at(i, symbol)}' lookup sanMakeSource{i:02}{context}{queue} {kinds} {qualifier} {coords};"
            opposing = "pnbrq" if white else "PNBRQ"
            for pieces, kinds in ((".", "@SANQuiet"), (opposing, "@SANCapture")):
                yield f"    sub {at(i, pieces)}' lookup sanMakeTarget{i:02}{context}{queue} {kinds} @SANQualifiers sanCoord{i:02};"
            if history and i // 8 == PROMOTION_RANKS[side]:
                coords = group(san_lex.promotion_coordinate(i, piece) for piece in san_lex.PROMOTION_PIECES)
                for pieces, kind in ((".", "sanKind.P"), (opposing, "sanKind.Px")):
                    yield f"    sub {at(i, pieces)}' lookup sanMakeTarget{i:02}{context}{queue} {kind} @SANQualifiers {coords};"


def definitions(filter_pinned=True, history_turns=0):
    history = bool(history_turns)
    history_definitions = []
    if history:
        import chess_history
        import chess_last_move
        history_definitions = (
            chess_history.definitions(history_turns)
            + chess_last_move.game_definitions(chess_castle.CASTLES)
            + san_ep.definitions()
        )
    return [
        *san_lex.definitions(paste=not history),
        *_simple_declarations(history=history),
        _declare("SANScratch", [name(state, slot, value)
                                for state, symbols in states(filter_pinned, history=history).items()
                                for slot in range(SLOTS) for value in symbols]),
        *san_path.definitions(board_marks=history),
        *(san_pins.definitions(history=history) if filter_pinned else []),
        *san_safety.definitions(board_marks=history),
        "@SANSafetyInput = [@SanSafetyKingWhite @SanSafetyKingBlack];",
        *named_lookup("sanSharedGeometry", san_path.dispatch(), extension=False),
        *named_lookup("sanSharedSafety", san_safety.dispatch(), extension=False),
        *_trial_definitions(),
        *named_lookup("sanSharedDestination", _commit(history=history),
                      lookup_flag="UseMarkFilteringSet @SANPair", extension=False),
        *named_lookup("sanSharedRestore", _restore(filter_pinned, history=history), extension=False),
        *history_definitions,
        *(chess_castle.definitions(track_repetition=True) if history else []),
        *_resolution_definitions(history, filter_pinned),
        *(_checked_notation() if history else []),
        *named_lookup("sanSelectSquares", _select(history=history),
                      lookup_flag="UseMarkFilteringSet @Board" if history else "0"),
    ]


def _command_targets(history):
    if not history:
        return (("chessb", "sanStartBlack"), ("pgnb", "sanPasteBlack"),
                ("chess", "sanStart"), ("pgn", san_lex.PASTE_START))
    dual = [(f"{mode}-chess", f"sanStart{mode.title()}") for mode in DUAL_MODES]
    return (("chess", "sanStart"), ("flip-chess", "sanStartBlack"), *dual)


def _unassisted_start(target):
    return f"{target}Unassisted"


def _history_commands(solo=False):
    modes = _command_targets(history=True)
    unassisted = [(f"no-eval-{command}", _unassisted_start(target)) for command, target in modes]
    # Keep command spellings from published releases working in saved games.
    legacy_modes = [(command.replace("-", ""), target) for command, target in modes if "-" in command]
    legacy_unassisted = [(f"solo{command.replace('-', '')}", _unassisted_start(target))
                         for command, target in modes]
    solo_commands = ()
    if solo:
        import chess_solo
        solo_commands = chess_solo.COMMANDS
    return (*modes, *unassisted, *legacy_modes, *legacy_unassisted, *solo_commands)


def _literal(char):
    return f"uni{ord(char):04X}"


def command_definitions(continuations, solo=False):
    """Keep command edits callable only within a completed escape match."""
    commands = _history_commands(solo)
    erased = group(_literal(chr(code)) for code in range(32, 127))
    starters = dict.fromkeys(target for _, target in commands)
    return [
        _declare("SANCommandContinuation", continuations),
        f"@ChessOptionMarks = [{UNASSISTED}];",
        single_lookup("sanEraseCommandGlyph", erased, "sanLexDrop"),
        *(single_lookup("sanOpen" + target, "uni005C", target) for target in starters),
    ]


def setup(start, history=False, extra_spaces=(), solo=False):
    """Run the lexer before expanding the board and enter White's move queue."""
    def pattern(word):
        return [group([_literal(char), _literal(char.upper())]) for char in word]

    escape = "uni005C"
    commands = _command_targets(history)
    orientations = ["    sub sanStartBlack by reverseFlag sanStart;"]
    if history:
        for mode in DUAL_MODES:
            orientations.append(
                f"    sub sanStart{mode.title()} by {mode}Flag sanStart;",
            )
    else:
        orientations.append(f"    sub sanPasteBlack by reverseFlag {san_lex.PASTE_START};")
    if history:
        if solo:
            import chess_solo
            orientations.extend(chess_solo.orientations())
        entries = []
        for command, target in _history_commands(solo):
            lookup = "sanOpen" + target
            ending = pattern(command)
            stem = " ".join(f"{glyph}'" for glyph in [escape, *ending])
            entries.append(f"    ignore sub {stem} @SANCommandContinuation;")
            tail = " ".join(f"{glyph}' lookup sanEraseCommandGlyph" for glyph in ending)
            entries.append(f"    sub {escape}' lookup {lookup} {tail};")
        rules = named_lookup("sanEscape", entries, extension=False)
        rules += named_lookup("sanTrimCommand", ["    sub sanLexDrop by NULL;"], extension=False)
        # Add the option after erasing the command letters. Keep it before
        # the original opener to preserve orientation and lexer adjacency.
        rules += named_lookup("sanUnassisted", [
            f"    sub {_unassisted_start(target)} by {UNASSISTED} {target};" for _, target in commands
        ], extension=False)
    else:
        rules = named_lookup("sanEscape", [
            f"    sub {' '.join([escape, *pattern(command)])} by {target};" for command, target in commands
        ], extension=False)
    snapshot = " ".join([*(["scoreOpened"] if history else []), "panel", *start, "sanQueueW"])
    return [
        *rules,
        *named_lookup("sanOrientEscape", orientations, extension=False),
        *san_lex.program(commit=history, extra_spaces=extra_spaces),
        *named_lookup("sanOpenBoard", [f"    sub sanStart by {snapshot};"], extension=False),
    ]


def _arrange():
    for source, target in (("@SANWhiteKingLift", "@SANKWhite"),
                           ("@SANBlackKingLift", "@SANKBlack"), ("@SANOtherLift", "@SANPut")):
        yield f"    sub {source} @SANLanding' by {target};"
        yield f"    sub @SANLanding' {source} by {target};"


def _trial_definitions():
    watch = []
    replacements = []
    for side, friendly, enemy, king in (("W", "White", "Black", "K"), ("B", "Black", "White", "k")):
        mark = f"sanWatchTrial{side}"
        replacements.append(single_lookup(mark, f"@SAN{friendly}King", board_class(("sanWatch",), king)))
        for after in (f"@SAN{enemy}King ", ""):
            watch.append(f"    sub @SAN{friendly}King' lookup {mark} lookup sanSharedSafety "
                         f"{after}sanTrial{side};")
    return [
        *replacements,
        *named_lookup("sanWatchTrialKing", watch, lookup_flag="UseMarkFilteringSet @SANBothKings", extension=False),
        *named_lookup("sanBeginTrial", [
            "    sub @SANLifted @SANWhiteQueue' by sanTrialW;",
            "    sub @SANLifted @SANBlackQueue' by sanTrialB;",
        ], lookup_flag="UseMarkFilteringSet @SANLifted", extension=False),
        *named_lookup("sanArrangeTrial", _arrange(), lookup_flag="UseMarkFilteringSet @SANPair", extension=False),
    ]


def _resolution_definitions(history, filter_pinned):
    ambiguity = [
        "    sub @SANYES @SANYES @SANWhiteQueue' @SANAnyKind @SANQualifiers @SANMoveCoordinates by sanAmbigW;",
        "    sub @SANYES @SANYES @SANBlackQueue' @SANAnyKind @SANQualifiers @SANMoveCoordinates by sanAmbigB;",
        "    sub @SANWhiteQueue' @SANAnyKind @SANQualifiers @SANMoveCoordinates by sanIllegalW;",
        "    sub @SANBlackQueue' @SANAnyKind @SANQualifiers @SANMoveCoordinates by sanIllegalB;",
    ]
    if history:
        ambiguity += [
            "    sub @SANWhiteQueue' @CastleNotation by sanIllegalW;",
            "    sub @SANBlackQueue' @CastleNotation by sanIllegalB;",
        ]
    clear = "    sub @SANLifted' lookup lastMoveClearOrigin @SANCommit;" if history else _clear()
    return [
        *(named_lookup("sanResolvePins", san_pins.find_and_allow(), extension=False) if filter_pinned else []),
        *named_lookup("sanResolveSafety", [
            "    sub @SANBadKing sanTrialW' by sanIllegalW;",
            "    sub @SANBadKing sanTrialB' by sanIllegalB;",
            "    sub [sanTrialW sanTrialB]' @SANAnyKind by [sanCommitW sanCommitB];",
            *(chess_castle.reject_unsafe() if history else []),
        ], lookup_flag="UseMarkFilteringSet @SANBadKing", extension=False),
        *named_lookup("sanTrackPawnDouble", _track_ep(), lookup_flag="UseMarkFilteringSet @SANPair", extension=False),
        *named_lookup("sanClearCommittedOrigin", [clear],
                      lookup_flag="UseMarkFilteringSet @SANLifted", extension=False),
        *named_lookup("sanResolveAmbiguity", ambiguity, lookup_flag="UseMarkFilteringSet @SANYES", extension=False),
    ]


def _commit(history=False):
    if history:
        for side, rank in PROMOTION_RANKS.items():
            lift = "@SANLiftP" if side == "W" else "@SANLiftdarkP"
            put = f"@SANPromotionPut{side}'"
            squares = range(rank * 8, (rank + 1) * 8)
            for piece in san_lex.PROMOTION_PIECES:
                promoted = piece if side == "W" else piece.lower()
                result = "[" + " ".join(name("tile", i, promoted) for i in squares for _ in PIECES) + "]"
                first, second = (lift, put) if side == "W" else (put, lift)
                yield (f"    sub {first} {second} sanCommit{side} @SANAnyKind @SANQualifiers "
                       f"@SANPromotion{side}{piece} by {result};")
    for piece in BOARD_MOVERS:
        label = piece if piece.isupper() else "dark" + piece.upper()
        # Each old occupant on a square maps to the new piece on that square.
        result = "[" + " ".join(name("tile", i, piece) for i in range(SLOTS) for _ in PIECES) + "]"
        source = f"@SANLift{label}"
        target = f"@SANK{('White' if piece == 'K' else 'Black')}" if piece.upper() == "K" else "@SANPut"
        yield f"    sub {source} {target}' @SANCommit by {result};"
        yield f"    sub {target}' {source} @SANCommit by {result};"


def _track_ep():
    for file in range(8):
        for side, src, dst, pawn in (("W", 8 + file, 24 + file, "P"), ("B", 48 + file, 32 + file, "p")):
            source = name("sanLift", src, pawn)
            target = name("sanPut", dst, ".")
            first, second = (source, target) if src < dst else (target, source)
            yield f"    sub {first} {second} sanCommit{side}' by sanCommit{side}EP;"


def _clear():
    empty = "[" + " ".join(name("tile", i, ".") for i in range(SLOTS) for _ in BOARD_MOVERS) + "]"
    return f"    sub @SANLifted' @SANCommit by {empty};"


def _restore(filter_pinned, history=False):
    for state, symbols in states(filter_pinned, history=history).items():
        yield f"    sub {board_class((state,), symbols)} by {board_class(('tile',), symbols)};"


def _committed_selection():
    """Dispatch square rules only while the queue has a complete move."""
    castle_origins = {min(castle.king, castle.transit, castle.landing)
                      for castle in chess_castle.CASTLES}
    squares = " ".join(
        f"@Sq{slot:02}' " +
        ("lookup castleMark " if slot in castle_origins else "") +
        "lookup sanSelectSquares " + san_ep.selection_lookup(slot)
        for slot in range(SLOTS)
    )
    # The queue and notation are lookahead, so the matched input remains
    # exactly 64 glyphs within HarfBuzz's contextual limit.
    return [
        f"    sub {squares} @SANQueues @SANAnyKind @SANQualifiers @SANMoveCoordinates;",
        f"    sub {squares} @SANQueues @CastleNotation;",
    ]


def program(turn_count, filter_pinned=True, history=False, draw_material=False, keep_castle_rights=False, solo=False):
    if draw_material:
        import chess_draw
    if solo:
        import chess_solo
    if history:
        import chess_draw_claim
        import chess_draw_clock
        import chess_fen
        import chess_history
        import chess_proposed_repetition
        import chess_repetition
        stop_game = "lookup drawClockStopQueue lookup repetitionStop"
        if draw_material:
            stop_game += " lookup drawReplayStopQueue"
        stop_game += " lookup drawTryClaimThree lookup drawTryClaim50"
    rules = []
    if history:
        rules = chess_castle.initialize() + chess_draw_clock.initialize() + chess_repetition.initialize(solo=solo)
        if solo:
            rules += chess_solo.initialize()
        if draw_material:
            rules += chess_draw.replay_initial("White")
        rules += chess_draw_clock.stop_ready("White") + chess_draw_claim.replay()
    for turn in range(turn_count):
        def run(label, entries, flag="0"):
            return named_lookup(f"san{label}{turn:02}", entries, lookup_flag=flag, extension=False)

        if history:
            rules += chess_draw_claim.arm_proposed(turn, solo=solo)
            rules += run("Select", _committed_selection(), "UseMarkFilteringSet @Board")
        else:
            rules += run("Select", ["    sub @SANBase' lookup sanSelectSquares;"])
        pin_check = " lookup sanResolvePins" if filter_pinned else ""
        rules += run("Geometry", [
            f"    sub @sanPathCandidates' lookup sanSharedGeometry{pin_check};",
            *([chess_solo.clear_records()] if solo else []),
        ])
        rules += run("Lift", [
            "    ignore sub @SANYES' @SANYES;",
            "    ignore sub @SANYES @SANYES';",
            "    sub @SANYES' @SANQueues by @SANLifted;",
            "    sub @SANQueues' lookup sanBeginTrial;",
        ], "UseMarkFilteringSet @SANYES")
        rules += run("Trial", [
            "    sub @SANLanding' lookup sanArrangeTrial;",
            *(["    sub @SANEpTrialStarts' lookup sanEpPrepare;"] if history else []),
        ])
        safety = [
            "    sub @SANBothKings' lookup sanWatchTrialKing;",
            "    sub @SANSafetyInput' lookup sanSharedSafety;",
        ]
        if history:
            outcomes = group(("sanTrialW", "sanTrialB", "@SANQueues", *(castle.trial for castle in chess_castle.CASTLES)))
            safety.append(f"    sub {outcomes}' lookup sanResolveSafety lookup drawSettleProposed;")
        else:
            safety.append("    sub [sanTrialW sanTrialB]' lookup sanResolveSafety;")
        rules += run("Safety", safety)
        rules += run("ResolveB", [
            *(chess_proposed_repetition.selection() if history else []),
            "    sub @SANLiftPawn @SANCommit sanKind.BPx' by sanKind.Px;",
            "    sub @SANLiftPawn @SANCommit sanKind.Px sanAny' by sanFile1;",
            "    sub @SANLiftBishop @SANCommit sanKind.BPx' by sanKind.Bx;",
            "    sub [sanCommitW sanCommitB]' lookup sanTrackPawnDouble;",
        ], "UseMarkFilteringSet [@SANLifted @DrawAnnouncedOutcome]" if history else "UseMarkFilteringSet @SANLifted")
        if history:
            rules += run("Destination", [
                "    sub @LastMoveActive' lookup lastMoveRemovePrevious;",
                "    sub @SANCombinedLanding' lookup lastMoveRecordDestination lookup sanSharedDestination;",
                "    sub @SANEpVictims' lookup sanEpRemove;",
            ])
        else:
            rules += run("Destination", ["    sub @SANCombinedLanding' lookup sanSharedDestination;"])
        rules += run("Ambiguity", [
            "    sub @SANLifted' lookup sanClearCommittedOrigin;",
            "    sub @SANQueues' lookup sanResolveAmbiguity;",
        ])
        rules += run("Restore", [
            "    sub @SANScratch' lookup sanSharedRestore;",
            *(["    sub @LastMoveFresh' lookup lastMoveActivate;"] if history else []),
            *(chess_repetition.age_rules() if history else []),
        ])
        if history:
            rules += run("Castling", [
                "    sub @CastleMoveOrigins' lookup castlePlace;",
                "    sub @CastleRights' lookup castleReview;",
            ])
            rules += chess_repetition.record(turn)
            rules += run("ScoredCheck", [
                "    sub @DrawClockTens' lookup drawClockUpdateCommitted;",
                "    sub @SANBothKings' lookup sanScoredKingSafety;",
                *(chess_draw.replay_rules() if draw_material else []),
                "    sub [@SANMoveCoordinates @CastleNotation @SANAnnotations]' lookup sanScoredNormalizeNote;",
            ])
            rules += chess_history.finish_move(turn)
            rules += run("StopGame", [
                *([chess_solo.prepare_next()] if solo and 0 < turn < turn_count - 1 else []),
                f"    sub @SANQueues' {stop_game};",
            ])
            if turn == 0:
                rules += chess_fen.open_black()
                if draw_material:
                    rules += chess_draw.replay_initial("Black")
                rules += chess_draw_clock.stop_ready("Black") + chess_draw_claim.replay(turn)
            continue
        for name_, source, next_stage, token in (
            ("Kind", "sanCommit", "sanHalf", "@SANAnyKind"),
            ("Qualifier", "sanHalf", "sanLast", "@SANQualifiers"),
            ("Coordinate", "sanLast", "sanQueue", "@SANCoordinates"),
        ):
            entries = []
            for suffix in ("W", "B", "WEP", "BEP"):
                other = ("B" if suffix[0] == "W" else "W") + suffix[1:]
                destination = other if name_ == "Kind" else suffix
                entries.append(f"    sub {source}{suffix} {token} by {next_stage}{destination};")
            rules += run("Consume" + name_, entries)
    if history:
        if solo:
            rules += chess_solo.finish()
        if not keep_castle_rights:
            rules += chess_castle.clear()
        rules += chess_draw_clock.restore_queues()
    if draw_material:
        rules += chess_draw.replay_cleanup()
    rules += named_lookup("sanReportRefusal", [
        "    sub panel' [sanIllegalW sanIllegalB] by panelIllegal;",
        "    sub panel' [sanAmbigW sanAmbigB] by panelAmbiguous;",
        "    sub panel' @SANQueues [sanCastleK sanCastleQ] by panelSpecial;",
    ], lookup_flag="IgnoreMarks", extension=False)
    rules += named_lookup("sanResultQueue", [
        "    sub [sanQueueW sanIllegalW sanAmbigW] by queueW;",
        "    sub [sanQueueB sanIllegalB sanAmbigB] by queueB;",
        "    sub [sanQueueWEP sanQueueBEP] by [queueWEP queueBEP];",
    ], extension=False)
    if history:
        rules += chess_repetition.clear_stopped()
    return rules
