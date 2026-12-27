"""Find the minimum legal SAN qualifier for a displayed shortlist move."""

from board_geom import (
    KNIGHT, LINES, SIDE, SLOTS, at, axis_between, board_class, group, name,
    named_lookup, shifted, single_lookup,
)
import chess_turn_display as display
import chess_turn_geom as geometry


PIECES = "NBRQ"
FILES = "abcdefgh"
FORMS = ("None", "File", "Rank", "Square", "Pawn", "ExplicitPawn")
KINDS = (*PIECES, "BCapture")
ACTIVE = {form: tuple(f"turnSanFrom{form}{i:02}" for i in range(SLOTS)) for form in FORMS}
PROBE = {kind: tuple(f"turnSanTo{kind}{i:02}" for i in range(SLOTS)) for kind in KINDS}
TARGETS = {kind: tuple(f"turnSanTarget{kind}{i:02}" for i in range(SLOTS)) for kind in KINDS}
RIVALS = tuple(f"turnSanRival{i:02}" for i in range(SLOTS))
COLLISION = "turnSanBishopPawnCollision"
HIDDEN_STATES = ("tile", "pin0", "pin1", "pin2", "pin3")
USED_STATES = (geometry.DONE, *geometry.DONE_PINS)
ELIGIBLE_STATES = (geometry.ORIGIN, *geometry.PINS, *USED_STATES)


def states():
    return {}


def glyphs():
    """Only nonprinting mark glyphs are needed for the probes."""
    for glyphs in (*ACTIVE.values(), *PROBE.values(), *TARGETS.values(), RIVALS, (COLLISION,)):
        yield from ((glyph, None, 0) for glyph in glyphs)


def _class(label, glyphs):
    return f"@{label} = {group(glyphs)};"


def _source_states(axis):
    ready = (geometry.ORIGIN, geometry.DONE)
    return ready if axis is None else (*ready, geometry.PINS[axis], geometry.DONE_PINS[axis])


def _board_declarations():
    lines = [
        *(_class(f"TurnSanFrom{form}", ACTIVE[form]) for form in FORMS),
        _class("TurnSanActive", [glyph for form in FORMS for glyph in ACTIVE[form]]),
        _class("TurnSanProbes", [glyph for kind in KINDS for glyph in PROBE[kind]]),
        _class("TurnSanAttachments", [glyph for kind in KINDS for glyph in TARGETS[kind]]),
        _class("TurnSanRivals", RIVALS),
        _class("TurnSanKnightTargets", TARGETS["N"]),
        "@TurnSanMarks = [@TurnSanActive @TurnSanProbes @TurnSanAttachments @TurnSanRivals " + COLLISION + "];",
        "@TurnSanRecords = [@TurnMoveMarks @TurnSanActive @TurnSanProbes];",
        "@TurnSanBoardAndFrom = [@Board @TurnSanActive];",
        "@TurnSanKnightGrid = [@Board @TurnSanKnightTargets];",
        "@TurnSanAroundRivals = [@TurnSanRivals @TurnSanActive];",
        f"@TurnSanAroundCollision = [{COLLISION} @TurnSanActive];",
        f"@TurnSanUsed = {board_class(USED_STATES, geometry.MOVERS)};",
        f"@TurnSanHidden = {board_class(HIDDEN_STATES, geometry.MOVERS)};",
        f"@TurnSanEligible = {board_class(ELIGIBLE_STATES, PIECES + PIECES.lower())};",
        f"@TurnSanDestination = {board_class((geometry.TARGET,), geometry.TARGETS)};",
        f"@TurnSanClearPath = {board_class(geometry.CLEAR, '.')};",
        _class("TurnSanPieceHeads", [display.HEADS[piece, take] for piece in PIECES for take in (False, True)]),
        _class("TurnSanBFile", [display.FROM[i] for i in range(1, SLOTS, SIDE)]),
        single_lookup("turnSanHidePiece", "@TurnSanUsed", "@TurnSanHidden"),
        single_lookup("turnSanRestorePiece", "@TurnSanHidden", "@TurnSanUsed"),
        single_lookup("turnSanStartFrom", "@TurnMoveFromCodes", "@TurnSanFromNone"),
        single_lookup("turnSanStartPawn", "@TurnMoveFromCodes", "@TurnSanFromPawn"),
        single_lookup("turnSanAnyRival", "@TurnSanFromNone", "@TurnSanFromFile"),
        single_lookup("turnSanPawnRival", "@TurnSanFromPawn", "@TurnSanFromExplicitPawn"),
    ]
    for kind in KINDS:
        lines.append(single_lookup(f"turnSanStartTarget{kind}", "@TurnMoveToCodes", group(PROBE[kind])))
    return lines


def _target_lookups():
    for kind in KINDS:
        yield from named_lookup(f"turnSanAttach{kind}", [
            f"    sub {glyph} by {glyph} {TARGETS[kind][i]};"
            for i in range(SLOTS) for piece in geometry.TARGETS
            for glyph in (name(geometry.TARGET, i, piece),)
        ], extension=False)
    dispatch = []
    for i in range(SLOTS):
        scope = f"TurnSanTargetScope{i:02}"
        target = at(i, geometry.TARGETS, (geometry.TARGET,))
        label = f"turnSanFindTarget{i:02}"
        yield _class(scope, [f"@Sq{i:02}", *(PROBE[kind][i] for kind in KINDS)])
        yield from named_lookup(label, [
            text
            for kind in KINDS
            for text in (
                f"    sub {target}' lookup turnSanAttach{kind} {PROBE[kind][i]};",
                f"    sub {PROBE[kind][i]} {target}' lookup turnSanAttach{kind};",
            )
        ], lookup_flag=f"UseMarkFilteringSet @{scope}", extension=False)
        dispatch.append(f"    sub {target}' lookup {label};")
    yield from named_lookup("turnSanFindTarget", dispatch, extension=False)


def _lane_kind(lane):
    return lane.rstrip("0123456789")


def _lane_rules(kind, length):
    for piece in ("BQ" if kind in ("Diag", "Anti") else "RQ"):
        source = f"@TurnSan{kind}{piece}' lookup turnSanRecordRival"
        target = f"@TurnSanDestination @TurnSanTarget{piece}"
        for gap in range(length - 1):
            path = "@TurnSanClearPath " * gap
            yield f"    sub {source} {path}{target};"
            yield f"    sub {target} {path}{source};"


def _knight_rules():
    for origin in range(SLOTS):
        source = at(origin, "Nn", _source_states(None))
        for df, dr in KNIGHT:
            destination = shifted(origin, df, dr)
            if destination is None:
                continue
            context = []
            for i in range(min(origin, destination), max(origin, destination) + 1):
                if i == origin:
                    context.append(source + "' lookup turnSanRecordRival")
                elif i == destination:
                    context.extend((at(i, geometry.TARGETS, (geometry.TARGET,)), TARGETS["N"][i]))
                else:
                    context.append(f"@Sq{i:02}")
            yield f"    sub {' '.join(context)};"


def _pawn_collision_rules(lane):
    for origin in range(1, SLOTS, SIDE):
        for dr, piece in ((1, "P"), (-1, "p")):
            for df in (-1, 1):
                destination = shifted(origin, df, dr)
                if destination is None or destination // SIDE in (0, SIDE - 1):
                    continue
                if origin not in lane or destination not in lane:
                    continue
                axis = axis_between(origin, destination)
                source = at(origin, piece, _source_states(axis)) + "' lookup turnSanRecordCollision"
                target = at(destination, geometry.MOVERS, (geometry.TARGET,)) + " " + TARGETS["BCapture"][destination]
                fields = (source, target) if origin < destination else (target, source)
                yield f"    sub {' '.join(fields)};"


def _rival_lookups():
    yield _class("TurnSanTargetB", [*TARGETS["B"], *TARGETS["BCapture"]])
    for piece in "RQ":
        for kind, axis in (("File", 0), ("Rank", 1)):
            yield f"@TurnSan{kind}{piece} = {board_class(_source_states(axis), piece + piece.lower())};"
    for piece in "BQ":
        for kind, axis in (("Diag", 2), ("Anti", 3)):
            yield f"@TurnSan{kind}{piece} = {board_class(_source_states(axis), piece + piece.lower())};"
    yield _class("TurnSanTargetR", TARGETS["R"])
    yield _class("TurnSanTargetQ", TARGETS["Q"])
    yield from named_lookup("turnSanRecordRival", [
        f"    sub {origin} by {origin} {RIVALS[i]};"
        for state in ELIGIBLE_STATES for i in range(SLOTS) for piece in PIECES + PIECES.lower()
        for origin in (name(state, i, piece),)
    ], extension=False)
    yield from named_lookup("turnSanRecordCollision", [
        f"    sub {origin} by {origin} {COLLISION};"
        for state in ELIGIBLE_STATES for i in range(1, SLOTS, SIDE) for piece in "Pp"
        for origin in (name(state, i, piece),)
    ], extension=False)
    dispatch = [[] for _ in range(SLOTS)]
    for lane, squares in LINES.items():
        kind = _lane_kind(lane)
        label = f"turnSanFindRivals{lane}"
        flag = f"TurnSanLane{lane}"
        yield _class(flag, [f"@Axis{lane}", *(TARGETS[piece][i] for piece in KINDS for i in squares)])
        yield from named_lookup(label, [
            *_lane_rules(kind, len(squares)),
            *(_pawn_collision_rules(squares) if kind in ("Diag", "Anti") else ()),
        ], lookup_flag=f"UseMarkFilteringSet @{flag}", extension=False)
        for i in squares:
            dispatch[i].append(f"lookup {label}")
    yield from named_lookup("turnSanFindRivalKnights", _knight_rules(),
                            lookup_flag="UseMarkFilteringSet @TurnSanKnightGrid")
    yield from named_lookup("turnSanFindRivals", [
        f"    sub {at(i, PIECES + PIECES.lower() + 'Pp', ELIGIBLE_STATES)}' {' '.join(lanes)} lookup turnSanFindRivalKnights;"
        for i, lanes in enumerate(dispatch)
    ], extension=False)


def _qualifier_lookups():
    for kind, old, new, axis_coord in (("File", "File", "Rank", lambda i: i % SIDE),
                                       ("Rank", "Rank", "Square", lambda i: i // SIDE)):
        dispatch = []
        for coordinate in range(SIDE):
            squares = [i for i in range(SLOTS) if axis_coord(i) == coordinate]
            source = group(ACTIVE[old][i] for i in squares)
            target = group(ACTIVE[new][i] for i in squares)
            rivals = f"TurnSan{kind}Rivals{coordinate}"
            scope = f"TurnSan{kind}Scope{coordinate}"
            label = f"turnSanSame{kind}{coordinate}"
            yield _class(rivals, [RIVALS[i] for i in squares])
            yield _class(scope, [f"@{rivals}", "@TurnSanActive"])
            yield from named_lookup(label, [
                f"    sub {source}' @{rivals} by {target};",
                f"    sub @{rivals} {source}' by {target};",
            ], lookup_flag=f"UseMarkFilteringSet @{scope}", extension=False)
            dispatch.append(f"    sub {source}' lookup {label};")
        yield from named_lookup(f"turnSanSame{kind}", dispatch, extension=False)

    result = []
    for index, file in enumerate(FILES):
        rank = str(index + 1)
        for qualifier in (file, rank, *(file + str(r + 1) for r in range(SIDE))):
            label = "turnSanInsert" + qualifier.upper()
            yield from named_lookup(label, [
                f"    sub {head} by {head} {display.QUALIFIERS[qualifier]};"
                for piece in PIECES for capture in (True, False) for head in (display.HEADS[piece, capture],)
            ], extension=False)
    for index in range(SLOTS):
        rank, file = divmod(index, SIDE)
        for kind, qualifier in (("File", FILES[file]), ("Rank", str(rank + 1)),
                                ("Square", FILES[file] + str(rank + 1))):
            result.append(f"    sub {ACTIVE[kind][index]} @TurnSanPieceHeads' lookup turnSanInsert{qualifier.upper()};")
    # The final pawn rewrite uses the same nested dispatch as qualifiers.
    result.append(f"    sub @TurnSanFromExplicitPawn {display.HEADS['P', True]}' lookup turnSanExplicitPawn;")
    yield single_lookup("turnSanExplicitPawn", display.HEADS["P", True], display.EXPLICIT_PAWN_CAPTURE)
    yield from named_lookup("turnSanWriteQualifier", result,
                            lookup_flag="UseMarkFilteringSet @TurnSanRecords", extension=False)


def definitions():
    return [*_board_declarations(), *_target_lookups(), *_rival_lookups(), *_qualifier_lookups()]


def program():
    """Probe and restore one numbered record at a time."""
    result = []
    for i, ordinal in enumerate(display.PROBE_ORDINALS):
        def stage(label, rules, flag="0"):
            return named_lookup(f"turnSan{label}{i:02}", rules, lookup_flag=flag, extension=False)

        activate = [f"    ignore sub {ordinal} @TurnSanBFile' {display.HEADS['P', True]}' "
                    "@TurnMoveToCodes' @TurnMovePromotionBase;"]
        for piece in PIECES:
            for capture in (False, True):
                kind = "BCapture" if piece == "B" and capture else piece
                head = display.HEADS[piece, capture]
                activate.append(f"    sub {ordinal} @TurnMoveFromCodes' lookup turnSanStartFrom {head}' "
                                f"@TurnMoveToCodes' lookup turnSanStartTarget{kind};")
        activate.append(f"    sub {ordinal} @TurnSanBFile' lookup turnSanStartPawn {display.HEADS['P', True]}' "
                        "@TurnMoveToCodes' lookup turnSanStartTargetB;")
        result += stage("Activate", activate, "UseMarkFilteringSet @TurnSanRecords")
        result += stage("Hide", ["    sub @TurnSanUsed' lookup turnSanHidePiece @TurnSanActive;"],
                        "UseMarkFilteringSet @TurnSanBoardAndFrom")
        result += stage("Target", ["    sub @TurnSanDestination' lookup turnSanFindTarget;"])
        result += stage("Rivals", ["    sub @TurnSanEligible' lookup turnSanFindRivals;",
                                   f"    sub {board_class(ELIGIBLE_STATES, 'Pp')}' lookup turnSanFindRivals;"])
        result += stage("Any", [
            "    sub @TurnSanFromNone' lookup turnSanAnyRival @TurnSanRivals;",
            "    sub @TurnSanRivals @TurnSanFromNone' lookup turnSanAnyRival;",
            "    sub @TurnSanFromPawn' lookup turnSanPawnRival @TurnSanRivals;",
            "    sub @TurnSanRivals @TurnSanFromPawn' lookup turnSanPawnRival;",
        ], "UseMarkFilteringSet @TurnSanAroundRivals")
        result += stage("File", ["    sub @TurnSanFromFile' lookup turnSanSameFile;"])
        result += stage("Rank", ["    sub @TurnSanFromRank' lookup turnSanSameRank;"])
        result += stage("BishopCollision", [
            f"    sub @TurnSanFromNone' lookup turnSanAnyRival {COLLISION};",
            f"    sub {COLLISION} @TurnSanFromNone' lookup turnSanAnyRival;",
        ], "UseMarkFilteringSet @TurnSanAroundCollision")
        result += stage("Write", ["    sub @TurnMoveHeadCodes' lookup turnSanWriteQualifier;"])
        result += stage("Unhide", ["    sub @TurnSanHidden' lookup turnSanRestorePiece @TurnSanActive;"],
                        "UseMarkFilteringSet @TurnSanBoardAndFrom")
        result += stage("Reset", [
            *(f"    sub @TurnSanFrom{form} by @TurnMoveFromCodes;" for form in FORMS),
            *(f"    sub {group(PROBE[kind])} by @TurnMoveToCodes;" for kind in KINDS),
        ])
        result += stage("Clear", [f"    sub [@TurnSanAttachments @TurnSanRivals {COLLISION}] by NULL;"])
    return result
