"""TrueType glyph substitutions for the active king and attack geometry."""

from board_geom import (
    KNIGHT, PIECES, SIDE, SLOTS, at, board_class, group, name, named_lookup,
    rule, shifted, single_lookup,
)


def _lanes():
    """Mark filters retain a straight rank, file, or diagonal in board order."""
    yield from (
        ("Orth", tuple(r * SIDE + f for f in range(SIDE)))
        for r in range(SIDE)
    )
    yield from (
        ("Orth", tuple(r * SIDE + f for r in range(SIDE)))
        for f in range(SIDE)
    )
    for slash in (False, True):
        for diagonal in range(1 - SIDE, SIDE):
            cells = tuple(
                i for i in range(SLOTS)
                if i // SIDE - (SIDE - 1 - i % SIDE if slash else i % SIDE) == diagonal
            )
            if len(cells) > 1:
                yield "Diag", cells


def _black_flight(index):
    return group([name("flightBlack", index, ".")] + [
        name("flight", index, p) for p in "PNBRQ"
    ])


def definitions():
    result = [
        "@AttackWhiteKing = " + board_class(("tile",), "K") + ";",
        "@AttackBlackKing = " + board_class(("tile",), "k") + ";",
        "@AttackActiveWhite = " + board_class(("active",), "K") + ";",
        "@AttackActiveBlack = " + board_class(("active",), "k") + ";",
        "@AttackWhiteMayLand = " + board_class(("tile",), ".pnbrq") + ";",
        "@AttackBlackMayLand = " + board_class(("tile",), ".PNBRQ") + ";",
        "@AttackWhiteFlight = " + board_class(("flight",), ".pnbrq") + ";",
        "@AttackBlackFlight = " + group([
            name("flightBlack" if p == "." else "flight", i, p)
            for i in range(SLOTS) for p in ".PNBRQ"
        ]) + ";",
        "@AttackFlight = " + board_class(("flight",), PIECES) + ";",
        "@AttackFlightBlackEmpty = " + board_class(("flightBlack",), ".") + ";",
        "@AttackEitherFlight = [@AttackFlight @AttackFlightBlackEmpty];",
        "@AttackUnsafe = " + board_class(("unsafe",), PIECES) + ";",
        "@AttackUnsafeEmpty = " + board_class(("unsafe",), ".") + ";",
        "@AttackTiles = " + board_class(("tile",), PIECES) + ";",
        "@AttackEmpty = " + board_class(("tile",), ".") + ";",
        "@AttackClear = " + board_class(("tile", "flight", "unsafe", "flightBlack"), ".") + ";",
        "@AttackClearFromWhite = [@AttackClear @AttackActiveWhite];",
        "@AttackClearFromBlack = [@AttackClear @AttackActiveBlack];",
        "@AttackCheckers = " + board_class(("checker",), PIECES[1:]) + ";",
        "@AttackOccupied = " + board_class(("tile",), PIECES[1:]) + ";",
        single_lookup("attackMakeActiveWhite", "@AttackWhiteKing", "@AttackActiveWhite"),
        single_lookup("attackMakeActiveBlack", "@AttackBlackKing", "@AttackActiveBlack"),
        single_lookup("attackMakeWhiteFlight", "@AttackWhiteMayLand", "@AttackWhiteFlight"),
        single_lookup("attackMakeBlackFlight", "@AttackBlackMayLand", "@AttackBlackFlight"),
        single_lookup("attackMakeChecker", "@AttackOccupied", "@AttackCheckers"),
        "lookup attackMakeUnsafe {",
        "  sub @AttackFlight by @AttackUnsafe;",
        "  sub @AttackFlightBlackEmpty by @AttackUnsafeEmpty;",
        "} attackMakeUnsafe;",
    ]
    for lane, (_, squares) in enumerate(_lanes()):
        allowed = " ".join(f"@Sq{i:02}" for i in squares)
        result.append(f"@AttackLane{lane:02} = [{allowed}];")
    for side, case in (("White", str.upper), ("Black", str.lower)):
        for key, pieces in (("Orth", "RQ"), ("Diag", "BQ"), ("King", "K"), ("Pawn", "P")):
            for view, states in (("Current", ("tile",)), ("Moving", ("tile", "flight", "unsafe"))):
                glyphs = board_class(states, case(pieces))
                result.append(f"@Attack{side}{view}{key} = {glyphs};")
    return result


def _attack_lane_pattern(kind, span, move_test):
    phase = "Moving" if move_test else "Current"
    for defending, attacking, white in (("White", "Black", True), ("Black", "White", False)):
        enemy_slider = f"@Attack{attacking}{phase}{kind}"
        enemy_king = f"@Attack{attacking}{phase}King"
        enemy_pawn = f"@Attack{attacking}{phase}Pawn"
        if move_test:
            target = f"@Attack{defending}Flight' lookup attackMakeUnsafe"
            source = enemy_slider
            clear = f"@AttackClearFrom{defending}"
            for distance in range(span - 1):
                gap = (clear + " ") * distance
                yield f"    sub {source} {gap}{target};"
                yield f"    sub {target} {gap}{source};"
            yield f"    sub {enemy_king} {target};"
            yield f"    sub {target} {enemy_king};"
            if kind == "Diag":
                tokens = (target, enemy_pawn) if white else (enemy_pawn, target)
                yield "    sub " + " ".join(tokens) + ";"
        else:
            target = f"@AttackActive{defending}"
            source = f"{enemy_slider}' lookup attackMakeChecker"
            for distance in range(span - 1):
                gap = "@AttackEmpty " * distance
                yield f"    sub {source} {gap}{target};"
                yield f"    sub {target} {gap}{source};"
            yield f"    sub {enemy_king}' lookup attackMakeChecker {target};"
            yield f"    sub {target} {enemy_king}' lookup attackMakeChecker;"
            if kind == "Diag":
                pawn = f"{enemy_pawn}' lookup attackMakeChecker"
                tokens = (target, pawn) if white else (pawn, target)
                yield "    sub " + " ".join(tokens) + ";"


def _knight_attack_rules(move_test):
    for dest in range(SLOTS):
        for df, dr in KNIGHT:
            origin = shifted(dest, df, dr)
            if origin is None:
                continue
            for white in (True, False):
                knight = "n" if white else "N"
                if move_test:
                    target = at(dest, ".pnbrq", ("flight",)) if white else _black_flight(dest)
                    attacker = at(origin, knight, ("tile", "flight", "unsafe"))
                    yield rule({origin: attacker, dest: target}, dest, lookup="attackMakeUnsafe")
                else:
                    king = at(dest, "K" if white else "k", ("active",))
                    yield rule({origin: at(origin, knight), dest: king}, origin, lookup="attackMakeChecker")


def program(hints=False):
    rules = [
        *named_lookup(
            "attackActivateWhite",
            ["    sub @AttackWhiteKing' lookup attackMakeActiveWhite @WhiteQueue;"],
            lookup_flag="UseMarkFilteringSet @AttackWhiteKing",
            extension=False,
        ),
        *named_lookup(
            "attackActivateBlack",
            ["    sub @AttackBlackKing' lookup attackMakeActiveBlack @BlackQueue;"],
            lookup_flag="UseMarkFilteringSet @AttackBlackKing",
            extension=False,
        ),
    ]
    if hints:
        import chess_draw
        import chess_legal
        import chess_turn
        rules += chess_legal.flag_king()
    for lane, _ in enumerate(_lanes()):
        transit = [
            f"    sub @AttackActive{side} @Attack{side}MayLand' lookup attackMake{side}Flight;"
            for side in ("White", "Black")
        ] + [
            f"    sub @Attack{side}MayLand' lookup attackMake{side}Flight @AttackActive{side};"
            for side in ("White", "Black")
        ]
        rules += named_lookup(
            f"attackMarkFlight{lane:02}", transit,
            lookup_flag=f"UseMarkFilteringSet @AttackLane{lane:02}", extension=False,
        )
    for lane, (kind, cells) in enumerate(_lanes()):
        rules += named_lookup(
            f"attackMarkUnsafe{lane:02}", _attack_lane_pattern(kind, len(cells), move_test=True),
            lookup_flag=f"UseMarkFilteringSet @AttackLane{lane:02}", extension=False,
        )
    rules += named_lookup("attackKnightDestinations", _knight_attack_rules(move_test=True),
                          lookup_flag="UseMarkFilteringSet @Board" if hints else "0")
    rules += [
        *named_lookup(
            "attackNoteKingEscape",
            ["    sub panel' @AttackEitherFlight by panelEscape;"],
            lookup_flag="UseMarkFilteringSet @AttackEitherFlight",
            extension=False,
        ),
        *(chess_draw.prepare() if hints else []),
        *(chess_legal.retain_king_flights() if hints else []),
        *(chess_turn.retain_king_flights() if hints else []),
        *named_lookup(
            "attackResetCandidates",
            [
                "    sub @AttackFlight by @AttackTiles;",
                "    sub @AttackUnsafe by @AttackTiles;",
                "    sub @AttackFlightBlackEmpty by @AttackEmpty;",
            ],
            extension=False,
        ),
    ]
    for lane, (kind, cells) in enumerate(_lanes()):
        rules += named_lookup(
            f"attackMarkCheckers{lane:02}", _attack_lane_pattern(kind, len(cells), move_test=False),
            lookup_flag=f"UseMarkFilteringSet @AttackLane{lane:02}", extension=False,
        )
    rules += named_lookup("attackKnightCheckers", _knight_attack_rules(move_test=False),
                          lookup_flag="UseMarkFilteringSet @Board" if hints else "0")
    if hints:
        rules += chess_legal.count_checks()
        rules += chess_turn.count_checks()
    rules += [
        *named_lookup(
            "attackReportCheck",
            [
                "    sub panelEscape' @AttackCheckers by panelCheck;",
                "    sub panel' @AttackCheckers @AttackCheckers by panelDouble;",
                "    sub panel' @AttackCheckers by panelSingle;",
            ],
            lookup_flag="UseMarkFilteringSet @AttackCheckers",
            extension=False,
        ),
        *(chess_draw.skip_check() if hints else []),
        *named_lookup("attackRestorePanel", ["    sub panelEscape by panel;"], extension=False),
    ]
    return rules
