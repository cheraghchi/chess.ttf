# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Rank legal replies on the prepared OpenType board."""

from collections import defaultdict

from board_geom import (
    KNIGHT, LINES, SIDE, SLOTS, at, axis_between, board_class, group,
    line_between, name, named_lookup, neighbors, rays, rule, shifted, single_lookup,
)
import chess_solo_castle as castle
import chess_solo_prepare as prepare
import chess_turn as turn
import chess_turn_display as display
import chess_turn_rank as rank
import chess_turn_threat as threat

ORIGINS = tuple(f"soloWinnerFrom{i:02}" for i in range(SLOTS))
DESTINATIONS = tuple(f"soloWinnerTo{i:02}" for i in range(SLOTS))
HEADS = tuple(f"soloWinner{head.removeprefix('turnMove')}" for head in display.HEADS.values())
ALL_HEADS = (*HEADS, *castle.WINNER_HEADS.values())
RAW_HEADS = group((*display.HEADS.values(), *(display.CASTLE_HEADS[wing] for wing in castle.WINNER_HEADS)))
PROMOTION_SQUARES = (*range(SIDE), *range(SLOTS - SIDE, SLOTS))
PROMO = {i: f"soloPromoTo{i:02}" for i in PROMOTION_SQUARES}
WINNER_PROMO = {i: f"soloWinnerPromoTo{i:02}" for i in PROMOTION_SQUARES}
PENDING = rank.POSITION[0]
SCORES = rank.BUCKETS[:-1]
CANDIDATE_LIMIT = 4
VALUES = {piece: value for value, symbols in rank.PIECE_VALUES for piece in symbols}
TARGET_STATES = (*threat.SAFE.values(), *threat.RISKY.values())
PATH_STATES = ("tile", "block", "blockBlack", *TARGET_STATES)
KING_GROUPS = tuple(
    tuple(i for i in range(SLOTS) if (i // SIDE) % 3 == rank and (i % SIDE) % 3 == file)
    for rank in range(3) for file in range(3)
)
FLIGHT_GROUP = {square: i for i, squares in enumerate(KING_GROUPS) for square in squares}
JUMP_SCOPES = tuple(
    tuple(sorted(set(squares) | {
        target for source in squares for df, dr in KNIGHT
        for target in (shifted(source, df, dr),) if target is not None
    }))
    for squares in KING_GROUPS
)

CANDIDATE_LOOKUPS = (
    "soloMarkOrdinaryTargets", "soloMarkCheckTargets", "soloClassifyTargets",
    "soloFindCandidates",
)
WINNER_LOOKUPS = ("soloPickCandidate", "soloKeepWinner")


def glyph_names():
    return (*ORIGINS, *DESTINATIONS, *ALL_HEADS, *PROMO.values(), *WINNER_PROMO.values())


def _lookup(label, rules, flag="0"):
    return named_lookup(label, rules, lookup_flag=flag, extension=False)


def _pawn_step(piece, origin, target, capture):
    direction = 1 if piece == "P" else -1
    df = target % SIDE - origin % SIDE
    dr = target // SIDE - origin // SIDE
    if capture:
        return abs(df) == 1 and dr == direction
    home = 1 if piece == "P" else 6
    return df == 0 and (dr == direction or (dr == 2 * direction and origin // SIDE == home))


def _moves(capture):
    for source in range(SLOTS):
        for target, between, sliders in rays(source):
            pawns = "".join(p for p in "Pp" if _pawn_step(p, source, target, capture))
            yield source, target, between, sliders + sliders.lower() + pawns
        for df, dr in KNIGHT:
            target = shifted(source, df, dr)
            if target is not None:
                yield source, target, (), "Nn"


def _emit(emitters, source, target, pieces, capture, states):
    df = target % SIDE - source % SIDE
    dr = target // SIDE - source // SIDE
    kind = "Take" if capture else "Step"
    lookup = f"soloEmit{kind}{df + SIDE:02}{dr + SIDE:02}"
    for piece in pieces:
        end = PROMO.get(target, display.TO[target]) if piece.upper() == "P" else display.TO[target]
        head = display.HEADS[piece.upper(), capture]
        for state in states:
            current = name(state, source, piece)
            emitters[lookup][current] = f"    sub {current} by {current} {PENDING} {display.FROM[source]} {head} {end};"
    return lookup


def _priority(piece, source, target, captured, attacked):
    promotes = piece.upper() == "P" and target in PROMO
    gain = captured + (VALUES["Q"] - 1 if promotes else 0)
    if attacked:
        gain -= VALUES["Q" if promotes else piece]
    development = rank.POSITION.index(rank.development(piece, source, target))
    if piece.upper() == "K" and not captured:
        return 2
    return SCORES.index(rank._bucket(gain, development))


def _center_distance(target):
    return abs(2 * (target % SIDE) - 7) + abs(2 * (target // SIDE) - 7)


def _jump_rule(conditions, source, target, lookup):
    scope = JUMP_SCOPES[FLIGHT_GROUP[source]]
    visible = [square for square in scope if min(source, target) <= square <= max(source, target)]
    pattern = [conditions.get(square, f"@Sq{square:02}") for square in visible]
    pattern[visible.index(source)] += f"' lookup {lookup}"
    return f"    sub {' '.join(pattern)};"


def _ordinary_rules(emitters):
    lanes = defaultdict(list)
    for capture in (False, True):
        victims = rank.PIECE_VALUES if capture else ((0, "."),)
        for source, target, path, pieces in _moves(capture):
            axis = axis_between(source, target)
            lane = line_between(source, target)
            states = ("tile", f"pin{axis}") if axis is not None else ("tile",)
            for white in (True, False):
                movers = [p for p in pieces if p.isupper() == white]
                emit = _emit(emitters, source, target, movers, capture, states)
                by_score = defaultdict(list)
                for value, symbols in victims:
                    occupants = symbols.lower() if white else symbols.upper()
                    for attacked, flags in ((False, threat.SAFE), (True, threat.RISKY)):
                        for piece in movers:
                            amount = _priority(piece, source, target, value, attacked)
                            by_score[amount, occupants, flags[white]].append(piece)
                targets = defaultdict(list)
                for (amount, occupants, state), movers_at_score in by_score.items():
                    targets[amount, tuple(movers_at_score)].extend(name(state, target, piece) for piece in occupants)
                for (amount, movers_at_score), destinations in targets.items():
                    conditions = {square: f"@SoloPathEmpty{square:02}" for square in path}
                    conditions[source] = at(source, movers_at_score, states)
                    conditions[target] = group(destinations)
                    lookup = f"{emit} lookup soloScore{amount:02}"
                    order = (source, -amount, _center_distance(target), emit)
                    if lane is None:
                        jump = f"Jump{FLIGHT_GROUP[source]}"
                        lanes[jump].append((*order, _jump_rule(conditions, source, target, lookup)))
                    else:
                        lanes[lane].append((*order, rule(conditions, source, lookup=lookup, line=lane)))
    return lanes


def _king_rules(emitters):
    for source in range(SLOTS):
        for target in neighbors(source):
            for value, symbols in ((0, "."), *rank.PIECE_VALUES):
                capture = bool(value)
                emit = _emit(emitters, source, target, "Kk", capture, ("active",))
                amount = _priority("K", source, target, value, False)
                field = turn.KING_CAPTURE[target] if capture else turn.KING_QUIET[target]
                untagged = ("tile", "checker") if capture else ("tile",)
                placements = [name(state, target, piece) for state in untagged for piece in symbols]
                for white, occupants in ((True, symbols.lower()), (False, symbols.upper())):
                    for state in (threat.SAFE[white], threat.RISKY[white]):
                        placements.extend(name(state, target, piece) for piece in occupants)
                # The retained marker already certifies the victim's color and king safety.
                conditions = {source: at(source, "Kk", ("active",)), target: f"{group(placements)} {field}"}
                statement = rule(conditions, source, lookup=f"{emit} lookup soloScore{amount:02}")
                yield FLIGHT_GROUP[target], (source, -amount, _center_distance(target), emit, statement)


def _merge_emitters(emitters):
    """Share a lookup when its source glyphs have the same or disjoint mappings."""
    combined, aliases = {}, {}
    for label, mappings in sorted(emitters.items(), key=lambda entry: (-len(entry[1]), entry[0])):
        for shared, existing in combined.items():
            if all(glyph not in existing or existing[glyph] == rule for glyph, rule in mappings.items()):
                existing.update(mappings)
                aliases[label] = shared
                break
        else:
            combined[label] = dict(mappings)
            aliases[label] = label
    return combined, aliases


def _ordered_rules(records, aliases):
    # Each rule is anchored to its indexed origin. Preserve its move priority
    # within that origin while keeping disjoint origin classes close together.
    for _, _, _, emit, statement in sorted(records, key=lambda row: row[:3]):
        yield statement.replace(f"lookup {emit} ", f"lookup {aliases[emit]} ", 1)


def _origin_dispatch(square):
    lanes = {
        axis_between(squares[0], squares[-1]): f"soloCandidates{lane}"
        for lane, squares in LINES.items() if square in squares
    }
    piece_axes = {"P": (0, 2, 3), "B": (2, 3), "R": (0, 1), "Q": (0, 1, 2, 3)}
    ordinary = defaultdict(list)
    ordinary[(f"soloCandidatesJump{FLIGHT_GROUP[square]}",)].append(("tile", "N"))
    for piece, axes in piece_axes.items():
        available = tuple(axis for axis in lanes if axis in axes)
        if available:
            ordinary[tuple(lanes[axis] for axis in available)].append(("tile", piece))
        for axis in available:
            ordinary[(lanes[axis],)].append((f"pin{axis}", piece))
    kings = " ".join(f"lookup soloCandidatesKing{FLIGHT_GROUP[target]}" for target in neighbors(square))
    search = group((prepare.SEARCH, prepare.CHECK))
    score = "@SoloCandidateScores"
    filled = " ".join([score] * CANDIDATE_LIMIT)
    yield f"    sub @SoloLiveSearches' lookup soloCloseCollection {filled};"
    for before in range(CANDIDATE_LIMIT):
        left = f" {score}" * before
        right = f" {score}" * (CANDIDATE_LIMIT - before)
        yield f"    sub @SoloLiveSearches' lookup soloCloseCollection{left} @Sq{square:02}{right};"
    for before in range(CANDIDATE_LIMIT):
        prefix = f" {score}'" * before
        king = at(square, "Kk", ("active",))
        yield f"    sub @SoloLiveSearches'{prefix} {king}' {kings};"
        for calls, pieces in ordinary.items():
            source = group(name(state, square, symbol) for state, piece in pieces
                           for symbol in (piece, piece.lower()))
            actions = " ".join(f"lookup {label}" for label in calls)
            yield f"    sub {search}'{prefix} {source}' {actions};"


def _candidate_definitions():
    emitters = defaultdict(dict)
    lanes = _ordinary_rules(emitters)
    kings = defaultdict(list)
    for index, entry in _king_rules(emitters):
        kings[index].append(entry)
    result = []
    for i, bucket in enumerate(SCORES):
        result += [
            single_lookup(f"soloAssignScore{i:02}", PENDING, bucket),
            *_lookup(f"soloScore{i:02}", [f"    sub @Board' {PENDING}' lookup soloAssignScore{i:02};"],
                     f"UseMarkFilteringSet [@Board {PENDING}]"),
        ]
    combined, aliases = _merge_emitters(emitters)
    for label, records in combined.items():
        result += _lookup(label, sorted(records.values()))
    for lane, records in lanes.items():
        if lane.startswith("Jump"):
            domain = group(f"@Sq{i:02}" for i in JUMP_SCOPES[int(lane[-1])])
        else:
            domain = f"@Axis{lane}"
        result += named_lookup(f"soloCandidates{lane}", _ordered_rules(records, aliases),
                               lookup_flag=f"UseMarkFilteringSet {domain}")
    # Each group sees at most one legal flight within the king's neighborhood.
    # Other flight markers must remain invisible between the origin and target.
    for index, squares in enumerate(KING_GROUPS):
        markers = group(("@Board", *(turn.KING_CAPTURE[i] for i in squares), *(turn.KING_QUIET[i] for i in squares)))
        result += named_lookup(f"soloCandidatesKing{index}", _ordered_rules(kings[index], aliases),
                               lookup_flag=f"UseMarkFilteringSet {markers}")
    result.append(single_lookup("soloCloseCollection", "@SoloLiveSearches", prepare.DONE))
    dispatch = []
    # Search central pieces first. A source contributes at most eight records,
    # so stopping after the cutoff keeps the full match within 64 glyphs.
    for square in sorted(range(SLOTS), key=_center_distance):
        local = f"soloCandidatesAt{square:02}"
        # Re-match the origin independently. Emitting records at one square
        # may change native shapers' input indices for a subsequent square.
        result += _lookup(local, _origin_dispatch(square),
                          f"UseMarkFilteringSet [@SoloSearches @SoloCandidateScores @Sq{square:02}]")
        dispatch.append(f"lookup {local}")
    result += _lookup("soloFindCandidates", [f"    sub @SoloSearches' {' '.join(dispatch)};"])
    return result


def _target_definitions(diagnostics_program):
    result = []
    for white, side in ((True, "White"), (False, "Black")):
        occupants = threat.occupants(white)
        targets = board_class(("tile",), occupants)
        safe = board_class((threat.SAFE[white],), occupants)
        checked_tiles = [name("checker", i, p) for i in range(SLOTS) for p in occupants[1:]]
        blocks = [name("block" if white else "blockBlack", i, ".") for i in range(SLOTS)]
        checked_safe = [name(threat.SAFE[white], i, p) for i in range(SLOTS) for p in occupants[1:]]
        checked_safe.extend(name(threat.SAFE[white], i, ".") for i in range(SLOTS))
        result += [
            single_lookup(f"soloTagTarget{side}", targets, safe),
            single_lookup(f"soloTagDefense{side}", group(checked_tiles + blocks), group(checked_safe)),
            *prepare.scan(f"soloOrdinaryTargets{side}", prepare.SEARCH, [(f"soloTagTarget{side}",)] * SLOTS,
                          queue=f"@SAN{side}Queue"),
            *prepare.scan(f"soloCheckTargets{side}", prepare.CHECK, [(f"soloTagDefense{side}",)] * SLOTS,
                          queue=f"@SAN{side}Queue"),
        ]
    result += [
        *_lookup("soloMarkOrdinaryTargets", [
            f"    sub {prepare.SEARCH}' lookup soloOrdinaryTargetsWhite lookup soloOrdinaryTargetsBlack;",
        ]),
        *_lookup("soloMarkCheckTargets", [
            f"    sub {prepare.CHECK}' lookup soloCheckTargetsWhite lookup soloCheckTargetsBlack;",
        ]),
    ]
    danger = [tuple([f"turnThreat{lane}" for lane in LINES if i in LINES[lane]] + ["turnThreatKnights"])
              for i in range(SLOTS)]
    result += prepare._shared_geometry(diagnostics_program, {call for calls in danger for call in calls})
    result += prepare.scan("soloClassifyTargets", group((prepare.SEARCH, prepare.CHECK)),
                           [tuple(map(prepare._geometry_alias, calls)) for calls in danger])
    result += _lookup("soloRestoreTargetTile", [
        f"    sub {board_class((state,), threat.occupants(white))} by {board_class(('tile',), threat.occupants(white))};"
        for state_map in (threat.SAFE, threat.RISKY) for white, state in state_map.items()
    ])
    result += prepare.scan("soloRestoreTargets", "@SoloSearches", [("soloRestoreTargetTile",)] * SLOTS)
    return result


def definitions(diagnostics_program):
    records = group((*SCORES, PENDING, rank.PICKED, *display.FROM,
                     *display.HEADS.values(), *display.CASTLE_HEADS.values(), *display.TO, *PROMO.values(),
                     *turn.KING_SOURCE, *turn.KING_CAPTURE, *turn.KING_QUIET))
    winners = group((*ORIGINS, *ALL_HEADS, *DESTINATIONS, *WINNER_PROMO.values()))
    picks = " ".join(f"lookup turnRankPickScore{i:02}" for i in reversed(range(len(SCORES))))
    return [
        *(f"@SoloPathEmpty{i:02} = {at(i, '.', PATH_STATES)};" for i in range(SLOTS)),
        f"@SoloCandidateScores = {group((*SCORES, PENDING))};",
        f"@SoloWinnerFrom = {group(ORIGINS)};",
        f"@SoloWinnerHead = {group(ALL_HEADS)};",
        f"@SoloWinnerTo = {group((*DESTINATIONS, *WINNER_PROMO.values()))};",
        f"@SoloWinners = {winners};",
        f"@SoloCandidates = {records};",
        "@SoloMoveMarks = [@SoloCandidates @SoloWinners];",
        f"@SoloCandidateEnds = {group((*display.TO, *PROMO.values()))};",
        single_lookup("soloRememberOrigin", "@TurnMoveFromCodes", "@SoloWinnerFrom"),
        single_lookup("soloRememberHead", RAW_HEADS, "@SoloWinnerHead"),
        single_lookup("soloRememberTarget", "@SoloCandidateEnds", "@SoloWinnerTo"),
        *_target_definitions(diagnostics_program),
        *_candidate_definitions(),
        *_lookup("soloKeepRecordAtScore", [
            f"    sub {rank.PICKED}' @TurnMoveFromCodes' lookup soloRememberOrigin {RAW_HEADS}'"
            " lookup soloRememberHead @SoloCandidateEnds' lookup soloRememberTarget;",
        ], "UseMarkFilteringSet @SoloCandidates"),
        *_lookup("soloPickCandidate", [
            f"    sub @SoloSearches' {rank.OPEN}' {picks};",
        ], "UseMarkFilteringSet [@SoloSearches @TurnRankAnchors]"),
        *_lookup("soloKeepWinner", [
            f"    sub @SoloSearches' {rank.PICKED}' lookup soloKeepRecordAtScore;",
        ], f"UseMarkFilteringSet [@SoloSearches {rank.PICKED}]"),
        single_lookup("soloDropCandidate", "[@SoloMoveMarks @TurnRankAnchors]", "NULL"),
    ]
