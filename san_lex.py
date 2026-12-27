"""Compile an OpenType lexer for a bounded stream of algebraic moves.

The input remains unchanged. Each ordinary move emits a kind, optional
disambiguation, and destination, while unused or partial text stays literal.
"""

from board_geom import SLOTS, group, named_lookup, single_lookup

PIECE_LETTERS = "KQRBN"
PROMOTION_PIECES = "QRBN"
FILES = "abcdefgh"
RANKS = "12345678"
RAW_CHARS = "".join(chr(value) for value in range(32, 127))
SEPARATORS = " ;"
PASTE_START = "sanLexPasteStart"
PASTE_END = "sanLexPasteEnd"
CLAIM_TOKEN = "sanDrawClaim"
PROPOSED_CLAIM_TOKEN = "sanProposedDrawClaim"


def _raw(char):
    return f"uni{ord(char):04X}"


def scoped_glyph(char):
    return f"sanLexInput{ord(char):04X}"


def _paste_scoped(char):
    return f"sanLexPaste{ord(char):04X}"


def promotion_coordinate(square, piece):
    return f"sanPromoCoord{square:02}{piece}"


def _promotion_tokens():
    return [f"sanPromote{piece}" for piece in PROMOTION_PIECES]


def _names(chars, formatter):
    return [formatter(char) for char in chars]


def _indexed(prefix, count):
    return [f"{prefix}{i}" for i in range(count)]


def _lex_class(label, values):
    return f"@{label} = {group(values)};"


def _binding(name, source, target):
    return single_lookup(name, source, group(target) if not isinstance(target, str) else target)


def _case_binding(name, source, target):
    targets = group(target)
    return [
        f"lookup {name} {{",
        f"    sub @{source}Lower by {targets};",
        f"    sub @{source}Upper by {targets};",
        f"}} {name};",
    ]


def _piece_names(stem):
    return [f"{stem}.{letter}" for letter in PIECE_LETTERS]


def _case_bindings():
    return [
        ("sanLexPieceQ", "SanLexPiece", _piece_names("sanLexHead")),
        ("sanLexPieceX", "SanLexPiece", [f"sanLexHead.{p}x" for p in PIECE_LETTERS]),
        ("sanLexPieceDQ", "SanLexPiece", _piece_names("sanKind")),
        ("sanLexPieceDX", "SanLexPiece", [f"sanKind.{p}x" for p in PIECE_LETTERS]),
        ("sanLexPawnQ", "SanLexFile", _indexed("sanLexPawn", 8)),
        ("sanLexPawnX", "SanLexFile", _indexed("sanLexPawnX", 8)),
        ("sanLexQualFile", "SanLexFile", _indexed("sanFile", 8)),
        ("sanLexWideFile", "SanLexFile", _indexed("sanLexWideFile", 8)),
        ("sanLexDestFile", "SanLexFile", _indexed("sanLexDestFile", 8)),
    ]


def definitions(paste=True):
    """Return top-level FEA classes and helpers referenced by the lexer."""
    promotion = [
        _lex_class("SanLexPromotionLower", _names(PROMOTION_PIECES.lower(), scoped_glyph)),
        _lex_class("SanLexPromotionUpper", _names(PROMOTION_PIECES, scoped_glyph)),
        "@SanLexPromotion = [@SanLexPromotionLower @SanLexPromotionUpper];",
        *_case_binding("sanLexPromote", "SanLexPromotion", _promotion_tokens()),
        _binding("sanLexClaim", group(_names("cC", scoped_glyph)), CLAIM_TOKEN),
        _binding("sanLexProposedClaim", group(_names("cC", scoped_glyph)), PROPOSED_CLAIM_TOKEN),
        _binding("sanLexEraseClaimLetters", group(_names("lLaAiImM", scoped_glyph)), "sanLexDrop"),
    ] if not paste else []
    return [
        _lex_class("SanLexRaw", _names(RAW_CHARS, _raw)),
        _lex_class("SanLexScoped", _names(RAW_CHARS, scoped_glyph)),
        *([_lex_class("SanLexPasteScoped", _names(RAW_CHARS, _paste_scoped))] if paste else []),
        _lex_class("SanLexBody", _names((c for c in RAW_CHARS if c not in SEPARATORS), scoped_glyph)),
        _lex_class("SanLexSeparator", _names(SEPARATORS, scoped_glyph) + ([PASTE_END] if paste else [])),
        _lex_class("SanLexFileLower", _names(FILES, scoped_glyph)),
        _lex_class("SanLexFileUpper", _names(FILES.upper(), scoped_glyph)),
        "@SanLexFile = [@SanLexFileLower @SanLexFileUpper];",
        _lex_class("SanLexRank", _names(RANKS, scoped_glyph)),
        _lex_class("SanLexDigit", _names("0123456789", scoped_glyph)),
        _lex_class("SanLexPieceUpper", _names(PIECE_LETTERS, scoped_glyph)),
        _lex_class("SanLexPieceLower", _names(PIECE_LETTERS.lower(), scoped_glyph)),
        "@SanLexPiece = [@SanLexPieceUpper @SanLexPieceLower];",
        _lex_class("SanLexB", _names("bB", scoped_glyph)),
        _lex_class("SanLexCapture", _names("xX", scoped_glyph)),
        _lex_class("SanLexExplicitPawn", _names("pP", scoped_glyph)),
        _lex_class("SanLexSuffix", _names("+#", scoped_glyph)),
        _lex_class("SanLexQuality", _names("!?", scoped_glyph)),
        _lex_class("SanLexErasable", _names("0123456789xXpP=+#-Oo.*/!?$", scoped_glyph)),
        _lex_class("SanLexCastleHead", _names("Oo0", scoped_glyph)),
        _lex_class("SanLexCastleLetter", _names("Oo", scoped_glyph)),
        "@SanLexBoundary = [sanStart sanLexBound];",
        *promotion,
        *(line for spec in _case_bindings() for line in _case_binding(*spec)),
        _binding("sanLexQualRank", "@SanLexRank", _indexed("sanRank", 8)),
        _binding("sanLexWideRank", "@SanLexRank", _indexed("sanLexWideRank", 8)),
        _binding("sanLexDestRank", "@SanLexRank", _indexed("sanLexDestRank", 8)),
        _binding("sanLexErase", "@SanLexErasable", "sanLexDrop"),
        _binding("sanLexStoreSuffix", "@SanLexSuffix", ["sanNotePlus", "sanNoteMate"]),
        _binding("sanLexMakeBoundary", f"[@SanLexSeparator {scoped_glyph('.')}]", "sanLexBound"),
        _binding("sanLexBishopOrPawn", "@SanLexB", "sanLexBishopOrPawnHead"),
        _binding("sanLexCastleQ", "@SanLexCastleHead", "sanCastleQ"),
        _binding("sanLexCastleK", "@SanLexCastleHead", "sanCastleK"),
        *(named_lookup("sanLexPasteAppend", [
            f"    sub {_paste_scoped(char)} by {scoped_glyph(char)} {PASTE_END};"
            for char in RAW_CHARS
        ], extension=False) if paste else []),
    ]


def _grammar_forms(promotion=False):
    capture = ("@SanLexCapture", "sanLexErase")
    file_dest = ("@SanLexFile", "sanLexDestFile")
    rank_dest = ("@SanLexRank", "sanLexDestRank")
    # Longer forms take priority over their shorter prefixes.
    for queen_side in (True, False):
        for glyph in ("@SanLexCastleLetter", scoped_glyph("0")):
            glyphs = [(glyph, f"sanLexCastle{'Q' if queen_side else 'K'}")]
            glyphs += [(scoped_glyph("-"), "sanLexErase"), (glyph, "sanLexErase")] * (2 if queen_side else 1)
            yield glyphs
    pawn_capture = [("@SanLexFile", "sanLexPawnX"), capture, file_dest]
    explicit_pawn = ("@SanLexExplicitPawn", "sanLexErase")
    pawn_quiet = [("@SanLexFile", "sanLexPawnQ")]
    if promotion:
        choice = [(scoped_glyph("="), "sanLexErase"), ("@SanLexPromotion", "sanLexPromote")]
        # A promotion is unambiguously a pawn move, even with a b-file capture.
        for prefix in ([explicit_pawn, *pawn_capture], pawn_capture, pawn_quiet):
            yield [*prefix, rank_dest, *choice]
    # Only a bare Bx/bx is shared between a bishop and a b-file pawn.
    yield [("@SanLexB", "sanLexBishopOrPawn"), capture, file_dest, rank_dest]
    for take in (True, False):
        action = "X" if take else "Q"
        for qualifier in (
            [("@SanLexFile", "sanLexWideFile"), ("@SanLexRank", "sanLexWideRank")],
            [("@SanLexFile", "sanLexQualFile")],
            [("@SanLexRank", "sanLexQualRank")],
            [],
        ):
            mark = "D" if qualifier else ""
            piece = ("@SanLexPiece", f"sanLexPiece{mark}{action}")
            yield [piece, *qualifier, *([capture] if take else []), file_dest, rank_dest]
    yield [explicit_pawn, *pawn_capture, rank_dest]
    yield [*pawn_capture, rank_dest]
    yield [*pawn_quiet, rank_dest]


def _match(fields, bind):
    tokens = [glyph + "'" + (f" lookup {action}" if bind and action else "") for glyph, action in fields]
    return "@SanLexBoundary " + " ".join(tokens)


def _claim_grammar():
    def word(action):
        return [(group(_names(char + char.upper(), scoped_glyph)),
                 action if char == "c" else "sanLexEraseClaimLetters") for char in "claim"]

    space = (scoped_glyph(" "), "sanLexMakeBoundary")
    separator = (scoped_glyph(";"), "sanLexMakeBoundary")
    current = word("sanLexClaim")
    prospective = word("sanLexProposedClaim")
    for length in range(4, 0, -1):
        gap = [space] * length
        yield f"    sub {_match([*prospective, *gap], True)} @SanLexBody;"
        yield f"    sub {_match([*current, *gap, separator], True)};"
    yield f"    sub {_match([*current, separator], True)};"
    yield f"    ignore sub {_match([*current, space], False)} @SanLexScoped;"
    yield f"    sub {_match([*current, space], True)};"


def _grammar_rules(commit=False):
    yield "    sub @SanLexBoundary @SanLexSeparator' by sanLexBound;"
    # The last dot becomes the next move's boundary, including in `1.e4`.
    for digits in range(3, 0, -1):
        for dots in (3, 1):
            fields = [("@SanLexDigit", "sanLexErase")] * digits
            fields += [(scoped_glyph("."), "sanLexErase")] * (dots - 1)
            fields += [(scoped_glyph("."), "sanLexMakeBoundary")]
            yield f"    sub {_match(fields, True)};"
    for result in ("1/2-1/2", "1-0", "0-1", "*"):
        fields = [(scoped_glyph(char), "sanLexErase") for char in result]
        yield f"    sub {_match(fields + [('@SanLexSeparator', 'sanLexMakeBoundary')], True)};"
        yield f"    ignore sub {_match(fields, False)} @SanLexBody;"
        yield f"    sub {_match(fields, True)};"
    # PGN numeric annotation glyphs are separate tokens (for example, $14).
    if commit:
        yield from _claim_grammar()
        for digits in range(3, 0, -1):
            fields = [(scoped_glyph("$"), "sanLexErase")]
            fields += [("@SanLexDigit", "sanLexErase")] * digits
            fields.append(("@SanLexSeparator", "sanLexMakeBoundary"))
            yield f"    sub {_match(fields, True)};"
    suffix_action = "sanLexStoreSuffix" if commit else "sanLexErase"
    question = (scoped_glyph("?"), "sanLexErase")
    gap = (scoped_glyph(" "), "sanLexMakeBoundary")
    separator = ("@SanLexSeparator", "sanLexMakeBoundary")
    typed_separator = (group([scoped_glyph(char) for char in SEPARATORS]), "sanLexMakeBoundary")
    for form in _grammar_forms(promotion=commit):
        for suffix in ([("@SanLexSuffix", suffix_action)], []):
            fields = form + suffix
            yield f"    sub {_match([*fields, separator], True)};"
            if commit:
                # Consume a shortlist query only when a complete move follows it.
                # The original question mark stays in the editable text.
                yield f"    sub {_match([question, *fields, typed_separator], True)};"
                yield f"    sub {_match([question, gap, *fields, typed_separator], True)};"
                continue
            # Only match a complete move. An unparsed continuation
            # blocks the rule, so a malformed prefix is never replayed.
            yield f"    ignore sub {_match(fields, False)} @SanLexBody;"
            yield f"    sub {_match(fields, True)};"


def _expand_heads():
    yield "    sub sanLexBishopOrPawnHead by sanKind.BPx sanAny;"
    for piece in PIECE_LETTERS:
        for capture in ("", "x"):
            yield f"    sub sanLexHead.{piece}{capture} by sanKind.{piece}{capture} sanAny;"
    for i in range(8):
        yield f"    sub sanLexPawn{i} by sanKind.P sanAny sanLexDestFile{i};"
        yield f"    sub sanLexPawnX{i} by sanKind.Px sanFile{i};"


def _coordinates():
    for i in range(SLOTS):
        rank, file = divmod(i, 8)
        yield f"    sub sanLexDestFile{file} sanLexDestRank{rank} by sanCoord{i:02};"
        yield f"    sub sanLexWideFile{file} sanLexWideRank{rank} by sanSquare{i:02};"


def _promotions():
    for i in range(SLOTS):
        for piece, token in zip(PROMOTION_PIECES, _promotion_tokens()):
            yield f"    sub sanCoord{i:02} {token} by {promotion_coordinate(i, piece)};"


def program(commit=False, extra_spaces=()):
    """Return FEA inside rlig, after trigger matching and before board expansion."""
    # Only the earlier prototypes retain the paste opener and synthetic boundary.
    scope = [] if commit else [
        f"    sub [{PASTE_START} @SanLexPasteScoped] @SanLexRaw' by @SanLexPasteScoped;"
    ]
    opener = "[sanStart sanLexBound @SanLexScoped]" if commit else "[sanStart @SanLexScoped]"
    scope.append(f"    sub {opener} @SanLexRaw' by @SanLexScoped;")
    if extra_spaces:
        spaces = group(extra_spaces)
        if not commit:
            scope.append(f"    sub [{PASTE_START} @SanLexPasteScoped] {spaces}' by {_paste_scoped(' ')};")
        scope.append(f"    sub {opener} {spaces}' by {scoped_glyph(' ')};")
    decorations = []
    if commit:
        tail = "[@SanLexRank @SanLexSuffix]"
        promotion_tail = f"{scoped_glyph('=')} @SanLexPromotion"
        quality = "@SanLexQuality' lookup sanLexErase"
        plus = scoped_glyph("+")
        decorations = [
            *named_lookup("sanLexStripQuality", [
                f"    sub {tail} {quality} {quality} @SanLexSeparator;",
                f"    sub {tail} {quality} @SanLexSeparator;",
                f"    sub {promotion_tail} {quality} {quality} @SanLexSeparator;",
                f"    sub {promotion_tail} {quality} @SanLexSeparator;",
            ], extension=False),
            *named_lookup("sanLexRemoveQuality", ["    sub sanLexDrop by NULL;"], extension=False),
            *named_lookup("sanLexFoldCheck", [
                f"    sub @SanLexRank {plus} {plus}' @SanLexSeparator by NULL;",
                f"    sub {promotion_tail} {plus} {plus}' @SanLexSeparator by NULL;",
            ], extension=False),
        ]
    return [
        *named_lookup("sanLexScope", scope, extension=False),
        *(named_lookup(
            "sanLexEndPaste",
            [
                "    ignore sub @SanLexPasteScoped' @SanLexPasteScoped;",
                "    sub @SanLexPasteScoped' lookup sanLexPasteAppend;",
            ],
            extension=False,
        ) + named_lookup(
            "sanLexNormalizePaste",
            [
                f"    sub {PASTE_START} by sanStart;",
                "    sub @SanLexPasteScoped by @SanLexScoped;",
            ],
            extension=False,
        ) if not commit else []),
        *decorations,
        *named_lookup("sanLexGrammar", _grammar_rules(commit), extension=False),
        *named_lookup("sanLexExpand", _expand_heads(), extension=False),
        *named_lookup("sanLexCoordinates", _coordinates(), extension=False),
        *named_lookup(
            "sanLexFinish",
            [
                "    sub sanLexDrop by NULL;",
                "    sub sanLexBound by NULL;",
                *([f"    sub {PASTE_END} by NULL;"] if not commit else []),
            ],
            extension=False,
        ),
        *(named_lookup("sanLexPromotions", _promotions(), extension=False) if commit else []),
        *(named_lookup(
            "sanLexLiteral",
            ["    sub @SanLexScoped by @SanLexRaw;"],
            extension=False,
        ) if not commit else []),
    ]


def glyph_names(paste=True):
    """Return names to allocate, excluding the caller's sanStart marker."""
    yield from _names(RAW_CHARS, scoped_glyph)
    if paste:
        yield from _names(RAW_CHARS, _paste_scoped)
        yield from (PASTE_START, PASTE_END)
    else:
        yield CLAIM_TOKEN
        yield PROPOSED_CLAIM_TOKEN
        yield from _promotion_tokens()
        for i in range(SLOTS):
            yield from (promotion_coordinate(i, piece) for piece in PROMOTION_PIECES)
    yield from ("sanLexBishopOrPawnHead", "sanKind.BPx")
    yield from _piece_names("sanLexHead")
    yield from (f"sanLexHead.{piece}x" for piece in PIECE_LETTERS)
    for piece in "P" + PIECE_LETTERS:
        yield f"sanKind.{piece}"
        yield f"sanKind.{piece}x"
    for prefix in (
        "sanLexPawn", "sanLexPawnX", "sanLexDestFile", "sanLexDestRank",
        "sanLexWideFile", "sanLexWideRank", "sanFile", "sanRank",
    ):
        yield from _indexed(prefix, 8)
    for i in range(SLOTS):
        yield f"sanCoord{i:02}"
        yield f"sanSquare{i:02}"
    yield from ("sanAny", "sanLexDrop", "sanLexBound", "sanCastleK", "sanCastleQ", "sanNotePlus", "sanNoteMate")


def fallback_text(glyph):
    """Visible text for a parsed token that the replay engine could not consume."""
    if glyph.startswith("sanLexInput"):
        return chr(int(glyph[-4:], 16))
    if glyph.startswith("sanPromoCoord"):
        return fallback_text("sanCoord" + glyph[-3:-1]) + "=" + glyph[-1]
    if glyph.startswith(("sanCoord", "sanSquare")):
        index = int(glyph[-2:])
        rank, file = divmod(index, 8)
        return FILES[file] + RANKS[rank]
    if glyph.startswith("sanFile"):
        return FILES[int(glyph[-1])]
    if glyph.startswith("sanRank"):
        return RANKS[int(glyph[-1])]
    if glyph == "sanKind.BPx":
        return "bx"
    if glyph.startswith("sanKind."):
        return glyph[8:].replace("P", "") + (" " if glyph.endswith("x") else "")
    if glyph == "sanCastleK":
        return "O-O "
    if glyph == "sanCastleQ":
        return "O-O-O "
    if glyph in (CLAIM_TOKEN, PROPOSED_CLAIM_TOKEN):
        return "claim "
    if glyph in ("sanNotePlus", "sanNoteMate"):
        return "+" if glyph == "sanNotePlus" else "#"
    return ""
