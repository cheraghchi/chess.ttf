# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Playable tactics with precomposed legal replies through ordinary shaping."""

from dataclasses import dataclass
from itertools import product

from board_geom import group, name, named_lookup, single_lookup
from chess_castle import RIGHTS
from chess_draw_clock import TENS, UNITS
from chess_fen import BLACK_QUEUE
from san_game import UNASSISTED


@dataclass(frozen=True)
class Puzzle:
    board: str
    rights: int
    solution: tuple
    stages: tuple
    black: bool = False


PUZZLES = (
    Puzzle("R.B.KBNRP.P..PPP.P......Np.PP..p...p.p.Q......p.p.p.p...rnbqkbnr", 15,
           (("Qxg6+", "Kd7"), ("Nc5#",)), ("Two", "One", "Solved")),
    Puzzle("R.BQKBNRP..PP.P..P.....P..P..P.........nn..p....ppppqppp.rb.kb.r", 7,
           (("Qh4+", "g3"), ("Qxg3#",)), ("Two", "One", "Solved"), black=True),
    Puzzle("R.BQKBNRPPPP.PPP................p.........p..p.p.pNPpkp.rnb.qbnr", 3,
           (("dxe8=B#",),), ("Bishop", "Solved")),
)
PANELS = {
    "panelPuzzleTwo": "FIND MATE IN TWO",
    "panelPuzzleOne": "FIND MATE IN ONE",
    "panelPuzzleBishop": "MATE WITH A BISHOP",
    "panelPuzzleSolved": "PUZZLE SOLVED",
}
FENCE = "puzzleInputFence"
STATES = ("Two", "One", "Bishop", "Solved")


def _raw(char):
    return f"uni{ord(char):04X}"


def _letter(char):
    if char.isalpha():
        return group((_raw(char.lower()), _raw(char.upper())))
    return _raw(char)


def _state(stage):
    return "puzzleStage" + stage


def _name(number, depth):
    return f"puzzleOpen{number}At{depth}"


def glyph_names():
    ready = [_ready(number, depth) for number, puzzle in enumerate(PUZZLES, 1)
             for depth in range(len(puzzle.stages))]
    return (FENCE, *map(_state, STATES), *ready)


def _ready(number, depth):
    return f"puzzleReady{number}At{depth}"


def definitions():
    controls = group([FENCE, *map(_state, STATES)])
    ready_glyphs = group(_ready(number, depth) for number, puzzle in enumerate(PUZZLES, 1)
                         for depth in range(len(puzzle.stages)))
    definitions = [f"@PuzzleControls = {controls};", f"@PuzzleReady = {ready_glyphs};"]
    boards = []
    for number, puzzle in enumerate(PUZZLES, 1):
        moves = []
        for depth, stage in enumerate(puzzle.stages):
            if depth:
                moves.extend(puzzle.solution[depth - 1])
            replay = ";".join(moves) + ";" if moves else ""
            opening = [_state(stage), UNASSISTED, *(["reverseFlag"] if puzzle.black else []), "scoreOpened", "panel"]
            tiles = [name("tile", square, piece) for square, piece in enumerate(puzzle.board)]
            queue = BLACK_QUEUE[0] if puzzle.black else "sanQueueW"
            stream = " ".join((*opening, *tiles, RIGHTS[puzzle.rights], TENS[0], UNITS[0],
                               queue, "sanLexBound", *map(_raw, replay), FENCE))
            ready = _ready(number, depth)
            definitions.append(single_lookup(_name(number, depth), _raw(chr(92)), ready))
            boards.append(f"    sub {ready} by {stream};")
    return definitions + named_lookup("puzzleExpand", boards, extension=False)


def _forms():
    separator = group((_raw(';'), _raw(' ')))
    for number, puzzle in enumerate(PUZZLES, 1):
        selected = [separator, _raw(str(number)), separator]
        for depth in range(len(puzzle.stages)):
            solutions = [step[0] for step in puzzle.solution[:depth]]
            forms = [tuple(dict.fromkeys((move, move.rstrip('+#')))) for move in solutions]
            for variation in product(*forms):
                tail = [token for move in variation for token in (*map(_letter, move), separator)]
                yield selected + tail, _name(number, depth)
                if number == 1:
                    yield [separator, *tail], _name(number, depth)
    yield [], _name(1, 0)


def program_before():
    """Expand only proven solution prefixes. The raw tail stays editable."""
    stem = [_letter(char) for char in "puzzle"]
    slash = _raw(chr(92))
    entries = []
    for tail, lookup in sorted(_forms(), key=lambda form: -len(form[0])):
        if not tail:
            prefix = " ".join(f"{glyph}'" for glyph in [slash, *stem])
            entries.append(f"    ignore sub {prefix} @SANCommandContinuation;")
        remove = " ".join(f"{glyph}' lookup sanEraseCommandGlyph" for glyph in (*stem, *tail))
        entries.append(f"    sub {slash}' lookup {lookup} {remove};")
    return [
        *named_lookup("puzzleRecognize", entries, extension=False),
        *named_lookup("puzzleTrimInput", ["    sub sanLexDrop by NULL;"], extension=False),
        *named_lookup("puzzleOpenBoards", ["    sub @PuzzleReady' lookup puzzleExpand;"], extension=False),
    ]


def result():
    entries = []
    for stage in STATES:
        normal = "panelMate" if stage == "Solved" else "[panel panelCheck]"
        flipped = "flippanelMate" if stage == "Solved" else "[flippanel flippanelCheck]"
        entries.extend([
            f"    sub {_state(stage)} {UNASSISTED} scoreOpened {normal}' by panelPuzzle{stage};",
            f"    sub {_state(stage)} {UNASSISTED} reverseFlag scoreOpened {flipped}' by flippanelPuzzle{stage};",
        ])
    return [
        *named_lookup("puzzleReport", entries, extension=False),
        *named_lookup("puzzleClearControls", ["    sub @PuzzleControls by NULL;"], extension=False),
    ]
