"""Mark ordinary destinations for one selected non-king piece in GSUB."""

from board_geom import KNIGHT, LINES, SIDE, SLOTS, at, board_class, group, name, named_lookup, rule, shifted
from san_pins import AXIS_INDEX, axis


MOVERS = "PNBRQpnbrq"
TARGETS = "." + MOVERS
ORIGIN = "hintOrigin"
PINS = tuple(f"hintPin{i}" for i in range(4))
TRY = "hintTry"
REPLY = "hintTryReply"
LANDINGS = {
    "tile": TARGETS,
    "checker": MOVERS,
    "block": ".",
    "blockBlack": ".",
    "reply": TARGETS,
}


def states():
    return {ORIGIN: MOVERS, **dict.fromkeys(PINS, MOVERS), TRY: TARGETS, REPLY: TARGETS}


def _landing_names(indices, occupants):
    for index in indices:
        for state, symbols in LANDINGS.items():
            for piece in occupants:
                if piece in symbols:
                    yield name(state, index, piece)


def definitions():
    """Define geometry classes and the occupancy-preserving substitutions."""
    indices = range(SLOTS)
    empty = group([*_landing_names(indices, "."), *(
        name(state, index, ".") for state in (TRY, REPLY) for index in indices
    )])
    result = [f"@HintGeomClear = {empty};"]
    for side, victims, pawn, home, pawn_destinations in (
        ("White", "pnbrq", "P", range(SIDE, 2 * SIDE), range(SIDE, SLOTS)),
        ("Black", "PNBRQ", "p", range(SLOTS - 2 * SIDE, SLOTS - SIDE), range(SLOTS - SIDE)),
    ):
        pinned_file = (ORIGIN, PINS[0])
        home_class = group(name(state, i, pawn) for state in pinned_file for i in home)
        result += [
            f"@HintGeom{side}Land = {group(_landing_names(indices, '.' + victims))};",
            f"@HintGeom{side}Capture = {group(_landing_names(pawn_destinations, victims))};",
            f"@HintGeom{side}Quiet = {group(_landing_names(pawn_destinations, '.'))};",
            f"@HintGeom{side}Home = {home_class};",
        ]
        for direction, axis_index in AXIS_INDEX.items():
            pin_sources = (ORIGIN, PINS[axis_index])
            sliders = "RQ" if axis_index < 2 else "BQ"
            if side == "Black":
                sliders = sliders.lower()
            result.append(f"@HintGeom{side}{direction} = {board_class(pin_sources, sliders)};")
            if direction != "Rank":
                result.append(f"@HintGeom{side}Pawn{direction} = {board_class(pin_sources, pawn)};")
    result.append("lookup hintMarkGeometry {")
    for landing, symbols in LANDINGS.items():
        marked = TRY if landing == "tile" else REPLY
        result.append(f"    sub {board_class((landing,), symbols)} by {board_class((marked,), symbols)};")
    result.append("} hintMarkGeometry;")
    return result


def _lane_rules(direction, length):
    for side in ("White", "Black"):
        slider = f"@HintGeom{side}{direction}"
        land = f"@HintGeom{side}Land' lookup hintMarkGeometry"
        for distance in range(1, length):
            gap = "@HintGeomClear " * (distance - 1)
            yield f"    sub {slider} {gap}{land};"
            yield f"    sub {land} {gap}{slider};"

        # The board orders each file and diagonal by increasing rank.
        if direction == "Rank":
            continue
        pawn = f"@HintGeom{side}Pawn{direction}"
        if direction == "File":
            land = f"@HintGeom{side}Quiet' lookup hintMarkGeometry"
            home = f"@HintGeom{side}Home"
            forward = (pawn, land) if side == "White" else (land, pawn)
            double = (home, "@HintGeomClear", land) if side == "White" else (land, "@HintGeomClear", home)
            yield f"    sub {' '.join(forward)};"
            yield f"    sub {' '.join(double)};"
        else:
            land = f"@HintGeom{side}Capture' lookup hintMarkGeometry"
            capture = (pawn, land) if side == "White" else (land, pawn)
            yield f"    sub {' '.join(capture)};"


def _knight_rules():
    for source in range(SLOTS):
        for df, dr in KNIGHT:
            destination = shifted(source, df, dr)
            if destination is None:
                continue
            for knight, victims in (("N", "pnbrq"), ("n", "PNBRQ")):
                yield rule(
                    {source: at(source, knight, (ORIGIN,)),
                     destination: group(_landing_names((destination,), "." + victims))},
                    destination,
                    lookup="hintMarkGeometry",
                )


def program():
    """Mark ordinary movement and distinguish squares that can answer check."""
    for line, cells in LINES.items():
        yield from named_lookup(f"hintGeometry{line}", _lane_rules(axis(line), len(cells)),
                                lookup_flag=f"UseMarkFilteringSet @Axis{line}", extension=False)
    yield from named_lookup("hintGeometryKnight", _knight_rules(),
                            lookup_flag="UseMarkFilteringSet @Board")
