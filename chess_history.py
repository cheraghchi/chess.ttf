"""Keep the accepted SAN score and place it with ordinary OpenType glyphs."""

from board_art import (
    HISTORY_ADVANCE,
    HISTORY_FOOTER_SIZE,
    HISTORY_FOOTER_X,
    HISTORY_FOOTER_Y,
    HISTORY_TEXT_SIZE,
    SPLIT_ADVANCE,
    SPLIT_FOOTER_X,
    SPLIT_NUMBER_X,
    SPLIT_SCORE_X,
    history_origin,
)
from board_geom import SIDE, SLOTS, group, named_lookup, single_lookup
from chess_castle import TOKENS as CASTLE_TOKENS
from chess_type import text_width, write_text
from pathops import Path, PathOp, op
from san_lex import PROMOTION_PIECES, fallback_text, promotion_coordinate

PIECES = "PNBRQK"
SIDES = ("W", "B", "WEP", "BEP")
QUEUE = tuple("sanQueue" + side for side in SIDES)
KINDS = (*tuple(f"sanKind.{piece}{capture}" for capture in ("", "x") for piece in PIECES),
         "sanKind.BPx")
QUALIFIERS = ("sanAny", *(f"sanFile{i}" for i in range(8)), *(f"sanRank{i}" for i in range(8)),
              *(f"sanSquare{i:02}" for i in range(SLOTS)))
SQUARES = tuple(f"sanCoord{i:02}" for i in range(SLOTS))
PROMOTIONS = tuple(promotion_coordinate(square, piece)
                   for square in (*range(SIDE), *range(SLOTS - SIDE, SLOTS))
                   for piece in PROMOTION_PIECES)
NOTES = ("sanNotePlus", "sanNoteMate")
CASTLE_ENDS = ("score.coordCastleK", "score.coordCastleQ")
CASTLE_NOTES = {(castle, note): f"scoreJoin{castle.removeprefix('san')}{note.removeprefix('sanNote')}"
                for castle in CASTLE_TOKENS for note in NOTES}
MATE_RESULTS = {"White": "1–0  White wins", "Black": "0–1  Black wins"}
RESULTS = {**MATE_RESULTS, "Draw": "½–½  Draw"}
CELL = 74
PAGE_PLIES = 24


def _class(label, names):
    return f"@{label} = [{' '.join(names)}];"


def _header(ply, side):
    return f"score{ply:02}{side}"


def _headers(ply):
    return [_header(ply, side) for side in SIDES]


def _pages(count):
    return range((count + PAGE_PLIES - 1) // PAGE_PLIES)


def _page_path(page, count, *, split=False):
    path = Path()
    panel_advance = SPLIT_ADVANCE if split else HISTORY_ADVANCE
    right_edges = SPLIT_NUMBER_X if split else (3950,)
    plies_on_page = min(PAGE_PLIES, count - page * PAGE_PLIES)
    for row in range((plies_on_page + 1) // 2):
        _, y = history_origin(row * 2)
        label = str(page * (PAGE_PLIES // 2) + row + 1)
        advance = text_width(label, 91, weight="regular")
        for x in right_edges:
            write_text(path, label, x - advance - panel_advance, y, 91)
    return path


def _other(side):
    return ("B" if side[0] == "W" else "W") + side[1:]


def _log(input_glyph):
    return "score." + input_glyph


def _logged_coords(capture):
    return tuple(f"score.coord{i:02}{'x' if capture else ''}" for i in range(SLOTS))


def _logged_promotions(capture):
    return tuple(f"score.promo{glyph[-3:]}{'x' if capture else ''}" for glyph in PROMOTIONS)


def _logged_fields():
    return [*map(_log, KINDS + QUALIFIERS + NOTES), *_logged_coords(False), *_logged_coords(True),
            *_logged_promotions(False), *_logged_promotions(True), *CASTLE_ENDS]


def _draw_mono(content):
    path = Path()
    for i, char in enumerate(content):
        width = text_width(char, HISTORY_TEXT_SIZE, weight="medium")
        write_text(path, char, i * CELL + (CELL - width) / 2, 0, HISTORY_TEXT_SIZE, weight="medium")
    return path


def _rect(left, bottom, right, top):
    outline = Path()
    outline.moveTo(left, bottom)
    outline.lineTo(right, bottom)
    outline.lineTo(right, top)
    outline.lineTo(left, top)
    outline.close()
    return outline


def _write_footer(path, label, split):
    x = SPLIT_FOOTER_X - SPLIT_ADVANCE if split else HISTORY_FOOTER_X - HISTORY_ADVANCE
    write_text(path, label, x, HISTORY_FOOTER_Y, HISTORY_FOOTER_SIZE, weight="semibold")


def _cursor(ply, count, *, split=False):
    path = Path()
    if ply == count:
        _write_footer(path, "Score complete", split)
        return path, 0
    else:
        side = "White" if ply % 2 == 0 else "Black"
        label = f"Move {ply // 2 + 1:02}  /  {side} to move"
        if ply == 0 or ply % PAGE_PLIES:
            x, y = history_origin(ply % PAGE_PLIES)
            x = SPLIT_SCORE_X[ply % 2] - SPLIT_ADVANCE if split else x - HISTORY_ADVANCE
            border = _rect(x - 23, y - 19, x + 627, y + 87)
            opening = _rect(x - 19, y - 15, x + 623, y + 83)
            path.addPath(op(border, opening, PathOp.DIFFERENCE))
    _write_footer(path, label, split)
    # The board already provides a right margin before the editable notation.
    return path, 0


def glyphs(count):
    """Yield name, outline, advance; records stay zero-advance marks."""
    yield "scoreOpened", None, 0
    yield "scorePageBreak", None, 0
    yield "scoreHidden", None, 0
    for page in _pages(count):
        yield f"scorePage{page:02}", _page_path(page, count), 0
        yield f"splitScorePage{page:02}", _page_path(page, count, split=True), 0
    for ply in range(count):
        yield from ((name, None, 0) for name in _headers(ply))
        yield f"splitScore{ply:02}", None, 0
    for item in KINDS:
        piece = item[8]
        yield _log(item), _draw_mono("" if piece == "P" else piece), 0
    for item in QUALIFIERS:
        yield _log(item), _draw_mono(fallback_text(item)), 0
    for capture in (False, True):
        fields = _logged_coords(capture) + _logged_promotions(capture)
        for name, input_glyph in zip(fields, SQUARES + PROMOTIONS):
            yield name, _draw_mono(("x" if capture else "") + fallback_text(input_glyph)), 0
    for name, token in zip(CASTLE_ENDS, CASTLE_TOKENS):
        yield name, _draw_mono(fallback_text(token).rstrip()), 0
    for glyph in CASTLE_NOTES.values():
        yield glyph, None, 0
    for item, symbol in zip(NOTES, ("+", "#")):
        yield _log(item), _draw_mono(symbol), 0
    for outcome, result in RESULTS.items():
        for prefix, split in (("score", False), ("splitScore", True)):
            footer = Path()
            _write_footer(footer, result, split)
            yield f"{prefix}GameOver{outcome}", footer, 0
    for ply in range(count + 1):
        yield f"scoreCursor{ply:02}", *_cursor(ply, count)
        yield f"splitScoreCursor{ply:02}", *_cursor(ply, count, split=True)


def definitions(count):
    headers = [name for ply in range(count) for name in _headers(ply)]
    pages = [f"scorePage{i:02}" for i in _pages(count)]
    footers = [*(f"scoreCursor{i:02}" for i in range(count + 1)),
               *(f"scoreGameOver{outcome}" for outcome in RESULTS)]
    result = [
        _class("ScoreAnchors", ["scoreOpened", *headers]),
        *(_class(f"ScoreAccepted{suffix}", [_header(ply, suffix) for ply in range(count)])
          for suffix in SIDES),
        _class("ScoreFields", _logged_fields()),
        _class("ScorePages", pages),
        _class("ScoreSplitSources", [*headers, *pages]),
        _class("ScoreSplitFooters", footers),
        _class("ScoreSplitWhite", [f"splitScore{i:02}" for i in range(0, count, 2)]),
        _class("ScoreSplitBlack", [f"splitScore{i:02}" for i in range(1, count, 2)]),
        _class("ScoreSplitPages", [f"splitScorePage{i:02}" for i in _pages(count)]),
        "@HistoryMarks = [@ScoreAnchors @ScoreFields @ScorePages @ScoreSplitWhite @ScoreSplitBlack @ScoreSplitPages scoreHidden];",
        _class("ScoreHead", list(map(_log, KINDS))),
        _class("ScorePawnHead", [_log("sanKind.P"), _log("sanKind.Px")]),
        _class("ScorePieceHead", [_log(item) for item in KINDS if item[8] != "P"]),
        _class("ScoreQual", list(map(_log, QUALIFIERS))),
        _class("ScoreQual0", [_log("sanAny")]),
        _class("ScoreQual1", list(map(_log, QUALIFIERS[1:17]))),
        _class("ScoreQual2", list(map(_log, QUALIFIERS[17:]))),
        _class("ScoreQuietEnd", _logged_coords(False)),
        _class("ScoreTakeEnd", _logged_coords(True)),
        _class("ScorePromotionQuiet", _logged_promotions(False)),
        _class("ScorePromotionTake", _logged_promotions(True)),
        f"@ScoreThreeEnd = [@ScoreTakeEnd {CASTLE_ENDS[0]}];",
        f"@ScoreEnd = [@ScoreQuietEnd @ScoreThreeEnd {CASTLE_ENDS[1]} @ScorePromotionQuiet @ScorePromotionTake];",
        _class("ScoreAnnotations", list(map(_log, NOTES))),
        _class("ScoreMateResults", [f"scoreGameOver{winner}" for winner in MATE_RESULTS]),
        _class("SANAnnotations", NOTES),
        _class("SANScoreCoordinates", ["@SANCoordinates", *PROMOTIONS]),
        single_lookup("scoreKind", "@SANAnyKind", "@ScoreHead"),
        single_lookup("scoreQual", "@SANQualifiers", "@ScoreQual"),
    ]
    result += named_lookup("mapSplitScore", [
        *(f"    sub {group(_headers(i))} by splitScore{i:02};" for i in range(count)),
        *(f"    sub {glyph} by splitScore{glyph[5:]};" for glyph in [*pages, *footers]),
    ], extension=False)
    result += named_lookup("scoreAppendMate", [
        f"    sub {end} by {end} {_log('sanNoteMate')};"
        for end in [*_logged_coords(False), *_logged_coords(True),
                    *_logged_promotions(False), *_logged_promotions(True), *CASTLE_ENDS]
    ], extension=False)
    castles = {token: f"{_log('sanKind.P')} {_log('sanAny')} {end}"
               for token, end in zip(CASTLE_TOKENS, CASTLE_ENDS)}
    result += named_lookup("scoreJoinCastleNote", [
        f"    sub {castle} {note} by {glyph};" for (castle, note), glyph in CASTLE_NOTES.items()
    ], extension=False)
    for side in ("W", "B"):
        result += named_lookup(f"scoreCastleNext{side}", [
            f"    sub {token} by {record} sanQueue{_other(side)};" for token, record in castles.items()
        ], extension=False)
        result += named_lookup(f"scoreCastleWithNote{side}", [
            f"    sub {glyph} by {castles[castle]} {_log(note)} sanQueue{_other(side)};"
            for (castle, note), glyph in CASTLE_NOTES.items()
        ], extension=False)
    for capture, kind, klass in ((False, "Quiet", "ScoreQuietEnd"), (True, "Take", "ScoreTakeEnd")):
        result.append(single_lookup("scoreDest" + kind, "@SANScoreCoordinates", f"[@{klass} @ScorePromotion{kind}]"))
        for suffix in SIDES:
            next_side = _other(suffix)
            result += named_lookup("scoreNext" + kind + suffix, [
                f"    sub {source} by {logged} sanQueue{next_side};"
                for source, logged in zip(SQUARES + PROMOTIONS, _logged_coords(capture) + _logged_promotions(capture))
            ], extension=False)
    for suffix in SIDES:
        result += named_lookup("scoreAnnotatedNext" + suffix, [
            f"    sub {glyph} by {_log(glyph)} sanQueue{_other(suffix)};"
            for glyph in NOTES
        ], extension=False)
    for ply in range(count):
        result.append(_class(f"ScoreHeader{ply:02}", [*_headers(ply), f"splitScore{ply:02}"]))
    for page in _pages(count):
        first = page * PAGE_PLIES
        result.append(_class(f"ScorePageHeaders{page:02}", [
            header for ply in range(first, min(first + PAGE_PLIES, count)) for header in _headers(ply)
        ]))
        result += named_lookup(f"scoreAddPage{page:02}", [
            f"    sub {queue} by scorePage{page:02} {queue};" for queue in ("queueW", "queueB", "queueWEP", "queueBEP")
        ], extension=False)
    return result


def finish_move(ply):
    """Swap the accepted token and commit marker for a score entry and next queue."""
    rules = [
        *named_lookup(f"scoreAccept{ply:02}", [
            f"    sub sanCommit{suffix} by {_header(ply, suffix)};" for suffix in SIDES
        ], extension=False),
    ]
    if ply and ply % PAGE_PLIES == 0:
        previous = " ".join(f"@ScoreHeader{i:02}" for i in range(ply - PAGE_PLIES, ply))
        rules += [
            *named_lookup(f"scoreBreak{ply:02}", [
                f"    sub panel' {previous} @ScoreHeader{ply:02} by scorePageBreak;",
            ], lookup_flag="UseMarkFilteringSet @ScoreAnchors", extension=False),
            *named_lookup(f"scoreTrimFields{ply:02}", [
                "    sub scorePageBreak @ScoreFields' by scoreHidden;",
            ], lookup_flag="UseMarkFilteringSet @ScoreFields", extension=False),
            *named_lookup(f"scoreTrimHeaders{ply:02}", [
                f"    sub scorePageBreak @ScorePageHeaders{ply // PAGE_PLIES - 1:02}' by scoreHidden;",
            ], lookup_flag=f"UseMarkFilteringSet @ScorePageHeaders{ply // PAGE_PLIES - 1:02}", extension=False),
            *named_lookup(f"scoreRestorePage{ply:02}", [
                "    sub scoreHidden by NULL;",
                "    sub scorePageBreak by panel;",
            ], extension=False),
        ]
    # The promotion suffix has already been computed on the committed board.
    lines = ["    sub [@SanSafetyWatch @SanSafetyBadWatch]' lookup sanSharedRestore;"]
    for suffix in SIDES:
        # A previous header is followed by logged fields, so only the fresh
        # header matches raw SAN. Share this lookup across all ply indices.
        row = f"@ScoreAccepted{suffix}"
        for token, kind in (("@SANQuiet", "Quiet"), ("@SANCapture", "Take")):
            fields = f"{row} {token}' lookup scoreKind @SANQualifiers' lookup scoreQual"
            lines.append(f"    sub {fields} @SANScoreCoordinates' lookup scoreDest{kind} @SANAnnotations' lookup scoreAnnotatedNext{suffix};")
            lines.append(f"    sub {fields} @SANScoreCoordinates' lookup scoreNext{kind}{suffix};")
        if suffix in ("W", "B"):
            lines.append(f"    sub {row} @CastleNotation' lookup scoreJoinCastleNote lookup scoreCastleWithNote{suffix} @SANAnnotations;")
            lines.append(f"    sub {row} @CastleNotation' lookup scoreCastleNext{suffix};")
    return rules + named_lookup(f"scoreWrite{ply:02}", lines, extension=False)


def final_cursor(count, panels, drawn_panels=()):
    rules = [f"    sub @ScoreHeader{ply:02} @Queue' by scoreCursor{ply + 1:02};"
             for ply in range(count)]
    rules.append(f"    sub scoreOpened {group(panels)} @Queue' by scoreCursor00;")
    pages = [f"    sub @ScorePageHeaders{page:02} @Queue' lookup scoreAddPage{page:02};"
             for page in _pages(count)]
    pages.append(f"    sub scoreOpened {group(panels)} @Queue' lookup scoreAddPage00;")
    final_page = ((count - 1) // PAGE_PLIES) * PAGE_PLIES
    full_score = " ".join(f"@ScoreHeader{ply:02}" for ply in range(final_page, count))
    reached_limit = [
        f"    sub {prefix}{source}' {full_score} @Queue by {prefix}{target};"
        for prefix, source, target in (
            ("", "panel", "panelLimit"), ("", "panelCheck", "panelCheckLimit"),
            ("flip", "panel", "panelLimit"), ("flip", "panelCheck", "panelCheckLimit"),
        )
    ]
    draw_result = []
    if drawn_panels:
        draw_labels = group([*drawn_panels, *("flip" + panel for panel in drawn_panels)])
        draw_result.append(f"    sub {draw_labels} @Queue' by scoreGameOverDraw;")
    return [
        *named_lookup("scoreMoveLimit", reached_limit,
                      lookup_flag="UseMarkFilteringSet @ScoreAnchors", extension=False),
        *named_lookup("scoreCurrentPage", pages,
                      lookup_flag="UseMarkFilteringSet @ScoreAnchors", extension=False),
        *named_lookup("scoreEndOfGame", [
            "    sub [panelMate flippanelMate] @BlackQueue' by scoreGameOverWhite;",
            "    sub [panelMate flippanelMate] @WhiteQueue' by scoreGameOverBlack;",
            *draw_result,
        ], lookup_flag="IgnoreMarks", extension=False),
        *named_lookup("scoreMateNotation", [
            f"    sub @ScoreEnd {_log('sanNotePlus')}' @ScorePages @ScoreMateResults by {_log('sanNoteMate')};",
            "    sub @ScoreEnd' lookup scoreAppendMate @ScorePages @ScoreMateResults;",
        ], extension=False),
        *named_lookup("scoreNextInput", rules,
                      lookup_flag="UseMarkFilteringSet @ScoreAnchors", extension=False),
    ]


def split_program(split_panels):
    """Project the visible page into the two separate score columns."""
    return named_lookup("showSplitScore", [
        f"    sub {group(split_panels)} [@ScoreSplitSources @ScoreSplitFooters]' lookup mapSplitScore;",
    ], lookup_flag="UseMarkFilteringSet @ScoreSplitSources", extension=False)


def positioning(count):
    lines = ["feature mark {"]
    for ply in range(count):
        page = ply // PAGE_PLIES
        if ply % PAGE_PLIES == 0:
            lines += [f"  lookup scorePlacement{page:02} useExtension {{", "    lookupflag 0;"]
        x, y = history_origin(ply % PAGE_PLIES)
        x -= HISTORY_ADVANCE
        row = f"@ScoreHeader{ply:02}"

        def offset(characters=0):
            return f"<{x + characters * CELL} {y} 0 0>"

        lines.append(f"    pos {row} @ScoreHead' {offset()};")
        for heads, head_len in (("@ScorePawnHead", 0), ("@ScorePieceHead", 1)):
            lines.append(f"    pos {row} {heads} @ScoreQual' {offset(head_len)};")
            for qual_len in range(3):
                stem = f"{row} {heads} @ScoreQual{qual_len}"
                total = head_len + qual_len
                lines.append(f"    pos {stem} @ScoreEnd' {offset(total)};")
                for body, extra in (("@ScoreQuietEnd", 2), ("@ScoreThreeEnd", 3)):
                    lines.append(f"    pos {stem} {body} @ScoreAnnotations' {offset(total + extra)};")
        lines.append(f"    pos {row} @ScorePawnHead @ScoreQual0 {CASTLE_ENDS[1]} @ScoreAnnotations' {offset(5)};")
        lines.append(f"    pos {row} @ScorePawnHead @ScoreQual0 @ScorePromotionQuiet @ScoreAnnotations' {offset(4)};")
        lines.append(f"    pos {row} @ScorePawnHead @ScoreQual1 @ScorePromotionTake @ScoreAnnotations' {offset(6)};")
        if ply % PAGE_PLIES == PAGE_PLIES - 1 or ply == count - 1:
            lines.append(f"  }} scorePlacement{page:02};")
    lines += ["  lookup scoreSplitPlacement {", "    lookupflag 0;"]
    for side, label in enumerate(("White", "Black")[:count]):
        original_x, _ = history_origin(side)
        shift = SPLIT_SCORE_X[side] - SPLIT_ADVANCE - (original_x - HISTORY_ADVANCE)
        positions = f"<{shift} 0 0 0>"
        stem = "@ScoreSplit" + label
        for field in ("@ScoreHead", "@ScoreQual", "@ScoreEnd", "@ScoreAnnotations"):
            lines.append(f"    pos {stem} {field}' {positions};")
            stem += f" {field}"
    lines.append("  } scoreSplitPlacement;")
    return lines + ["} mark;"]
