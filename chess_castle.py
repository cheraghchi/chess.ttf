"""Validate and replay ordinary chess castling through shared GSUB lookups."""

from dataclasses import dataclass
from itertools import product

from board_geom import PIECES, at, group, name, named_lookup, single_lookup

TOKENS = ("sanCastleK", "sanCastleQ")
RIGHTS = tuple(f"castleRights{mask:02}" for mask in range(16))
BACK_RANKS = (*range(8), *range(56, 64))


@dataclass(frozen=True)
class Castle:
    side: str
    king: int
    rook: int
    transit: int
    landing: int
    bit: int

    @property
    def short(self):
        return self.rook > self.king

    @property
    def key(self):
        return self.side + ("K" if self.short else "Q")

    @property
    def token(self):
        return TOKENS[0 if self.short else 1]

    @property
    def king_piece(self):
        return "K" if self.side == "W" else "k"

    @property
    def rook_piece(self):
        return "R" if self.side == "W" else "r"

    @property
    def trial(self):
        return "castleTrial" + self.key

    @property
    def corridor(self):
        return range(min(self.king, self.rook) + 1, max(self.king, self.rook))


CASTLES = (
    Castle("W", 4, 7, 5, 6, 1), Castle("W", 4, 0, 3, 2, 2),
    Castle("B", 60, 63, 61, 62, 4), Castle("B", 60, 56, 59, 58, 8),
)


def glyph_names():
    return [*RIGHTS, *(castle.trial for castle in CASTLES)]


def _class(label, glyphs):
    return f"@{label} = {group(glyphs)};"


def _rights_definitions(track_repetition):
    homes = {castle.king: castle.king_piece for castle in CASTLES}
    homes.update({castle.rook: castle.rook_piece for castle in CASTLES})
    squares = sorted(homes)
    # A promotion can temporarily mark the opposing king for a check probe.
    # It still occupies its home square when the rook rights are reviewed.
    occupied = {i: at(i, piece, ("tile", "sanWatch", "sanBadWatch") if piece.upper() == "K" else ("tile",))
                for i, piece in homes.items()}
    absent = {i: at(i, PIECES.replace(piece, "")) for i, piece in homes.items()}
    result = [_class("CastleHomes", [f"@Sq{i:02}" for i in squares])]
    for mask in range(15):
        changed = [(RIGHTS[old], RIGHTS[old & mask]) for old in range(16) if old & mask != old]
        lookup = f"castleKeep{mask:02}"
        if track_repetition:
            from chess_repetition import RIGHTS_LOST
            result += named_lookup(lookup, [f"    sub {old} by {new} {RIGHTS_LOST};"
                                            for old, new in changed], extension=False)
        else:
            result.append(single_lookup(lookup, group(a for a, _ in changed),
                                        "[" + " ".join(b for _, b in changed) + "]"))

    def checks():
        for validity in product((False, True), repeat=len(squares)):
            present = dict(zip(squares, validity))
            kept = sum(castle.bit for castle in CASTLES if present[castle.king] and present[castle.rook])
            if kept == 15:
                continue
            position = " ".join(occupied[i] if present[i] else absent[i] for i in squares)
            yield f"    sub {position} @CastleRights' lookup castleKeep{kept:02};"

    result += named_lookup("castleReview", checks(),
                           lookup_flag="UseMarkFilteringSet [@CastleHomes @CastleRights]", extension=False)
    return result


def _board_context(known, first, actions):
    return " ".join(
        known.get(i, f"@Sq{i:02}") + ("'" if i >= first else "") +
        (f" lookup {actions[i]}" if i in actions else "")
        for i in BACK_RANKS if i >= min(known)
    )


def definitions(track_repetition=False):
    import chess_last_move

    watched = {}
    probe_starts, move_starts = [], []
    probes, moves, setters = [], [], []
    for castle in CASTLES:
        home = name("tile", castle.king, castle.king_piece)
        rook = name("tile", castle.rook, castle.rook_piece)
        empty = {i: name("tile", i, ".") for i in castle.corridor}
        current = {castle.king: home, castle.rook: rook, **empty}
        danger = "sanKWhite" if castle.side == "W" else "sanKBlack"
        # All watched squares share the back rank. A marked transit square can
        # obscure a horizontal ray to the landing square only beyond the king's
        # original square, where that same ray already forbids castling.
        watched[home] = name("sanWatch", castle.king, castle.king_piece)
        for i in (castle.transit, castle.landing):
            watched[empty[i]] = name(danger, i, ".")

        allow = f"CastleAllows{castle.key}"
        setters.append(_class(allow, [RIGHTS[mask] for mask in range(16) if mask & castle.bit]))
        queues = "@SANWhiteQueue" if castle.side == "W" else "@SANBlackQueue"
        setters.append(single_lookup("castleTry" + castle.key, queues, castle.trial))
        # Expand the queue after all four board substitutions have run, so
        # adding two marks cannot shift the indexed tile substitutions.
        marks = " ".join(chess_last_move.active(i) for i in sorted((castle.king, castle.landing)))
        setters += named_lookup("castleCommit" + castle.key, [
            f"    sub {castle.trial} by {marks} sanCommit{castle.side};",
        ], extension=False)

        watch_squares = (castle.king, castle.transit, castle.landing)
        first = min(watch_squares)
        probe_starts.append(current[first])
        context = _board_context(current, first, dict.fromkeys(watch_squares, "castleMarkKingPath"))
        probes.append(f"    sub {context} @{allow}' {queues}' lookup castleTry{castle.key} {castle.token};")

        destinations = {
            castle.king: name("tile", castle.king, "."), castle.rook: name("tile", castle.rook, "."),
            castle.transit: name("tile", castle.transit, castle.rook_piece),
            castle.landing: name("tile", castle.landing, castle.king_piece),
        }
        placement = "castlePlace" + castle.key
        setters += named_lookup(placement, [
            f"    sub {current[i]} by {target};" for i, target in destinations.items()
        ], extension=False)
        first = min(destinations)
        move_starts.append(current[first])
        context = _board_context(current, first, dict.fromkeys(destinations, placement))
        moves.append(f"    sub {context} {castle.trial}' lookup castleCommit{castle.key};")

    return [
        _class("CastleRights", RIGHTS),
        *named_lookup("castleNewRights", [f"    sub sanQueueW by {RIGHTS[-1]} sanQueueW;"], extension=False),
        _class("CastleNotation", TOKENS),
        _class("CastleProbeOrigins", probe_starts),
        _class("CastleMoveOrigins", move_starts),
        _class("CastleBackRanks", [f"@Sq{i:02}" for i in BACK_RANKS]),
        *setters,
        single_lookup("castleMarkKingPath", group(watched), group(watched.values())),
        *named_lookup("castleMark", probes,
                      lookup_flag="UseMarkFilteringSet [@CastleBackRanks @CastleRights]", extension=False),
        *named_lookup("castlePlace", moves, lookup_flag="UseMarkFilteringSet @CastleBackRanks", extension=False),
        *_rights_definitions(track_repetition),
    ]


def initialize():
    return named_lookup("castleOpenRights", [
        "    ignore sub @CastleRights sanQueueW';",
        "    sub sanQueueW' lookup castleNewRights;",
    ], lookup_flag="UseMarkFilteringSet @CastleRights", extension=False)


def reject_unsafe():
    return [f"    sub @SANBadKing {group(castle.trial for castle in CASTLES if castle.side == side)}' by sanIllegal{side};"
            for side in ("W", "B")]


def clear():
    return named_lookup("castleCloseRights", ["    sub @CastleRights by NULL;"], extension=False)
