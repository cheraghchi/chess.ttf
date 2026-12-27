"""Display legal destinations for the selected coordinate in Chess."""

from pathops import Path

from board_geom import PIECES, SLOTS, at, board_class, group, name, named_lookup, single_lookup
from chess_type import text_width, write_text
import chess_castle_query as castling
import chess_ep_query as en_passant
import chess_legal_display as display
import chess_legal_geom as geometry
from san_game import DUAL_MODES, UNASSISTED
from san_lex import scoped_glyph

MOVERS = "PNBRQpnbrq"
TARGETS = "." + MOVERS
QUERY_TYPES = ("hintQuery", "hintSingle", "hintDouble", "hintKing")
TERMINAL_PANELS = ("panelIllegal", "panelAmbiguous", "panelSpecial")
VIEW_LABELS = {
    "panelHints": "LEGAL MOVES",
    "panelHintsEmpty": "NO LEGAL MOVES",
}


def states():
    return geometry.states() | {"hintKingSafe": TARGETS}


def _query(state, i):
    return f"{state}{i:02}"


def _queries(state):
    return [_query(state, i) for i in range(SLOTS)]


def _class(label, values):
    return f"@{label} = [{' '.join(values)}];"


def _span(i):
    return " ".join([*(f"@Sq{j:02}" for j in range(i + 1, SLOTS)), "@Queue"])


def glyphs():
    yield from display.glyphs()
    yield "hintHidden", None, 0
    yield "hintStop", None, 0
    for i in range(SLOTS):
        token = f"?{chr(ord('a') + i % 8)}{i // 8 + 1}"
        path = Path()
        write_text(path, token, 0, 0, 230)
        for state in QUERY_TYPES:
            yield _query(state, i), path, round(text_width(token, 230))


def definitions():
    result = [
        *display.definitions(),
        *geometry.definitions(),
        *[_class(label, _queries(state)) for label, state in (
            ("HintQuery", "hintQuery"), ("HintSingle", "hintSingle"),
            ("HintDouble", "hintDouble"), ("HintKing", "hintKing"),
        )],
        "@HintQueries = [@HintQuery @HintSingle @HintDouble @HintKing];",
        "@HintChecked = [@HintSingle @HintDouble];",
        "@HintActive = [@AttackActiveWhite @AttackActiveBlack];",
        "@HintMarks = [hintHidden @HintListMarks];",
        f"@HintCandidates = {board_class(('hintTry','hintTryReply','hintKingSafe'), TARGETS)};",
        single_lookup("hintUnmarkOrdinary", board_class(("hintTry",), TARGETS), board_class(("tile",), TARGETS)),
        single_lookup("hintUnmarkReply", board_class(("hintTryReply",), TARGETS), board_class(("tile",), TARGETS)),
    ]
    address = []
    for i in range(SLOTS):
        file = chr(ord("a") + i % 8)
        rank = str(i // 8 + 1)
        files = group([scoped_glyph(file), scoped_glyph(file.upper())])
        address.append(f"    sub {scoped_glyph('?')} {files} {scoped_glyph(rank)} by hintQuery{i:02};")
    result += named_lookup("hintAddress", address, extension=False)
    for i in range(SLOTS):
        result.append(single_lookup("hintKingAccept" + f"{i:02}", at(i, TARGETS, ("flight",)),
                                    at(i, TARGETS, ("hintKingSafe",))))
        result.append(single_lookup("hintKingAcceptBlackEmpty" + f"{i:02}", at(i, ".", ("flightBlack",)),
                                    at(i, ".", ("hintKingSafe",))))
        for cap, symbols in (("White", "PNBRQ"), ("Black", "pnbrq")):
            before = at(i, symbols, ("tile", "pin0", "pin1", "pin2", "pin3"))
            after = at(i, symbols, ("hintOrigin", "hintPin0", "hintPin1", "hintPin2", "hintPin3"))
            result.append(single_lookup(f"hintSource{cap}{i:02}", before, after))
    return result


def query_lookup(label, rules):
    """Read interactive queries only for commands that allow assistance."""
    view_flags = group(["reverseFlag", *(f"{mode}Flag" for mode in DUAL_MODES)])
    after_view = f"@TurnMoveAnchorPanels @Queue {scoped_glyph('?')}'"
    # Keep the command marker in the context. The opening score mark, board
    # and move history are all filtered out, even at the move limit.
    guards = [f"    ignore sub {UNASSISTED} {prefix}{after_view};"
              for prefix in ("", view_flags + " ")]
    return named_lookup(label, [*guards, *rules],
                        lookup_flag="UseMarkFilteringSet @ChessOptionMarks", extension=False)


def parse():
    return query_lookup("hintRead", [f"    sub @Queue {scoped_glyph('?')}' lookup hintAddress;"])


def flag_king():
    entries = []
    for i in range(SLOTS):
        entries.append(f"    sub {at(i, 'Kk', ('active',))} @Queue hintQuery{i:02}' by hintKing{i:02};")
    return named_lookup("hintActiveKing", entries, lookup_flag="UseMarkFilteringSet @HintActive")


def retain_king_flights():
    entries = []
    for i in range(SLOTS):
        entries.append(f"    sub {at(i, TARGETS, ('flight',))}' lookup hintKingAccept{i:02} {_span(i)} @HintKing;")
        entries.append(f"    sub {at(i, '.', ('flightBlack',))}' lookup hintKingAcceptBlackEmpty{i:02} {_span(i)} @HintKing;")
    return named_lookup("hintRetainKingDestinations", entries, lookup_flag="UseMarkFilteringSet @Board")


def count_checks():
    return named_lookup("hintClassifyThreats", [
        "    sub @AttackCheckers @AttackCheckers @Queue @HintQuery' by @HintDouble;",
        "    sub @AttackCheckers @Queue @HintQuery' by @HintSingle;",
    ], lookup_flag="UseMarkFilteringSet @AttackCheckers")


def before_restore():
    select = []
    reject = []
    for i in range(SLOTS):
        for cap, symbols in (("White", "PNBRQ"), ("Black", "pnbrq")):
            orig = at(i, symbols, ("tile", "pin0", "pin1", "pin2", "pin3"))
            queues = f"@{cap}Queue"
            contextual_tail = " ".join([*(f"@Sq{j:02}" for j in range(i + 1, SLOTS)), queues])
            values = group([_query(state, i) for state in QUERY_TYPES[:3]])
            select.append(f"    sub {orig}' lookup hintSource{cap}{i:02} {contextual_tail} {values};")
        reject.append(f"    sub {at(i, TARGETS, ('hintTry',))}' lookup hintUnmarkOrdinary {_span(i)} @HintChecked;")
        reject.append(f"    sub {at(i, TARGETS, ('hintTryReply',))}' lookup hintUnmarkReply {_span(i)} @HintDouble;")

    emit = [
        f"    sub {name(state, i, piece)} by {name('tile', i, piece)} {display.CODES[i]};"
        for state in ("hintTry", "hintTryReply", "hintKingSafe")
        for i in range(SLOTS) for piece in TARGETS
    ]
    reset = [
        f"    sub {board_class((source,), MOVERS)} by {board_class(('tile',), MOVERS)};"
        for source in ("hintOrigin", "hintPin0", "hintPin1", "hintPin2", "hintPin3")
    ]
    return [
        *named_lookup("hintSelectOrigin", select, lookup_flag="UseMarkFilteringSet @Board"),
        *geometry.program(),
        *named_lookup("hintRejectCheck", reject, lookup_flag="UseMarkFilteringSet @Board"),
        *named_lookup("hintEmitCoordinates", emit, extension=False),
        *named_lookup("hintRestoreOrigin", reset, extension=False),
        *named_lookup("hintEmitEnPassant", [
            f"    sub {choice.mark}' {between}@Queue {group(_query(state, choice.source) for state in QUERY_TYPES[:3])} "
            f"by {display.CODES[choice.target]};"
            for choice in en_passant.CHOICES
            for between in ("", "@EpQueryChoices ")
        ], lookup_flag="UseMarkFilteringSet @EpQueryChoices", extension=False),
        *castling.square_choices(),
    ]


def finish(panels, history):
    valid = [p for p in panels if not any(exc in p for exc in TERMINAL_PANELS + tuple(VIEW_LABELS))]
    upright = [p for p in valid if not p.startswith("flip")]
    inverted = [p for p in valid if p.startswith("flip")]
    result = [
        *named_lookup("hintActivatePanel", [
            f"    sub {group(upright)}' @Queue @HintQueries by panelHints;",
            f"    sub {group(inverted)}' @Queue @HintQueries by flippanelHints;",
        ], lookup_flag="IgnoreMarks", extension=False),
        *named_lookup("hintEmptyPanel", [
            "    sub panelHints' @Queue @HintQueries by panelHintsEmpty;",
            "    sub flippanelHints' @Queue @HintQueries by flippanelHintsEmpty;",
        ], lookup_flag="UseMarkFilteringSet @HintListCodes", extension=False),
    ]
    if history:
        result += [
            *named_lookup("hintSuppressScore", [
                "    sub [panelHints flippanelHints panelHintsEmpty flippanelHintsEmpty] @HistoryMarks' by hintHidden;",
            ], lookup_flag="UseMarkFilteringSet @HistoryMarks", extension=False),
            *named_lookup("hintTrimScore", ["    sub hintHidden by NULL;"], extension=False),
        ]
    result += display.program()
    result += named_lookup("hintSuppressCursor", [
        "    sub [panelHints flippanelHints panelHintsEmpty flippanelHintsEmpty] @Queue' @HintQueries by hintStop;",
    ], lookup_flag="IgnoreMarks", extension=False)
    return result
