"""Build Move Relay, a TrueType position viewer driven by typed coordinates."""

from pathlib import Path
import pathops
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from board_art import HISTORY_ADVANCE, make_panel, make_square
from board_geom import LINES, group, name as indexed_name, named_lookup, single_lookup
from chess_paths import lettering, name_for, to_glyph

SIDE = 8
SLOTS = SIDE ** 2
PANEL_WIDTH = 3700
PIECES = ".PNBRQKpnbrqk"
START = "RNBQKBNR" + "P" * 8 + "." * 32 + "p" * 8 + "rnbqkbnr"
OUTPUT = Path(__file__).with_name("MoveRelay.ttf")
GAME_BASELINE_SHIFT = -350
QUEUES = ("queueW", "queueB", "queueWEP", "queueBEP")
READY = ("readyW", "readyB", "readyWEP", "readyBEP")
HALF = ("halfW", "halfB", "halfWEP", "halfBEP")
SETUP_CHARS = "x" + PIECES[1:]
PANEL_LABELS = {
    "panel": "AWAITING MOVE",
    "panelSingle": "CHECK",
    "panelDouble": "DOUBLE CHECK",
    "panelEscape": "AWAITING MOVE",
    "panelCheck": "CHECK",
    "panelMate": "CHECKMATE",
    "panelReview": "CHECK / EP REVIEW",
}
ANALYSIS_STATES = {
    "active": "Kk",
    "checker": PIECES[1:],
    "flight": PIECES,
    "flightBlack": ".",
    "unsafe": PIECES,
    "block": ".",
    "blockBlack": ".",
    "pin0": "PNBRQpnbrq",
    "pin1": "PNBRQpnbrq",
    "pin2": "PNBRQpnbrq",
    "pin3": "PNBRQpnbrq",
    "reply": PIECES,
}


def state_name(state, symbol):
    return f"{state}.{'empty' if symbol == '.' else symbol}"


def coordinate(index):
    return f"coord{index:02}"


def tile_name(index, symbol):
    return state_name(f"tile{index:02}", symbol)


def glyph_class(name, glyphs):
    return f"@{name} = [{' '.join(glyphs)}];"


def make_definitions(analysis_states):
    board_names = [indexed_name(state, i, symbol)
                   for state, symbols in [("tile", PIECES), *analysis_states.items()]
                   for i in range(SLOTS) for symbol in symbols]
    definitions = [
        "languagesystem DFLT dflt;",
        "languagesystem latn dflt;",
        glyph_class("Normal", [state_name("cell", p) for p in PIECES]),
        glyph_class("Picked", [state_name("pick", p) for p in PIECES]),
        glyph_class("Targets", [state_name("target", p) for p in PIECES]),
        glyph_class("Placed", [state_name("placed", p) for p in PIECES[1:]]),
        glyph_class("LivePicked", [state_name("pick", p) for p in PIECES[1:]]),
        glyph_class("LiveNormal", [state_name("cell", p) for p in PIECES[1:]]),
        glyph_class("Coords", [coordinate(i) for i in range(SLOTS)]),
        glyph_class("Files", [name_for(ch) for ch in "abcdefgh"]),
        glyph_class("Ranks", [name_for(ch) for ch in "12345678"]),
        glyph_class("TaggedFiles", [f"f{i}" for i in range(SIDE)]),
        glyph_class("TaggedRanks", [f"k{i}" for i in range(SIDE)]),
        glyph_class("SetupTiles", [name_for(ch) for ch in SETUP_CHARS]),
        glyph_class("Queue", QUEUES),
        "@WhiteQueue = [queueW queueWEP];",
        "@BlackQueue = [queueB queueBEP];",
        glyph_class("Board", board_names),
        "@Tape = [@Normal @Picked @Targets];",
        "lookup markPicked { sub @Normal by @Picked; } markPicked;",
        "lookup markTarget { sub @Normal by @Targets; } markTarget;",
        "lookup fromSetup { sub @SetupTiles by @Normal; } fromSetup;",
    ]
    for i in range(SLOTS):
        names = [indexed_name(state, i, symbol)
                 for state, symbols in [("tile", PIECES), *analysis_states.items()]
                 for symbol in symbols]
        definitions.append(glyph_class(f"Sq{i:02}", names))
    for key, squares in LINES.items():
        definitions.append(glyph_class("Axis" + key, [f"@Sq{i:02}" for i in squares]))
    for i in range(SLOTS):
        names = " ".join(tile_name(i, piece) for piece in PIECES)
        definitions.append(f"lookup paint{i:02} {{ sub @Normal by [{names}]; }} paint{i:02};")
    return definitions


def select_square_rules():
    select_sources, select_targets = [], []
    for i in range(SLOTS):
        tape = " ".join(["@Tape"] * (SLOTS - i - 1) + ["@Queue"])
        key = coordinate(i)
        select_sources.append(f"    sub @Normal' lookup markPicked {tape} {key} @Coords;")
        select_targets.append(f"    sub @Normal' lookup markTarget {tape} @Coords {key};")
    return select_sources, select_targets


def make_move_program(turn_count):
    sources, targets = select_square_rules()
    transfers = []
    for symbol in PIECES[1:]:
        selected = state_name("pick", symbol)
        placed = state_name("placed", symbol)
        transfers += [
            f"    sub {selected} @Targets' by {placed};",
            f"    sub @Targets' {selected} by {placed};",
        ]
    program = []
    double_move = []
    for file in range(SIDE):
        double_move.append(f"    sub @WhiteQueue' {coordinate(8 + file)} {coordinate(24 + file)} by readyBEP;")
        double_move.append(f"    sub @BlackQueue' {coordinate(48 + file)} {coordinate(32 + file)} by readyWEP;")
    for step in range(turn_count):
        program += [
            f"  lookup select{step:02} useExtension {{",
            "    lookupflag 0;",
            *sources,
            *targets,
            *double_move,
            "    sub @WhiteQueue' @Coords @Coords by readyB;",
            "    sub @BlackQueue' @Coords @Coords by readyW;",
            f"  }} select{step:02};",
            f"  lookup place{step:02} {{",
            "    lookupflag IgnoreMarks;",
            *transfers,
            f"  }} place{step:02};",
            f"  lookup erase{step:02} {{",
            "    lookupflag IgnoreMarks;",
            "    sub @LivePicked' @Placed by cell.empty;",
            "    sub @Placed @LivePicked' by cell.empty;",
            f"  }} erase{step:02};",
            f"  lookup reset{step:02} {{",
            "    lookupflag 0;",
            "    sub @Picked by @Normal;",
            "    sub @Targets by @Normal;",
            "    sub @Placed by @LiveNormal;",
            f"  }} reset{step:02};",
            *named_lookup(f"takeSource{step:02}", [
                f"    sub {ready} @Coords by {half};" for ready, half in zip(READY, HALF)
            ], extension=False),
            *named_lookup(f"takeTarget{step:02}", [
                f"    sub {half} @Coords by {queue};" for half, queue in zip(HALF, QUEUES)
            ], extension=False),
        ]
    return program


def legacy_program(turn_count):
    trigger = " ".join(map(name_for, "relay8"))
    reverse_trigger = " ".join(map(name_for, "black8"))
    setup = " ".join(["panel", *(state_name("cell", piece) for piece in START), "queueW"])
    custom = {
        name: " ".join(map(name_for, "setup" + suffix))
        for suffix, name in (("w", "customW"), ("b", "customB"))
    }
    custom_tail = name_for("z")
    mark_setup = " ".join(["@SetupTiles' lookup fromSetup"] * SLOTS)
    decoded = " ".join(["@Normal"] * SLOTS)
    compose_coordinates = [
        f"    sub f{file} k{rank} by {coordinate(rank * SIDE + file)};"
        for rank in range(SIDE) for file in range(SIDE)
    ]
    return [
        f"  sub {trigger} by start;",
        f"  sub {reverse_trigger} by startBlack;",
        *[f"  sub {text} by {name};" for name, text in custom.items()],
        f"  sub start by {setup};",
        f"  sub startBlack by reverseFlag {setup};",
        *named_lookup("parseSetup", [
            f"    sub [customW customB] {mark_setup} {custom_tail};",
        ], extension=False),
        *named_lookup("finishSetup", [
            f"    sub customW {decoded} {custom_tail}' by queueW;",
            f"    sub customB {decoded} {custom_tail}' by queueB;",
        ], extension=False),
        *named_lookup("openSetup", [
            f"    sub [customW customB]' {decoded} @Queue by panel;",
        ], extension=False),
        "  lookup tagInput {",
        "    sub [@Queue @TaggedRanks] @Files' @Ranks by @TaggedFiles;",
        "    sub @TaggedFiles @Ranks' by @TaggedRanks;",
        "  } tagInput;",
        "  lookup encodeCoords {",
        *compose_coordinates,
        "  } encodeCoords;",
        *make_move_program(turn_count),
    ]


def make_layout(turn_count, diagnose=True, san_turns=0, filter_pinned=True, history=False, text_cmap=None):
    overlay = " ".join(f"@Normal' lookup paint{i:02}" for i in range(SLOTS))
    hints = bool(history and diagnose)
    diagnostics_defs, diagnostics_program = [], []
    if diagnose:
        import board_attack
        import board_defense
        diagnostics_defs = board_attack.definitions() + board_defense.definitions()
        diagnostics_program = board_attack.program(hints) + board_defense.program(history=history, hints=hints)
    upright = [tile_name(i, piece) for i in range(SLOTS) for piece in PIECES]
    inverted = [indexed_name("flip", i, piece) for i in range(SLOTS) for piece in PIECES]
    panel_labels = dict(PANEL_LABELS)
    drawn_panels, draw_state, draw_claims = [], [], []
    special_setup, puzzle_result = [], []
    if history:
        import chess_compare
        import chess_draw_claim
        import chess_draw_clock
        import chess_fen
        import chess_puzzle
        import chess_repetition
        panel_labels.update(chess_draw_claim.PANELS)
        panel_labels.update(chess_draw_clock.PANELS)
        panel_labels.update(chess_puzzle.PANELS)
        panel_labels.update(chess_repetition.PANELS)
        drawn_panels.extend(("panelDraw75", "panelDrawFivefold", *chess_draw_claim.PANELS))
        draw_state = (chess_repetition.report() + chess_draw_clock.automatic_result()
                      + chess_draw_claim.result())
        draw_claims = chess_draw_clock.claim_and_cleanup()
        special_setup = (chess_fen.program_before() + chess_puzzle.program_before()
                         + chess_compare.program_before())
        puzzle_result = chess_puzzle.result()
    if hints:
        import chess_draw
        panel_labels.update(chess_draw.PANELS)
        drawn_panels.extend(chess_draw.PANELS)
    analysis_states = dict(ANALYSIS_STATES)
    san_definitions, san_setup, san_program = [], [], []
    if san_turns:
        import san_game
        panel_labels.update(san_game.EXTRA_PANELS)
        analysis_states.update(san_game.states(filter_pinned, history=history))
        san_definitions = san_game.definitions(filter_pinned, san_turns if history else 0)
        cmap = text_cmap if text_cmap is not None else {code: name_for(chr(code)) for code in range(32, 127)}
        extra_spaces = tuple(dict.fromkeys(glyph for code, glyph in cmap.items() if code > 127 and chr(code).isspace()))
        if history:
            delimiters = {"uni0020", "uni003B", "uni003F", *extra_spaces}
            continuations = tuple(dict.fromkeys(glyph for glyph in cmap.values() if glyph not in delimiters))
            san_definitions += san_game.command_definitions(continuations, solo=hints)
            san_definitions += chess_draw_clock.definitions()
            san_definitions += chess_repetition.definitions()
            san_definitions += chess_draw_claim.definitions()
            san_definitions += chess_fen.definitions(extra_spaces)
            san_definitions += chess_puzzle.definitions()
            san_definitions += chess_compare.definitions()
        san_setup = san_game.setup([state_name("cell", piece) for piece in START], history=history,
                                   extra_spaces=extra_spaces, solo=hints)
        san_program = san_game.program(san_turns, filter_pinned, history=history, draw_material=hints,
                                       keep_castle_rights=hints, solo=hints)
    paint_queue = "[@Queue @SANQueues]" if san_turns else "@Queue"
    hints_defs, hints_parse, hints_checks, hints_show, hints_positions = [], [], [], [], []
    ep_query_program = []
    solo_definitions = []
    if hints:
        import chess_castle
        import chess_castle_query
        import chess_ep_query
        import chess_legal
        import chess_solo
        import chess_turn
        panel_labels.update(chess_legal.VIEW_LABELS | chess_turn.display.VIEW_LABELS)
        analysis_states.update(chess_legal.states() | chess_turn.states())
        hints_defs = chess_ep_query.definitions() + chess_legal.definitions() + chess_turn.definitions(panel_labels)
        hints_defs += chess_draw.definitions()
        hints_defs += chess_turn.checks.idle_board_definitions(panel_labels)
        hints_parse = chess_legal.parse() + chess_turn.parse()
        ep_query_program = chess_ep_query.program() + chess_castle_query.program() + chess_castle.clear()
        hints_checks = (chess_turn.checks.idle_board_start(panel_labels)
                        + chess_turn.checks.program() + chess_turn.checks.idle_board_end())
        solo_definitions = chess_solo.definitions(diagnostics_program)
        query_panels = [panel for panel in panel_labels if panel not in drawn_panels]
        panels = [*query_panels, *["flip" + key for key in query_panels]]
        hints_show = chess_legal.finish(panels, history) + chess_turn.finish(panels, history)
        hints_positions = chess_legal.display.positioning() + chess_turn.display.positioning()
    flip_panels = ["flip" + key for key in panel_labels]
    gdef = [
        "@CellMarks = [@Normal @Board" + (" @HistoryMarks @Inverted @DualTiles @CastleRights @EvalMarks @LastMoveMarks @ChessOptionMarks @DrawClockMarks @RepetitionMarks @DrawClaimMarks @FenMarks @PuzzleControls" if history else "")
        + (" @HintMarks @TurnMarks @EpQueryMarks @DrawMarks @SoloMarks" if hints else "") + "];",
        "table GDEF { GlyphClassDef , , @CellMarks, ; } GDEF;",
    ]
    cursor, positions = [], []
    view_definitions, view_program = [], []
    eval_definitions, eval_program, eval_flip, option_cleanup = [], [], [], []
    last_move_definitions, last_move_program, last_move_flip = [], [], []
    if history:
        import chess_eval
        import chess_history
        import chess_last_move
        import chess_views
        cursor = chess_history.final_cursor(san_turns, [*panel_labels, *flip_panels], drawn_panels)
        positions = chess_history.positioning(san_turns) + chess_eval.positioning()
        view_definitions = chess_views.definitions(panel_labels, san_turns)
        view_program = chess_views.program(panel_labels)
        view_program += chess_history.split_program(["split" + status for status in panel_labels])
        eval_definitions = chess_eval.definitions(panel_labels)
        eval_program = chess_eval.program(START if hints else None)
        eval_flip = chess_eval.flip_program()
        option_cleanup = named_lookup("clearChessOptions", [
            "    sub @ChessOptionMarks by NULL;",
            *([f"    sub [@SoloSides {chess_solo.HIDE_EVAL}] by NULL;"] if hints else []),
        ], extension=False)
        last_move_definitions = chess_last_move.view_definitions(panel_labels)
        last_move_program = chess_last_move.view_program(panel_labels)
        last_move_flip = chess_last_move.flip_program()
    define_flip = single_lookup("flipArt", group(upright), group(inverted))
    flip_overlay = " ".join([f"{group(upright)}' lookup flipArt"] * SLOTS)
    # Name the large class once, since the lookup compiler interns per-slot coverage.
    flip_overlay = flip_overlay.replace(group(upright), "@Upright")
    # Put both directions in the same substitution so each glyph flips once.
    style_name = "Flip Board" if history else "Black at Bottom"
    style_panels = [*panel_labels, *flip_panels] if history else panel_labels
    flipped_style_panels = [*flip_panels, *panel_labels] if history else flip_panels
    style_tiles = [*upright, *inverted] if history else upright
    flipped_style_tiles = [*inverted, *upright] if history else inverted
    program = [
        "feature rlig {",
        *(legacy_program(turn_count) if not history else []),
        *special_setup,
        *san_setup,
        *named_lookup("paintBoard", [f"    sub panel {overlay} {paint_queue};"], extension=False),
        *san_program,
        *hints_parse,
        *ep_query_program,
        *diagnostics_program,
        *draw_state,
        *hints_checks,
        *named_lookup("flipHeader", [
            f"    sub reverseFlag {'scoreOpened ' if history else ''}{group(panel_labels)}' by {group(flip_panels)};",
        ], extension=False),
        *named_lookup("flipBoard", [
            f"    sub {group(flip_panels)} {flip_overlay} @Queue;",
        ], lookup_flag="UseMarkFilteringSet @Upright" if history else "0", extension=False),
        *hints_show,
        *draw_claims,
        *cursor,
        *puzzle_result,
        *view_program,
        *last_move_program,
        *eval_program,
        *option_cleanup,
        "} rlig;",
        "feature ss01 {",
        f'  featureNames {{ name "{style_name}"; }};',
        f"  sub {group(style_panels)} by {group(flipped_style_panels)};",
        f"  sub {group(style_tiles)} by {group(flipped_style_tiles)};",
        *eval_flip,
        *last_move_flip,
        "} ss01;",
    ]
    return "\n".join([*make_definitions(analysis_states), glyph_class("Upright", upright),
                      glyph_class("Inverted", inverted), define_flip,
                      *diagnostics_defs, *san_definitions, *hints_defs, *solo_definitions, *view_definitions, *eval_definitions,
                      *last_move_definitions,
                      *gdef, *program, *positions, *hints_positions])


def main(turn_count=40, diagnose=True, san_turns=0, output=None, filter_pinned=True, history=False):
    if history and not san_turns:
        raise ValueError("Move history requires the SAN interface")

    if history:
        import chess_plain
        plain = chess_plain.source_font()
        plain_metrics = plain["hmtx"].metrics
        glyphs = {name: plain["glyf"][name] for name in plain.getGlyphOrder()}
        advances = {name: width for name, (width, _) in plain_metrics.items()}
        cmap = plain.getBestCmap()
    else:
        plain_metrics = {}
        advances, glyphs = {}, {}
        cmap = {code: name_for(chr(code)) for code in range(32, 127)}

    def add_glyph(name, path, width):
        # The board's original 1,000-unit design is approximately half an em in
        # native Inter. Anchor the panel inside the regular text line box.
        if path is not None and history:
            path = path.transform(translateY=GAME_BASELINE_SHIFT)
        glyphs[name] = to_glyph(path) if path is not None else TTGlyphPen(None).glyph()
        advances[name] = width

    if not history:
        add_glyph(".notdef", None, 520)
    panel_labels = dict(PANEL_LABELS)
    analysis_states = dict(ANALYSIS_STATES)
    font_name = "Chess" if san_turns else "Move Relay"
    postscript_name = "Chess-Regular" if san_turns else "MoveRelay-Regular"
    panel_width = HISTORY_ADVANCE if history else PANEL_WIDTH
    license_fields = {}
    version = "1.352" if history else "1.000"
    input_size = 230 if history else 480

    def square_drawing(file, rank, piece):
        drawing = make_square(file, rank, piece, chess=bool(san_turns))
        return drawing.transform(translateX=PANEL_WIDTH - panel_width) if history else drawing

    if san_turns:
        import san_game
        import chess_type
        panel_labels.update(san_game.EXTRA_PANELS)
        analysis_states.update(san_game.states(filter_pinned, history=history))
        license_fields = chess_type.license_name_fields()
        descriptions = san_game.glyphs_with_text()
        for name in dict.fromkeys(san_game.glyph_names(history, solo=history and diagnose)):
            value = descriptions.get(name, san_game.san_lex.fallback_text(name))
            if value:
                preview = pathops.Path()
                chess_type.write_text(preview, value, 0, 0, input_size)
                add_glyph(name, preview, round(chess_type.text_width(value, input_size)))
            else:
                add_glyph(name, None, 0)
    if history:
        import chess_compare
        import chess_draw_claim
        import chess_draw_clock
        import chess_eval
        import chess_fen
        import chess_history
        import chess_last_move
        import chess_puzzle
        import chess_repetition
        panel_labels.update(chess_draw_claim.PANELS)
        panel_labels.update(chess_draw_clock.PANELS)
        panel_labels.update(chess_puzzle.PANELS)
        panel_labels.update(chess_repetition.PANELS)
        for name in chess_compare.glyph_names():
            add_glyph(name, None, 0)
        add_glyph(chess_compare.DIVIDER, None, plain_metrics[chess_compare.PIPE][0])
        for name in (*chess_draw_clock.glyph_names(), *chess_puzzle.glyph_names()):
            add_glyph(name, None, 0)
        for module in (chess_draw_claim, chess_fen):
            for name, outline, advance in module.glyphs():
                add_glyph(name, outline, advance)
        for name, outline, advance in chess_repetition.glyphs():
            add_glyph(name, outline, advance)
        for name, outline, advance in chess_history.glyphs(san_turns):
            add_glyph(name, outline, advance)
        for name, outline, advance in chess_eval.glyphs():
            add_glyph(name, outline, advance)
        for name, outline, advance in chess_last_move.glyphs():
            add_glyph(name, outline, advance)
        if diagnose:
            import chess_draw
            import chess_ep_query
            import chess_legal
            import chess_turn
            panel_labels.update(chess_draw.PANELS | chess_legal.VIEW_LABELS | chess_turn.display.VIEW_LABELS)
            analysis_states.update(chess_legal.states() | chess_turn.states())
            for name, outline, advance in (*chess_draw.glyphs(), *chess_ep_query.glyphs(),
                                           *chess_legal.glyphs(), *chess_turn.glyphs()):
                add_glyph(name, outline, advance)
    if not history:
        for code, name in cmap.items():
            drawing = pathops.Path()
            if san_turns:
                chess_type.write_text(drawing, chr(code), 0, 0, input_size)
                add_glyph(name, drawing, round(chess_type.text_width(chr(code), input_size)))
            else:
                lettering(drawing, chr(code), 47, 14, 82)
                add_glyph(name, drawing, 540 if code != 32 else 267)
    for state in ("cell", "pick", "target", "placed"):
        for piece in PIECES:
            add_glyph(state_name(state, piece), None, 0)
    for key, label in panel_labels.items():
        add_glyph(key, make_panel(label, chess=bool(san_turns), history=history), panel_width)
        add_glyph("flip" + key, make_panel(label, black_down=True, chess=bool(san_turns),
                                         history=history), panel_width)
    for name in (*QUEUES, *READY, *HALF, "start", "startBlack", "reverseFlag", "customW", "customB"):
        add_glyph(name, None, 0)
    for i in range(SIDE):
        for prefix in ("f", "k"):
            add_glyph(f"{prefix}{i}", None, 0)
    for i in range(SLOTS):
        file, rank = i % SIDE, i // SIDE
        notation = pathops.Path()
        lettering(notation, f"{chr(ord('a') + file)}{rank + 1}", 45, 18, 70)
        add_glyph(coordinate(i), notation, 930)
        for piece in PIECES:
            add_glyph(tile_name(i, piece), square_drawing(file, rank, piece), 0)
            add_glyph(indexed_name("flip", i, piece), square_drawing(7 - file, 7 - rank, piece), 0)
        for state, symbols in analysis_states.items():
            for piece in symbols:
                name = indexed_name(state, i, piece)
                pen = TTGlyphPen(glyphs)
                pen.addComponent(tile_name(i, piece), (1, 0, 0, 1, 0, 0))
                glyphs[name] = pen.glyph()
                advances[name] = 0
    color_layers = None
    if history:
        import chess_color
        import chess_views
        chess_views.add_glyphs(glyphs, advances, add_glyph, panel_labels)
        color_layers = chess_color.color_glyphs(glyphs, advances, add_glyph, panel_width,
                                                projections=chess_views.color_projections())
        color_layers.update(chess_last_move.color_layers())

    font = FontBuilder(plain["head"].unitsPerEm if history else 1000, isTTF=True)
    font.setupGlyphOrder(list(glyphs))
    if history:
        font.font["cmap"] = plain["cmap"]
    else:
        font.setupCharacterMap(cmap)
    font.setupGlyf(glyphs)
    font.setupHorizontalMetrics({
        name: plain_metrics.get(name, (width, getattr(glyphs[name], "xMin", 0)))
        for name, width in advances.items()
    })
    if history:
        header = plain["hhea"]
        font.setupHorizontalHeader(ascent=header.ascent, descent=header.descent, lineGap=header.lineGap,
                                   caretSlopeRise=header.caretSlopeRise, caretSlopeRun=header.caretSlopeRun)
    else:
        font.setupHorizontalHeader(ascent=2190, descent=-120, lineGap=0)
    font.setupNameTable({
        **license_fields,
        "familyName": font_name,
        "styleName": "Regular",
        "uniqueFontIdentifier": postscript_name + "-" + version,
        "fullName": font_name + " Regular",
        "psName": postscript_name,
        "version": "Version " + version,
        "description": ("Open a board with the backslash keyword chess, flip-chess, both-chess, split-chess or center-chess. "
                        "Type or paste algebraic moves after the command. Move numbers are optional. "
                        "Separate moves with a space or semicolon, including after the final move. "
                        "OpenType Stylistic Set 1 reverses the selected single-board orientation. "
                        "The board highlights the origin and destination of the last played move. "
                        "Chess accepts standard algebraic notation for castling, en passant, and pawn promotion. "
                        "The font reports stalemate, supported dead positions, move-count draws, and exact repetitions up to eight half-moves apart. "
                        "Type backslash fen for position setup, backslash puzzle for a tactic, or backslash compare for two independent move lines. "
                        "Use backslash solo to play against the font as White, or backslash flip-solo to play as Black. "
                        "When playing as Black, enter both opening moves before the font replies as White. "
                        "Use backslash eval-solo or backslash eval-flip-solo to show the evaluation bar during solo play. "
                        "The evaluation bar scores material and central occupation. "
                        "A trailing question mark ranks a shortlist of legal moves in algebraic notation. "
                        "Add the no-eval- prefix to any game keyword to play with the evaluation and move hints hidden. "
                        "Type a listed move after the question mark and add a separator to play it. "
                        "A question mark plus square lists legal destinations for a single piece. "
                        f"The score records up to {san_turns} half-moves."
                        if history else "Type the escape sequence backslash chess, then algebraic moves with spaces. "
                        f"This build checks up to {san_turns} ordinary half-moves."
                        if san_turns else "Type relay8, then append coordinate pairs such as e2e4 or e7e5. "
                        f"The font displays up to {turn_count} position edits."),
    })
    if history:
        font.font["OS/2"] = plain["OS/2"]
        post = plain["post"]
        font.setupPost(keepGlyphNames=True, underlinePosition=post.underlinePosition,
                       underlineThickness=post.underlineThickness)
    else:
        font.setupOS2(sTypoAscender=2190, sTypoDescender=-120, sTypoLineGap=0,
                      usWinAscent=2190, usWinDescent=120, fsType=0, fsSelection=0xC0, version=4,
                      usWeightClass=400, usWidthClass=5)
        font.setupPost(keepGlyphNames=True)
    font.setupMaxp()
    if history:
        font.font["head"].fontRevision = float(version)
    addOpenTypeFeaturesFromString(font.font, make_layout(
        turn_count, diagnose=diagnose, san_turns=san_turns, filter_pinned=filter_pinned, history=history,
        text_cmap=cmap if history else None,
    ))
    if color_layers is not None:
        chess_color.setup_color(font.font, color_layers)
        chess_plain.merge_layout(font.font, plain)
        import chess_compact
        chess_compact.compact(font.font)
        chess_compact.extend_substitutions(font.font)
        from chess_pack_gsub import replace_gsub
        from chess_prune import canonicalize_nested
        canonicalize_nested(font.font)
        replace_gsub(font.font)
    font.save(output or OUTPUT)


if __name__ == "__main__":
    main()
