"""Compile ordinary king-safety replies for the position diagnostics."""

from collections import defaultdict

from board_geom import LINES, SLOTS, at, attacks, axis_between, board_class, line_between, named_lookup, rays, rule, shifted, single_lookup

DEFENDERS = "PNBRQpnbrq"
CANDIDATE_CAPTURES = "PNBRQpnbrq"
PIN_STATES = tuple(f"pin{axis}" for axis in range(4))
EMPTY_STATES = ("tile", "block", "blockBlack")
REPLY_STATES = (("checker", CANDIDATE_CAPTURES), ("block", "."), ("blockBlack", "."))


def definitions():
    result = [f"@ReplySquares = {board_class(('reply',), '.' + CANDIDATE_CAPTURES)};"]
    # These are nested type-1 lookups called only after matching the geometry.
    for i in range(SLOTS):
        for suffix, state in (("W", "block"), ("B", "blockBlack")):
            result.append(single_lookup(f"markBlock{suffix}{i:02}", at(i, ".", EMPTY_STATES), at(i, ".", (state,))))
        for axis, state in enumerate(PIN_STATES):
            result.append(single_lookup(f"markPin{axis}{i:02}", at(i, DEFENDERS), at(i, DEFENDERS, (state,))))
        for state, symbols in REPLY_STATES:
            result.append(single_lookup(f"markReply{state}{i:02}", at(i, symbols, (state,)),
                                        at(i, symbols, ("reply",))))
    return result


def mark_blocks():
    for king_square in range(SLOTS):
        for white in (True, False):
            king = "K" if white else "k"
            suffix = "W" if white else "B"
            for origin, path, sliders in rays(king_square):
                if not path:
                    continue
                sliders = sliders.lower() if white else sliders
                conditions = {king_square: at(king_square, king, ("active",)),
                              origin: at(origin, sliders, ("checker",))}
                conditions |= {i: at(i, ".", EMPTY_STATES) for i in path}
                # One conditional substitution can mark every square on the verified ray.
                layout = []
                line = line_between(king_square, origin)
                for i in LINES[line]:
                    if i < min(conditions) or i > max(conditions):
                        continue
                    token = conditions.get(i, f"@Sq{i:02}")
                    if min(path) <= i <= max(path):
                        token += "'"
                    if i in path:
                        token += f" lookup markBlock{suffix}{i:02}"
                    layout.append(token)
                yield line, f"    sub {' '.join(layout)};"


def mark_pins():
    for king_square in range(SLOTS):
        for white in (True, False):
            king = "K" if white else "k"
            friendly = "PNBRQ" if white else "pnbrq"
            for origin, path, sliders in rays(king_square):
                if not path:
                    continue
                sliders = sliders.lower() if white else sliders
                axis = axis_between(king_square, origin)
                for defender in path:
                    conditions = {i: at(i, ".", EMPTY_STATES) for i in path}
                    conditions.update({
                        king_square: at(king_square, king, ("active",)),
                        origin: at(origin, sliders, ("tile", "checker")),
                        defender: at(defender, friendly),
                    })
                    line = line_between(king_square, origin)
                    yield line, rule(conditions, defender, lookup=f"markPin{axis}{defender:02}", line=line)


def source_options(origin, destination, pieces):
    axis = axis_between(origin, destination)
    states = ("tile",) if axis is None else ("tile", PIN_STATES[axis])
    return at(origin, pieces, states)


def reply_rules():
    for destination in range(SLOTS):
        for white in (True, False):
            victims = "pnbrq" if white else "PNBRQ"
            block = "block" if white else "blockBlack"
            for origin, path, pieces in attacks(destination, white):
                king = "K" if white else "k"
                pieces = pieces.replace(king, "")
                if not pieces:
                    continue
                for marker, occupants in (("checker", victims), (block, ".")):
                    if marker == block and pieces in ("P", "p"):
                        continue
                    conditions = {i: at(i, ".", EMPTY_STATES) for i in path}
                    conditions |= {
                        destination: at(destination, occupants, (marker,)),
                        origin: source_options(origin, destination, pieces),
                    }
                    line = line_between(origin, destination)
                    yield line, rule(conditions, destination, lookup=f"markReply{marker}{destination:02}", line=line)

            # A pawn can interpose by pushing, or from its home rank by pushing twice.
            direction = 1 if white else -1
            pawn = "P" if white else "p"
            for distance in (1, 2):
                origin = shifted(destination, 0, -distance * direction)
                if origin is None or (distance == 2 and origin // 8 != (1 if white else 6)):
                    continue
                conditions = {origin: source_options(origin, destination, pawn),
                              destination: at(destination, ".", (block,))}
                if distance == 2:
                    between = shifted(destination, 0, -direction)
                    conditions[between] = at(between, ".", EMPTY_STATES)
                line = line_between(origin, destination)
                yield line, rule(conditions, destination, lookup=f"markReply{block}{destination:02}", line=line)


def ep_review_rules():
    # A conservative diagnostic for the special capture. Only flag the case
    # after a two-rank move and when the diagram contains the requisite pawns.
    for white in (True, False):
        for file in range(8):
            pawn_square = (4 if white else 3) * 8 + file
            landing = shifted(pawn_square, 0, 1 if white else -1)
            for dx in (-1, 1):
                defender = shifted(pawn_square, dx, 0)
                if defender is None:
                    continue
                conditions = {
                    -1: "panelSingle",
                    pawn_square: at(pawn_square, "p" if white else "P", ("checker",)),
                    defender: at(defender, "P" if white else "p", ("tile", *PIN_STATES)),
                    landing: at(landing, ".", EMPTY_STATES),
                    SLOTS: "queueWEP" if white else "queueBEP",
                }
                yield rule(conditions, -1, replacement="panelReview")


def by_line(name, rules, board_marks=False):
    by_axis = defaultdict(list)
    for line, rule_text in rules:
        by_axis[line].append(rule_text)
    for line, records in by_axis.items():
        flag = (
            f"UseMarkFilteringSet @Axis{line}" if line else
            "UseMarkFilteringSet @Board" if board_marks else "0"
        )
        yield from named_lookup(name + (line or "Jump"), records, lookup_flag=flag)


def program(history=False, hints=False):
    if hints:
        import chess_draw
        import chess_ep_query
        import chess_legal
        import chess_turn
        en_passant_reply = chess_ep_query.check_reply()
    else:
        en_passant_reply = named_lookup("checkEnPassantReview", ep_review_rules(),
                                        lookup_flag="UseMarkFilteringSet @Board" if history else "0")
    restore = []
    for state, symbols in (("active", "Kk"), ("checker", "PNBRQKpnbrqk"),
                           ("block", "."), ("blockBlack", "."), *((state, DEFENDERS) for state in PIN_STATES),
                           ("reply", "." + CANDIDATE_CAPTURES)):
        restore.append(f"    sub {board_class((state,), symbols)} by {board_class(('tile',), symbols)};")
    return [
        *by_line("findBlockSquares", mark_blocks()),
        *by_line("findPinnedDefenders", mark_pins()),
        *by_line("findOrdinaryReplies", reply_rules(), board_marks=hints),
        *named_lookup("hasOrdinaryReply", ["    sub panelSingle' @ReplySquares by panelCheck;"],
                      lookup_flag="UseMarkFilteringSet @ReplySquares", extension=False),
        *en_passant_reply,
        *named_lookup("declareMate", ["    sub [panelSingle panelDouble] by panelMate;"], extension=False),
        *(chess_draw.stalemate() if hints else []),
        *(chess_turn.before_restore() if hints else []),
        *(chess_legal.before_restore() if hints else []),
        *(chess_ep_query.clear_choices() if hints else []),
        *named_lookup("restoreAnalyzedBoard", restore, extension=False),
        *(chess_draw.dead_position() if hints else []),
    ]
