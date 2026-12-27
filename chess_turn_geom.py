"""Compile a capture-first shortlist of ordinary legal moves for the active side."""

from collections import defaultdict
from functools import lru_cache

from board_geom import (
    KNIGHT, SIDE, SLOTS, at, axis_between, board_class, line_between, name,
    named_lookup, rays, rule, shifted,
)


MOVERS = "PNBRQpnbrq"
TARGETS = "." + MOVERS
ORIGIN = "turnOrigin"
PINS = tuple(f"turnPin{axis}" for axis in range(4))
DONE = "turnDone"
DONE_PINS = tuple(f"turnDonePin{axis}" for axis in range(4))
TARGET = "turnTarget"
CLEAR = ("tile", "block", "blockBlack", "reply", TARGET)


def states():
    return {**dict.fromkeys((ORIGIN, *PINS, DONE, *DONE_PINS), MOVERS), TARGET: TARGETS}


def _pawn(source, destination, capture):
    first_rank, first_file = divmod(source, SIDE)
    rank, file = divmod(destination, SIDE)
    if rank in (0, SIDE - 1):
        return ""
    forward = rank - first_rank
    file_step = abs(file - first_file)
    if capture and file_step == abs(forward) == 1:
        return "P" if forward == 1 else "p"
    if not capture and file_step == 0:
        if forward == 1 or (forward == 2 and first_rank == 1):
            return "P"
        if forward == -1 or (forward == -2 and first_rank == SIDE - 2):
            return "p"
    return ""


@lru_cache(maxsize=2)
def _moves(capture):
    records = []
    for origin in range(SLOTS):
        for destination, path, sliders in rays(origin):
            movers = sliders + sliders.lower() + _pawn(origin, destination, capture)
            records.append((origin, destination, path, movers))
        for df, dr in KNIGHT:
            destination = shifted(origin, df, dr)
            if destination is not None:
                records.append((origin, destination, (), "Nn"))
    return records


def _source_states(origin, destination):
    axis = axis_between(origin, destination)
    return (ORIGIN,) if axis is None else (ORIGIN, PINS[axis])


def _emitter(origin, destination, capture):
    rank, file = divmod(destination, SIDE)
    first_rank, first_file = divmod(origin, SIDE)
    kind = "Take" if capture else "Quiet"
    return f"turnEmit{kind}{file - first_file + SIDE:02}{rank - first_rank + SIDE:02}"


def definitions():
    """Share a substitution for moves with the same displacement."""
    from chess_turn_display import FROM, HEADS, TO

    selected_states = dict(zip((ORIGIN, *PINS), (DONE, *DONE_PINS)))
    emitters = defaultdict(list)
    for capture in (False, True):
        for origin, destination, _, movers in _moves(capture):
            emit = emitters[_emitter(origin, destination, capture)]
            for state in _source_states(origin, destination):
                for piece in movers:
                    before = name(state, origin, piece)
                    after = name(selected_states[state], origin, piece)
                    head = HEADS[piece.upper(), capture]
                    emit.append(f"    sub {before} by {after} {FROM[origin]} {head} {TO[destination]};")
    for label, substitutions in emitters.items():
        yield from named_lookup(label, substitutions, extension=False)


def _center_distance(record):
    _, destination, _, _ = record
    rank, file = divmod(destination, SIDE)
    return abs(2 * rank - SIDE + 1) + abs(2 * file - SIDE + 1)


def program():
    """Emit at most one move per marked source and preserve every occupant."""
    # The caller marks possible targets for this side. In check, only the
    # checking piece and interposition squares can be marked.
    for capture in (True, False):
        pass_name = "Take" if capture else "Quiet"
        by_line = defaultdict(list)
        for origin, destination, path, movers in sorted(_moves(capture), key=_center_distance):
            lane = line_between(origin, destination)
            conditions = {index: at(index, ".", CLEAR) for index in path}
            conditions[origin] = at(origin, movers, _source_states(origin, destination))
            conditions[destination] = at(destination, MOVERS if capture else ".", (TARGET,))
            by_line[lane].append(rule(conditions, origin, lookup=_emitter(origin, destination, capture), line=lane))
        for lane, rules in by_line.items():
            mark_filter = f"@Axis{lane}" if lane else "@Board"
            yield from named_lookup(f"turn{pass_name}{lane or 'Knight'}", rules,
                                    lookup_flag=f"UseMarkFilteringSet {mark_filter}", extension=False)


def restore():
    """Clear the remaining source and target markers after move selection."""
    return named_lookup("turnRestoreGeometry", [
        f"    sub {board_class((state,), symbols)} by {board_class(('tile',), symbols)};"
        for state, symbols in states().items()
    ], extension=False)
