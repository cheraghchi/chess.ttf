"""Generate a short list of legal moves from the position already in the font."""

from pathops import Path

from board_defense import PIN_STATES
from board_geom import SLOTS, at, group, name, named_lookup, neighbors, single_lookup
from chess_legal import query_lookup
from chess_type import text_width, write_text
import chess_castle_query as castling
import chess_ep_query as en_passant
import chess_mate_probe as mate
import chess_turn_check as checks
import chess_turn_display as display
import chess_turn_forcing as forcing
import chess_turn_geom as geometry
import chess_turn_promotion as promotion
import chess_turn_rank as rank
import chess_turn_san as notation
import chess_turn_threat as threat
from san_lex import scoped_glyph

QUERY, CHECK, DOUBLE_CHECK = "turnQuery", "turnQueryCheck", "turnQueryDouble"
QUERY_TYPES = (QUERY, CHECK, DOUBLE_CHECK)
KING_SOURCE = tuple(f"turnKingFrom{i:02}" for i in range(SLOTS))
KING_CAPTURE = tuple(f"turnKingCapture{i:02}" for i in range(SLOTS))
KING_QUIET = tuple(f"turnKingQuiet{i:02}" for i in range(SLOTS))
KING_TAKE = tuple(f"turnKingTake{i:02}" for i in range(SLOTS))
KING_STEP = tuple(f"turnKingStep{i:02}" for i in range(SLOTS))
KING_PAIRS = {(source, target, capture): f"turnKingMove{source:02}{target:02}{'x' if capture else ''}"
              for source in range(SLOTS) for target in neighbors(source) for capture in (False, True)}
TERMINAL_PANELS = ("panelMate", "panelIllegal", "panelAmbiguous", "panelSpecial")


def _class(label, glyphs):
    return f"@{label} = {group(glyphs)};"


def _tail(square, queue="@Queue"):
    return " ".join([*(f"@Sq{i:02}" for i in range(square + 1, SLOTS)), queue])


def states():
    return geometry.states() | notation.states() | threat.states() | forcing.states()


def glyphs():
    yield from display.glyphs()
    yield from castling.glyphs()
    yield from checks.glyphs()
    yield from mate.glyphs()
    yield from forcing.glyphs()
    yield from promotion.glyphs()
    yield from rank.glyphs()
    yield from notation.glyphs()
    icon = Path()
    write_text(icon, "?", 0, 0, 230)
    for glyph in QUERY_TYPES:
        yield glyph, icon, round(text_width("?", 230))
    for glyph in (*KING_SOURCE, *KING_CAPTURE, *KING_QUIET, *KING_TAKE, *KING_STEP, *KING_PAIRS.values()):
        yield glyph, None, 0


def definitions(panels):
    save_king = [
        f"    sub {at(i, piece, ('active',))} by {at(i, piece, ('active',))} {KING_SOURCE[i]};"
        for i in range(SLOTS) for piece in "Kk"
    ]
    save_flight = []
    for i in range(SLOTS):
        for state, pieces, marker in (
            ("flight", "PNBRQpnbrq", KING_CAPTURE),
            ("flight", ".", KING_QUIET),
            ("flightBlack", ".", KING_QUIET),
        ):
            for piece in pieces:
                glyph = name(state, i, piece)
                save_flight.append(f"    sub {glyph} by {glyph} {marker[i]};")
    return [
        *display.definitions(panels),
        *geometry.definitions(),
        *threat.definitions(),
        *promotion.definitions(panels),
        *castling.definitions(panels),
        *checks.definitions(),
        *rank.definitions(panels),
        *mate.definitions(panels),
        *forcing.definitions(geometry.TARGET, geometry.VICTIM),
        *notation.definitions(),
        _class("TurnQueries", QUERY_TYPES),
        *en_passant.turn_definitions(panels),
        _class("TurnKingFrom", KING_SOURCE),
        _class("TurnKingCapture", KING_CAPTURE),
        _class("TurnKingQuiet", KING_QUIET),
        _class("TurnKingTake", KING_TAKE),
        _class("TurnKingStep", KING_STEP),
        "@TurnKingAllCaptures = [@TurnKingCapture @TurnKingTake];",
        "@TurnKingAllQuiets = [@TurnKingQuiet @TurnKingStep];",
        "@TurnKingChosen = [@TurnKingTake @TurnKingStep];",
        "@TurnKingPairParts = [@TurnKingFrom @TurnKingChosen];",
        _class("TurnKingPairs", KING_PAIRS.values()),
        "@TurnMarks = [@TurnMoveMarks @TurnCheckMarks @TurnRankMarks @TurnSanMarks "
        "@TurnMateMarks @TurnForcingMarks @TurnPromotionMarks @CastleHintMarks @TurnKingFrom @TurnKingAllCaptures "
        "@TurnKingAllQuiets @TurnKingPairs];",
        *named_lookup("turnSaveKing", save_king, extension=False),
        *named_lookup("turnSaveFlight", save_flight, extension=False),
    ]


def parse():
    question = scoped_glyph("?")
    gap = scoped_glyph(" ")
    return query_lookup("turnReadQuery", [
        f"    sub @Queue {question}' {gap} by {QUERY};",
        f"    ignore sub {question}' @SanLexScoped;",
        f"    sub @Queue {question}' by {QUERY};",
    ])


def count_checks():
    return named_lookup("turnClassifyThreat", [
        f"    sub @AttackCheckers @AttackCheckers @Queue {QUERY}' by {DOUBLE_CHECK};",
        f"    sub @AttackCheckers @Queue {QUERY}' by {CHECK};",
    ], lookup_flag="UseMarkFilteringSet @AttackCheckers", extension=False)


def retain_king_flights():
    retain = []
    for i in range(SLOTS):
        tail = f"{_tail(i)} {QUERY}"
        active = at(i, "Kk", ("active",))
        flight = group([name("flight", i, piece) for piece in ".PNBRQpnbrq"] +
                       [name("flightBlack", i, ".")])
        retain.extend([
            f"    sub {active}' lookup turnSaveKing {tail};",
            f"    sub {flight}' lookup turnSaveFlight {tail};",
        ])
    pair_rules = []
    for (source, target, capture), move in KING_PAIRS.items():
        choices = KING_TAKE if capture else KING_STEP
        pair = (KING_SOURCE[source], choices[target])
        if target < source:
            pair = pair[::-1]
        pair_rules.append(f"    sub {' '.join(pair)} by {move};")
    result = named_lookup("turnKeepKingSquares", retain, lookup_flag="UseMarkFilteringSet @Board")
    for kind, chosen, all_options in (("Capture", "Take", "AllCaptures"), ("Quiet", "Step", "AllQuiets")):
        result += named_lookup(f"turnChooseKing{kind}", [
            f"    ignore sub @TurnKing{all_options} @TurnKing{kind}';",
            f"    sub @TurnKing{kind}' by @TurnKing{chosen};",
        ], lookup_flag=f"UseMarkFilteringSet @TurnKing{all_options}", extension=False)
    return [
        *result,
        *named_lookup("turnPreferKingCapture", [
            "    sub @TurnKingTake @TurnKingStep' by NULL;",
            "    sub @TurnKingStep' @TurnKingTake by NULL;",
        ], lookup_flag="UseMarkFilteringSet @TurnKingChosen", extension=False),
        *named_lookup("turnPairKingSquares", pair_rules,
                      lookup_flag="UseMarkFilteringSet @TurnKingPairParts", extension=False),
        *named_lookup("turnShowKingMove", [
            f"    sub {move} by {rank.POSITION[0]} {display.FROM[source]} {display.HEADS['K', capture]} {display.TO[target]};"
            for (source, target, capture), move in KING_PAIRS.items()
        ], extension=False),
        *named_lookup("turnClearKingScratch", [
            f"    sub {group(glyphs)} by NULL;"
            for glyphs in (KING_SOURCE, KING_CAPTURE, KING_QUIET, KING_TAKE, KING_STEP)
        ], extension=False),
    ]


def before_restore():
    prepare_sources = []
    prepare_targets = []
    for i in range(SLOTS):
        for color, friendly, enemy, block in (
            ("White", "PNBRQ", "pnbrq", "block"),
            ("Black", "pnbrq", "PNBRQ", "blockBlack"),
        ):
            tail = _tail(i, f"@{color}Queue")
            for old, new in zip(("tile", *PIN_STATES), ("turnOrigin", *(f"turnPin{a}" for a in range(4)))):
                prepare_sources.append(
                    f"    sub {at(i, friendly, (old,))}' {tail} [{QUERY} {CHECK}] "
                    f"by {at(i, friendly, (new,))};"
                )
            for query, options in (
                (QUERY, (("tile", "." + enemy),)),
                (CHECK, (("checker", enemy), (block, "."), ("reply", "." + enemy))),
            ):
                for old, pieces in options:
                    prepare_targets.append(
                        f"    sub {at(i, pieces, (old,))}' {tail} {query} "
                        f"by {at(i, pieces, (threat.SAFE[color == 'White'],))};"
                    )
    return [
        *named_lookup("turnMarkOrigins", prepare_sources, lookup_flag="UseMarkFilteringSet @Board"),
        *named_lookup("turnMarkTargets", prepare_targets, lookup_flag="UseMarkFilteringSet @Board"),
        *promotion.find_choices(),
        *forcing.mark_destinations(),
        *geometry.check_candidates(),
        *forcing.preserve_candidates(),
        *threat.program(geometry.TARGET, geometry.RISKY_TARGET),
        *geometry.program(),
        *forcing.remove_duplicate_records(),
        *en_passant.turn_choices(),
        *promotion.turn_choices(),
        *castling.turn_choices(),
        *display.numbering(),
        *notation.program(),
        *geometry.restore(),
    ]


def finish(panels, history):
    valid = [panel for panel in panels if not any(status in panel for status in
             (*TERMINAL_PANELS, "panelHints"))]
    upright = group(panel for panel in valid if not panel.startswith("flip"))
    flipped = group(panel for panel in valid if panel.startswith("flip"))
    visible = "[panelHintsTurn flippanelHintsTurn panelHintsTurnEmpty flippanelHintsTurnEmpty]"
    result = [
        *rank.program(valid),
        *castling.clear_pending(),
        *named_lookup("turnOpenPanel", [
            f"    sub {upright}' @Queue @TurnQueries by panelHintsTurn;",
            f"    sub {flipped}' @Queue @TurnQueries by flippanelHintsTurn;",
        ], lookup_flag="IgnoreMarks", extension=False),
        *named_lookup("turnEmptyPanel", [
            "    sub panelHintsTurn' @Queue @TurnQueries by panelHintsTurnEmpty;",
            "    sub flippanelHintsTurn' @Queue @TurnQueries by flippanelHintsTurnEmpty;",
        ], lookup_flag="UseMarkFilteringSet @TurnMoveFromCodes", extension=False),
    ]
    if history:
        result += [
            *named_lookup("turnHideScore", [
                f"    sub {visible} @HistoryMarks' by hintHidden;",
            ], lookup_flag="UseMarkFilteringSet @HistoryMarks", extension=False),
            *named_lookup("turnClearScore", ["    sub hintHidden by NULL;"], extension=False),
        ]
    return [
        *result,
        *display.program(),
        *named_lookup("turnHideCursor", [
            f"    sub {visible} @Queue' @TurnQueries by hintStop;",
        ], lookup_flag="IgnoreMarks", extension=False),
    ]
