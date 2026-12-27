# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Standard OpenType rules for the one-turn en passant opportunity."""

from board_geom import SIDE, SLOTS, at, board_class, group, name, named_lookup, single_lookup

TARGET = "sanEpTarget"
VICTIM = "sanEpVictim"
LANDING_RANK = {True: 5, False: 2}
VICTIM_RANK = {True: 4, False: 3}
REPLAY_SQUARES = range(2 * SIDE, 6 * SIDE)


def states():
    return {TARGET: ".", VICTIM: "Pp"}


def _rank_squares(rank):
    return range(rank * SIDE, (rank + 1) * SIDE)


def target_glyphs(white):
    return [name(TARGET, i, ".") for i in _rank_squares(LANDING_RANK[white])]


def last_landing(i):
    return f"lastMove{i:02}"


def safety_vacancies():
    return [name(VICTIM, i, pawn) for i in range(SLOTS) for pawn in "Pp"]


def _cases():
    for white, side, enemy in ((True, "W", "p"), (False, "B", "P")):
        for file in range(SIDE):
            target = LANDING_RANK[white] * SIDE + file
            victim = VICTIM_RANK[white] * SIDE + file
            yield side, enemy, target, victim


def _context(conditions, actions, tail):
    cells = []
    first, last = min(actions), max(actions)
    for i in range(min(conditions), REPLAY_SQUARES.stop):
        cell = conditions.get(i, f"@Sq{i:02}")
        if first <= i <= last:
            cell += "'"
        if i in actions:
            cell += f" lookup {actions[i]}"
        cells.append(cell)
    return "    sub " + " ".join([*cells, tail]) + ";"


def definitions():
    cases = list(_cases())
    targets = [name(TARGET, target, ".") for _, _, target, _ in cases]
    occupied_victims = [name("tile", victim, pawn) for _, pawn, _, victim in cases]
    marked_victims = [name(VICTIM, victim, pawn) for _, pawn, _, victim in cases]
    trial_starts = [min((target, t), (victim, v))[1]
                    for (_, _, target, victim), t, v in zip(cases, targets, occupied_victims)]
    scan = group(f"@Sq{i:02}" for i in REPLAY_SQUARES)
    landings = " ".join(last_landing(victim) for _, _, _, victim in cases)
    select = []
    prepare = []
    for (side, _, target, victim), ep, occupied in zip(cases, targets, occupied_victims):
        # The previous double push supplies both the EP queue and its indexed
        # landing highlight. Neither alone authorizes a capture.
        kinds = group(("sanKind.Px", "sanKind.BPx") if target % SIDE in (0, 2) else ("sanKind.Px",))
        select.append(_context({
            target: at(target, "."),
            victim: f"{occupied} {last_landing(victim)}",
        }, {target: "sanEpSetTarget"}, f"sanQueue{side}EP {kinds} @SANQualifiers sanCoord{target:02}"))
        prepare.append(_context({
            target: ep,
            victim: occupied,
        }, {target: "sanEpPutPawn", victim: "sanEpLiftVictim"}, f"sanTrial{side}"))
    return [
        f"@SANEpReplayScan = {scan};",
        f"@SANEpSelectScan = [@SANEpReplayScan {landings}];",
        f"@SANEpTrialStarts = {group(trial_starts)};",
        f"@SANEpVictims = {group(marked_victims)};",
        single_lookup("sanEpSetTarget", group(name("tile", target, ".") for _, _, target, _ in cases),
                      group(targets)),
        single_lookup("sanEpPutPawn", group(targets),
                      group(name("sanPut", target, ".") for _, _, target, _ in cases)),
        single_lookup("sanEpLiftVictim", group(occupied_victims), group(marked_victims)),
        single_lookup("sanEpClearVictim", group(marked_victims),
                      group(name("tile", victim, ".") for _, _, _, victim in cases)),
        *named_lookup("sanEpSelect", select, lookup_flag="UseMarkFilteringSet @SANEpSelectScan", extension=False),
        *named_lookup("sanEpPrepare", prepare, lookup_flag="UseMarkFilteringSet @SANEpReplayScan", extension=False),
        *named_lookup("sanEpRemove", [
            "    sub @SANEpVictims' lookup sanEpClearVictim @SANCommit;",
        ], lookup_flag="UseMarkFilteringSet @SANEpVictims", extension=False),
    ]


def selection_lookup(slot):
    return "lookup sanEpSelect " if slot // SIDE in LANDING_RANK.values() else ""
