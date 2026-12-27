"""Geometry shared by the OpenType position diagnostics."""

from itertools import product

PIECES = ".PNBRQKpnbrqk"
SIDE = 8
SLOTS = SIDE * SIDE
ORTHOGONAL = ((-1, 0), (1, 0), (0, -1), (0, 1))
DIAGONAL = ((-1, -1), (1, 1), (-1, 1), (1, -1))
DIRECTIONS = ORTHOGONAL + DIAGONAL
KNIGHT = tuple((x, y) for x, y in product(range(-2, 3), repeat=2) if abs(x * y) == 2)


def make_lines():
    lines = {}
    for index in range(SLOTS):
        rank, file = divmod(index, SIDE)
        for key in (f"Rank{rank}", f"File{file}", f"Diag{7 + file - rank}", f"Anti{file + rank}"):
            lines.setdefault(key, []).append(index)
    return {key: slots for key, slots in lines.items() if len(slots) > 1}


LINES = make_lines()


def name(state, index, symbol):
    return f"{state}{index:02}.{'empty' if symbol == '.' else symbol}"


def at(index, symbols=PIECES, states=("tile",)):
    return group([name(state, index, symbol) for state in states for symbol in symbols])


def board_class(states, symbols):
    return group([name(state, index, symbol) for state in states for index in range(SLOTS) for symbol in symbols])


def group(names):
    keys = list(dict.fromkeys(names))
    assert keys
    return keys[0] if len(keys) == 1 else "[" + " ".join(keys) + "]"


def square(file, rank):
    if 0 <= file < SIDE and 0 <= rank < SIDE:
        return rank * SIDE + file
    return None


def shifted(index, df, dr):
    return square(index % SIDE + df, index // SIDE + dr)


def neighbors(index):
    for dx, dy in DIRECTIONS:
        neighbor = shifted(index, dx, dy)
        if neighbor is not None:
            yield neighbor


def axis_between(source, target):
    df = target % SIDE - source % SIDE
    dr = target // SIDE - source // SIDE
    if df == 0:
        return 0
    if dr == 0:
        return 1
    if df == dr:
        return 2
    if df == -dr:
        return 3
    return None


def line_between(source, target):
    rank, file = divmod(source, SIDE)
    axis = axis_between(source, target)
    return {
        0: f"File{file}", 1: f"Rank{rank}",
        2: f"Diag{7 + file - rank}", 3: f"Anti{file + rank}",
    }.get(axis)


def rays(destination):
    for dx, dy in DIRECTIONS:
        between = []
        for distance in range(1, SIDE):
            origin = shifted(destination, dx * distance, dy * distance)
            if origin is None:
                break
            yield origin, tuple(between), "BQ" if dx and dy else "RQ"
            between.append(origin)


def attacks(destination, attacker_is_white):
    def side(s):
        return s if attacker_is_white else s.lower()

    for origin, between, symbols in rays(destination):
        yield origin, between, side(symbols)
    for origin in neighbors(destination):
        yield origin, (), side("K")
    for dx, dy in KNIGHT:
        origin = shifted(destination, dx, dy)
        if origin is not None:
            yield origin, (), side("N")
    for dx in (-1, 1):
        origin = shifted(destination, dx, -1 if attacker_is_white else 1)
        if origin is not None:
            yield origin, (), side("P")


def rule(conditions, subject, lookup=None, replacement=None, line=None):
    assert (lookup is None) != (replacement is None)
    layout = []
    slots = range(min(conditions), max(conditions) + 1)
    if line is not None:
        slots = [i for i in LINES[line] if min(conditions) <= i <= max(conditions)]
    for index in slots:
        token = conditions.get(index, f"@Sq{index:02}")
        if index == subject:
            token += "'"
            if lookup is not None:
                token += f" lookup {lookup}"
        layout.append(token)
    result = "    sub " + " ".join(layout)
    if replacement is not None:
        result += f" by {replacement}"
    return result + ";"


def named_lookup(label, rules, lookup_flag="0", extension=True):
    prefix = f"  lookup {label}" + (" useExtension" if extension else "")
    return [prefix + " {", f"    lookupflag {lookup_flag};", *rules, f"  }} {label};"]


def single_lookup(label, before, after):
    return f"lookup {label} {{ sub {before} by {after}; }} {label};"
