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
VICTIM = "turnVictim"
CLEAR = ("tile", "block", "blockBlack", "reply", TARGET)


def states():
    return {**dict.fromkeys((ORIGIN, *PINS, DONE, *DONE_PINS), MOVERS), TARGET: TARGETS, VICTIM: MOVERS}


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
    from chess_turn_rank import development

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
                    rank = development(piece, origin, destination)
                    emit.append(f"    sub {before} by {after} {rank} {FROM[origin]} {head} {TO[destination]};")
    for label, substitutions in emitters.items():
        yield from named_lookup(label, substitutions, extension=False)
    yield from _capture_definitions()



def _center_distance(record):
    _, destination, _, _ = record
    rank, file = divmod(destination, SIDE)
    return abs(2 * rank - SIDE + 1) + abs(2 * file - SIDE + 1)


def _lane_moves(capture, target_state):
    by_line = defaultdict(list)
    targets = MOVERS if capture else "."
    for origin, destination, path, movers in sorted(_moves(capture), key=_center_distance):
        lane = line_between(origin, destination)
        conditions = {index: at(index, ".", CLEAR) for index in path}
        conditions[origin] = at(origin, movers, _source_states(origin, destination))
        conditions[destination] = at(destination, targets, (target_state,))
        by_line[lane].append(rule(conditions, origin, lookup=_emitter(origin, destination, capture), line=lane))
    return by_line


def _capture_definitions():
    from board_geom import LINES

    lanes = _lane_moves(True, VICTIM)
    for lane, rules in lanes.items():
        yield from named_lookup(f"turnCapture{lane or 'Knight'}", rules,
                                lookup_flag=f"UseMarkFilteringSet @Axis{lane}" if lane else "UseMarkFilteringSet @Board",
                                extension=False)
    yield from named_lookup("turnFindCapture", [
        f"    sub {at(origin, MOVERS, (ORIGIN, *PINS))}' "
        + " ".join(f"lookup turnCapture{lane or 'Knight'}" for lane in lanes if lane is None or origin in LINES[lane])
        + ";"
        for origin in range(SLOTS)
    ], extension=False)


def program():
    """Emit one move per marked source, testing more valuable victims first."""
    for label, symbols in (("Queen", "Qq"), ("Rook", "Rr"), ("Minor", "NBnb"), ("Pawn", "Pp")):
        yield from named_lookup(f"turnMark{label}Victims", [
            f"    sub {board_class((TARGET,), symbols)} by {board_class((VICTIM,), symbols)};",
        ], extension=False)
        yield from named_lookup(f"turnFind{label}Captures", [
            f"    sub {board_class((ORIGIN, *PINS), MOVERS)}' lookup turnFindCapture;",
        ], extension=False)
        yield from named_lookup(f"turnReset{label}Victims", [
            f"    sub {board_class((VICTIM,), symbols)} by {board_class((TARGET,), symbols)};",
        ], extension=False)

    for lane, rules in _lane_moves(False, TARGET).items():
        mark_filter = f"@Axis{lane}" if lane else "@Board"
        yield from named_lookup(f"turnQuiet{lane or 'Knight'}", rules,
                                lookup_flag=f"UseMarkFilteringSet {mark_filter}", extension=False)


def restore():
    """Clear the remaining source and target markers after move selection."""
    return named_lookup("turnRestoreGeometry", [
        f"    sub {board_class((state,), symbols)} by {board_class(('tile',), symbols)};"
        for state, symbols in states().items()
    ], extension=False)
