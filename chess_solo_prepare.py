# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Prepare a board for an engine move using the ordinary safety diagnostics."""

import board_defense
from board_geom import PIECES, SIDE, SLOTS, at, group, name, named_lookup, neighbors
from chess_mate_probe import _per_attack_lane, _per_defense_axis

SEARCH = "soloSearch"
CHECK = "soloSearchCheck"
DOUBLE = "soloSearchDouble"
DONE = "soloSearchDone"
LIVE = (SEARCH, CHECK, DOUBLE)
SEARCHES = (*LIVE, DONE)
RETAIN_FLIGHTS = tuple(f"soloRetainFlights{index}" for index in range(9))

PREPARE_FLIGHTS = (
    "soloPrepareActiveKing", "soloPrepareFlights", "soloPrepareUnsafeFlights",
    *RETAIN_FLIGHTS,
)
PREPARE_REPLIES = (
    "soloPrepareClearFlights", "soloPrepareCheckers", "soloPrepareClassify",
    "soloPrepareBlockSquares", "soloPreparePins",
)
RESTORE = "soloRestorePreparedBoard"


def scan(label, anchor, calls, queue=None):
    """Apply square lookups to the board at a search marker."""
    before_last = SLOTS - 2
    flag = "UseMarkFilteringSet @SoloPreparedBoard"
    tail = label + "Tail"
    backtrack = " ".join((anchor, *(f"@Sq{i:02}" for i in range(before_last))))
    last_calls = " ".join(f"lookup {call}" for call in calls[-1])
    previous_calls = " ".join(f"lookup {call}" for call in (*calls[before_last], tail))
    cells = " ".join(
        " ".join((f"@Sq{i:02}'", *(f"lookup {call}" for call in calls[i])))
        for i in range(before_last)
    )
    queue_suffix = f" {queue}" if queue else ""
    tail_check = f" @Sq{SLOTS - 1:02}{queue_suffix}" if queue else ""
    # Split at the last two squares to respect HarfBuzz's 64-input limit.
    return [
        *named_lookup(tail, [
            f"    sub {backtrack} @Sq{before_last:02}' @Sq{SLOTS - 1:02}' {last_calls}{queue_suffix};",
        ], lookup_flag=flag, extension=False),
        *named_lookup(label, [
            f"    sub {anchor}' {cells} @Sq{before_last:02}' {previous_calls}{tail_check};",
        ], lookup_flag=flag, extension=False),
    ]


def _geometry_alias(name):
    return "soloGeometry" + name[0].upper() + name[1:]


def _shared_geometry(diagnostics_program, needed):
    """Declare callable aliases without reordering the ordinary feature roots."""
    result = []
    active_name = None
    remaining = set(needed)
    for line in diagnostics_program:
        fields = line.split()
        if fields[:1] == ["lookup"] and fields[1] in remaining and fields[-1] == "{":
            active_name = fields[1]
            result.append(line.replace(active_name, _geometry_alias(active_name), 1))
        elif active_name is not None:
            if fields == ["}", active_name + ";"]:
                result.append(line.replace(active_name, _geometry_alias(active_name), 1))
                remaining.remove(active_name)
                active_name = None
            else:
                result.append(line)
    if remaining:
        raise ValueError("Missing solo geometry: " + ", ".join(sorted(remaining)))
    return result


def _retain_flights():
    """Save each flight in a separate scan that can emit at most once."""
    for index, label in enumerate(RETAIN_FLIGHTS):
        row, file = divmod(index, 3)
        cells = [f"@Sq{rank * SIDE + column:02}" for rank in range(row, SIDE, 3)
                 for column in range(file, SIDE, 3)]
        scan_class = f"SoloFlightScan{index}"
        yield f"@{scan_class} = [{' '.join(('@SoloSearches', *cells))}];"
        saved = ' '.join(f"{cell}' lookup turnSaveFlight" for cell in cells)
        # At most one square in the king's neighborhood has this pair of
        # rank and file residues, so an insertion cannot shift a later flight.
        yield from named_lookup(label, [f"    sub {SEARCH}' {saved};"],
                                lookup_flag=f"UseMarkFilteringSet @{scan_class}", extension=False)


def _flight_pattern(king, scope, king_glyph, actions):
    """Match only the board prefix that reaches the king and its neighbors."""
    last = max(king, *actions)
    cells = []
    for square in scope:
        if square > last:
            break
        cell = king_glyph if square == king else f"@SoloFlightTile{square:02}"
        calls = " ".join(f"lookup {label}" for label in actions.get(square, ()))
        cells.append(f"{cell}'" + (f" {calls}" if calls else ""))
    return f"    sub {SEARCH}' {' '.join(cells)};"


def _sparse_flights(unsafe_calls):
    """Call the flight lookups at the active king's actual adjacent squares."""
    for square in range(SLOTS):
        # Keep ordinary and active states disjoint so contextual rules can
        # share one input class definition across the positions in a scope.
        tiles = [f"@SoloFlightTile{square:02} = ["]
        tiles.extend(name(state, square, piece) for state in ("tile", "flight", "unsafe") for piece in PIECES)
        tiles.extend((name("flightBlack", square, "."), "];"))
        yield " ".join(tiles)

    generation, safety = [], []
    for first_file in range(0, SIDE, 2):
        king_squares = [square for square in range(SLOTS) if square % SIDE in (first_file, first_file + 1)]
        board_scope = tuple(square for square in range(SLOTS)
                            if first_file - 1 <= square % SIDE <= first_file + 2)
        tag = f"{first_file:02}"
        scope = f"SoloFlightStrip{tag}"
        kings = f"SoloFlightKings{tag}"
        yield f"@{scope} = [{SEARCH} {' '.join(f'@Sq{square:02}' for square in board_scope)}];"
        yield f"@{kings} = {group(name('active', square, piece) for square in king_squares for piece in 'Kk')};"

        mark_rules, unsafe_rules = [], []
        for king in king_squares:
            adjacent = tuple(neighbors(king))
            for side, piece in (("White", "K"), ("Black", "k")):
                calls = dict.fromkeys(adjacent, (f"attackMake{side}Flight",))
                mark_rules.append(_flight_pattern(king, board_scope, name("active", king, piece), calls))
            checks = {square: unsafe_calls[square] for square in adjacent}
            unsafe_rules.append(_flight_pattern(king, board_scope, at(king, "Kk", ("active",)), checks))
        for phase, rules, dispatch in (("Mark", mark_rules, generation), ("Unsafe", unsafe_rules, safety)):
            label = f"soloFlight{phase}Strip{tag}"
            yield from named_lookup(label, rules, lookup_flag=f"UseMarkFilteringSet @{scope}", extension=False)
            dispatch.append(f"    sub {SEARCH}' lookup {label} @{kings};")

    flag = "UseMarkFilteringSet [@SoloSearches @AttackActiveWhite @AttackActiveBlack]"
    yield from named_lookup("soloPrepareFlights", generation, lookup_flag=flag, extension=False)
    yield from named_lookup("soloPrepareUnsafeFlights", safety, lookup_flag=flag, extension=False)


def definitions(diagnostics_program):
    """Build selection passes that share the normal chess safety rules."""
    unsafe = _per_attack_lane("attackMarkUnsafe", ("attackKnightDestinations",))
    geometry_scans = (
        ("soloPrepareClearFlights", SEARCH, [("attackResetCandidates",)] * SLOTS),
        ("soloPrepareCheckers", SEARCH,
         _per_attack_lane("attackMarkCheckers", ("attackKnightCheckers",))),
        ("soloPrepareBlockSquares", CHECK,
         _per_defense_axis("findBlockSquares", board_defense.mark_blocks())),
        ("soloPreparePins", group((SEARCH, CHECK)),
         _per_defense_axis("findPinnedDefenders", board_defense.mark_pins())),
        (RESTORE, "@SoloSearches", [("restoreAnalyzedBoard",)] * SLOTS),
    )
    needed = {call for _, _, calls_by_square in geometry_scans
              for calls in calls_by_square for call in calls}
    needed.update(call for calls in unsafe for call in calls)
    kings = []
    for color, other in (("White", "Black"), ("Black", "White")):
        queue = f"[@SAN{color}Queue @{color}Queue]"
        king = f"@Attack{color}King' lookup attackMakeActive{color}"
        kings.extend((f"    sub {SEARCH}' {king} @Attack{other}King {queue};",
                      f"    sub {SEARCH}' @Attack{other}King' {king} {queue};"))

    return [
        f"@SoloSearches = {group(SEARCHES)};",
        f"@SoloLiveSearches = {group(LIVE)};",
        "@SoloPreparedBoard = [@SoloSearches @Board];",
        "@SoloPrepareKings = [@SoloSearches @AttackWhiteKing @AttackBlackKing];",
        "@SoloPrepareChecking = [@SoloSearches @AttackCheckers];",
        *_shared_geometry(diagnostics_program, needed),
        *named_lookup("soloPrepareActiveKing", kings,
                      lookup_flag="UseMarkFilteringSet @SoloPrepareKings", extension=False),
        *_sparse_flights([tuple(map(_geometry_alias, calls)) for calls in unsafe]),
        *_retain_flights(),
        *named_lookup("soloPrepareClassify", [
            f"    sub {SEARCH}' @AttackCheckers @AttackCheckers by {DOUBLE};",
            f"    sub {SEARCH}' @AttackCheckers by {CHECK};",
        ], lookup_flag="UseMarkFilteringSet @SoloPrepareChecking", extension=False),
        *(line for label, anchor, calls in geometry_scans
          for line in scan(label, anchor, [tuple(map(_geometry_alias, square)) for square in calls])),
    ]
