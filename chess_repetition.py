# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Compare legal chess positions against an exact eight-half-move history.

Each live board square keeps its previous piece in a zero-width head glyph.
When a move changes the square, the head saves the former piece with an age.
A comparison at age N uses the oldest saved piece changed within N moves, or
uses the live piece if there was no such change. Matching all 64 squares
therefore proves exact piece placement without storing full board copies.

Only even offsets are compared, so the moving side also matches. Pawn moves,
captures, and lost castling rights start a new comparison epoch. If legal en
passant is available, that initial epoch position cannot match later moves.
The nearest eligible match carries its occurrence count forward. A gap beyond
WINDOW can leave an earlier occurrence outside the proven chain.
"""

import chess_repetition_window_ep as exact_ep
from board_geom import PIECES, SLOTS, at, board_class, group, name, named_lookup, single_lookup

CLAIM, DRAW = "repetitionClaim", "repetitionDraw"
RIGHTS_LOST = "repetitionRightsLost"
STOP = ("repetitionStopW", "repetitionStopB")
PANELS = {
    "panelDrawClaimThree": "THREEFOLD CLAIM",
    "panelCheckDrawClaimThree": "CHECK / THREEFOLD CLAIM",
    "panelDrawFivefold": "FIVEFOLD DRAW",
}

STATES=tuple('repeatPiece'+p for p in 'E'+PIECES[1:])
HEADS=tuple('repeatHead'+p for p in 'E'+PIECES[1:])
AGES=tuple(f'repeatAge{i:02}' for i in range(1,33))
END='repeatAgeEnd'
TRASH='repeatExpired'
COUNTS=tuple(f'repeatSeen{i}' for i in range(5))
WINDOW=8
BARRIER='repeatBarrier'
POTENTIAL='repeatPotentialEP'
EP='repeatWithEp'
FLAGS=tuple(tuple(name(state,0,p) for p in PIECES) for state in ('sanPut','sanKWhite','sanKBlack','sanBadW'))
SOLVED=tuple(flag for level in FLAGS for flag in level)
FIRST_NORMAL=at(0)
FIRST_READY=at(0, PIECES, ('sanTarget',))


def _class(label, values):
    return f'@{label} = [{" ".join(values)}];'


def _lookup(label, rules, flag='0'):
    return named_lookup(label,rules,lookup_flag=flag,extension=False)


def _board_dispatch(label, compute, scope='@RepeatCurrent'):
    tiles=[]
    for i in range(SLOTS):
        possible='@RepeatFirst' if i==0 else f'@RepeatCurrent{i:02}'
        tiles.append(f"{possible}' lookup {compute}")
    return _lookup(label,[f"    sub {' '.join(tiles)};"],f'UseMarkFilteringSet {scope}')


def _history_definitions(window):
    out = [_class('RepeatPieces',STATES),_class('RepeatHeads',HEADS),_class('RepeatAges',AGES[:window]),
           _class('RepeatCounts',COUNTS),_class('RepeatFlags',SOLVED),
           _class('RepeatMeta',(*COUNTS,BARRIER,EP)),
           '@RepeatFirst = ['+FIRST_NORMAL[1:-1]+' '+FIRST_READY[1:-1]+' @RepeatFlags];',
           '@RepeatCurrent = [@Board @RepeatFlags];',
           f'@RepeatCells = [@Board @RepeatFlags @RepeatPieces @RepeatHeads @RepeatAges {END}];',
           '@RepeatSyncScope = [@Board @RepeatHeads repeatExpired];',
           '@RepeatCountAndBoard = [@Board @RepeatFlags @RepeatMeta];',
           f'@RepeatAllMarks = [@RepeatMeta @RepeatPieces @RepeatHeads @RepeatAges {END} {TRASH} {RIGHTS_LOST} {POTENTIAL} {CLAIM} {DRAW}];',
           '@RepetitionMarks = [@RepeatAllMarks '+group(STOP)[1:-1]+'];',
           f'@RepeatGate = [@Board {RIGHTS_LOST} {POTENTIAL}];',
    ]
    for slot in range(1,SLOTS):
        out.append(_class(f'RepeatCurrent{slot:02}', [name(state,slot,p) for state in ('tile','sanTarget') for p in PIECES]))
    for index,p in enumerate(PIECES):
        out.append(_class(f'RepeatLive{index:02}', [name('tile',slot,p) for slot in range(SLOTS)]))
        states=('tile','sanWatch','sanBadWatch') if p in 'Kk' else ('tile',)
        out.append(_class(f'RepeatHeadLive{index:02}', [name(state,slot,p) for state in states for slot in range(SLOTS)]))
    # The ordinary temporary board states serve as equality bits and as the
    # occurrence selector on a1. Every comparison restores the live tiles.
    out.append(single_lookup('repMarkSnapshotMatch',board_class(('tile',),PIECES),board_class(('sanTarget',),PIECES)))
    out.append(single_lookup('repResetSnapshotMatch',board_class(('sanTarget',),PIECES),board_class(('tile',),PIECES)))
    out.extend(_board_dispatch('repResetBoard','repResetSnapshotMatch'))
    for i in range(1,5):
        out.append(single_lookup(f'repMatched{i}', FIRST_READY,group(FLAGS[i-1])))
    # A legal position cannot recur after one move by each player. Look at
    # nearby eligible epochs first to carry the highest proven count.
    for offset in range(3, window + 1):
        past=f'@RepeatPast{offset}'
        within=f'@RepeatWithin{offset}'
        out.extend([_class(f'RepeatPast{offset}',(*AGES[offset:window],END)),_class(f'RepeatWithin{offset}',AGES[:offset])])
        out.extend(_lookup(f'repCheckWitness{offset}', [f"    sub @RepeatCurrent' lookup repMarkSnapshotMatch @RepeatHeads {past};", *[
              f"    sub @RepeatLive{i:02}' lookup repMarkSnapshotMatch @RepeatHeads " +
               f"{within} @RepeatPieces "*j + f"{within} {piece} {past};"
              for i,piece in enumerate(STATES) for j in range(offset)
        ]], 'UseMarkFilteringSet @RepeatCells'))
        out.extend(_board_dispatch(f'repCheckBoard{offset}',f'repCheckWitness{offset}'))
        if offset % 2:
            continue
        prior=' '.join(['@RepeatCounts']*(offset-1))
        proven=' '.join(at(i,PIECES,('sanTarget',)) for i in range(1,SLOTS))
        out.extend(_lookup(f'repAgree{offset}',[f"    sub {count} {prior} {FIRST_READY}' lookup repMatched{min(i+1,4)} {proven};" for i,count in enumerate(COUNTS)],'UseMarkFilteringSet @RepeatCountAndBoard'))
    out.extend(_lookup('repSeedBoard',[f'    sub {source} by {source} {HEADS[i]} {END};'
       for i,piece in enumerate(STATES) for slot in range(SLOTS) for source in (name('tile',slot,PIECES[i]),)]))
    for i,new in enumerate(HEADS):
        out.extend(_lookup(f'repChange{i:02}',[f'    sub {old} by {new} {AGES[0]} {STATES[j]};' for j,old in enumerate(HEADS) if i!=j]))
    out.append(single_lookup('repTick',group(AGES[:window-1]),group(AGES[1:window])))
    out.extend(_lookup('repExpire',[f'    sub {AGES[window-1]} @RepeatPieces by {TRASH};']))
    out.extend(_lookup('repErase',[f'    sub {TRASH} by NULL;']))
    for count in range(5):
        sources=[name('tile',0,p) for p in PIECES] if count==0 else FLAGS[count-1]
        out.extend(_lookup(f'repInsertCount{count}',[f'    sub {source} by {COUNTS[count]} {name("tile",0,p)};'
                   for p,source in zip(PIECES,sources)]))
    return out

def glyphs():
    for glyph in (*exact_ep.TRIALS,*STATES,*HEADS,*AGES[:WINDOW],END,TRASH,*COUNTS,BARRIER,EP,RIGHTS_LOST,POTENTIAL,CLAIM,DRAW,*STOP):
        yield glyph,None,0


def definitions():
    lines = _history_definitions(WINDOW)
    lines += exact_ep.definitions(POTENTIAL)
    for label, tokens in (('Epoch',(BARRIER,COUNTS[0])),('ExclusiveEP',(BARRIER,EP))):
        lines += _lookup('repetitionInsert'+label,[f'    sub {name("tile",0,p)} by {" ".join(tokens)} {name("tile",0,p)};' for p in PIECES])
    lines += _lookup('repetitionClearGate',[f'    sub {RIGHTS_LOST} by NULL;',f'    sub {POTENTIAL} by NULL;'])
    tail=' '.join(f'@Sq{i:02}' for i in range(1,SLOTS))
    lines += _lookup('repetitionStartDoublePushEpoch',[
        f"    sub {FIRST_NORMAL}' lookup repetitionInsertExclusiveEP {tail} {POTENTIAL} @SANCommit;",
        f"    sub {FIRST_NORMAL}' lookup repetitionInsertEpoch {tail} @SANCommit;",
    ],'UseMarkFilteringSet @RepeatGate')
    start_queue=group(exact_ep.INITIAL)
    lines += _lookup('repetitionStartFENEpoch',[
        f"    sub {FIRST_NORMAL}' lookup repetitionInsertExclusiveEP {tail} {POTENTIAL} {start_queue};",
        f"    sub {FIRST_NORMAL}' lookup repInsertCount0 {tail} {start_queue};",
    ],'UseMarkFilteringSet @RepeatGate')
    lines += _lookup('repetitionStop',[f"    sub {COUNTS[4]} @SANWhiteQueue' by {STOP[0]};",f"    sub {COUNTS[4]} @SANBlackQueue' by {STOP[1]};"], 'UseMarkFilteringSet @RepeatMeta')
    return lines


def initialize(solo=False):
    from chess_fen import BLACK_QUEUE

    tail = ' '.join(f'@Sq{i:02}' for i in range(1, SLOTS))
    opening_queue = group(['@SANQueues', *BLACK_QUEUE])
    # Three occurrences require two return paths of at least four plies.
    # This cheap lower bound counts parsed glyphs, not moves. It can seed
    # extra short games, but never excludes an eligible accepted or
    # announced eighth move, which is necessarily at least one glyph.
    parsed = '[@SANAnyKind @SANQualifiers @SANMoveCoordinates @SANAnnotations @CastleNotation sanDrawClaim sanProposedDrawClaim]'
    potential_moves = ' '.join([parsed] * 8)
    solo_gate = [f"    ignore sub @SoloSides {flip}panel {FIRST_NORMAL}';"
                 for flip in ('', 'reverseFlag ')] if solo else []
    scope = '[@RepeatGate @PuzzleControls' + (' @SoloSides]' if solo else ']')
    count = _lookup('repetitionInitializeCount', [
        f"    ignore sub @PuzzleControls panel {FIRST_NORMAL}';",
        f"    ignore sub @PuzzleControls reverseFlag panel {FIRST_NORMAL}';",
        *solo_gate,
        f"    sub {FIRST_NORMAL}' {exact_ep.applications()} lookup repetitionStartFENEpoch {tail} {group(exact_ep.INITIAL)} {potential_moves};",
        f"    sub {FIRST_NORMAL}' lookup repInsertCount0 {tail} {opening_queue} {potential_moves};",
        f"    sub {POTENTIAL}' lookup repetitionClearGate;",
    ], f'UseMarkFilteringSet {scope}')
    # Match each square independently so adding its piece head has no effect
    # on the next square's lookup index on either shaping platform.
    history = _lookup('repetitionInitializeBoard', [
        f"    sub @RepeatMeta {'@Board ' * square}@Sq{square:02}' lookup repSeedBoard;"
        for square in range(SLOTS)
    ], 'UseMarkFilteringSet @RepeatCountAndBoard')
    return count + history


def _quiet_move_steps():
    for offset in range(4,WINDOW+1,2):
        yield f'repCheckBoard{offset}'
        yield f'repAgree{offset}'
        yield 'repResetBoard'
    for count in range(5):
        yield f'repInsertCount{count}'


def age_rules():
    """Advance changed-square history in the existing SAN restoration pass."""
    return [
        f"    sub {AGES[WINDOW - 1]}' lookup repExpire @RepeatPieces;",
        "    sub @RepeatAges' lookup repTick;",
    ]


def record(ply):
    """Record a legal move after rights review and before score insertion."""
    tail=' '.join(f'@Sq{i:02}' for i in range(1,SLOTS))
    position="UseMarkFilteringSet [@RepeatGate @RepeatMeta]"
    first=FIRST_NORMAL
    application=' '.join(f'lookup {step}' for step in _quiet_move_steps())
    return [
        *_lookup(f'repetitionUpdateBoard{ply}',[
            *(f"    sub @RepeatHeadLive{i:02} {group(h for h in HEADS if h!=new)}' lookup repChange{i:02};" for i,new in enumerate(HEADS)),
            f"    sub {TRASH}' lookup repErase;",
        ],'UseMarkFilteringSet @RepeatSyncScope'),
        *_lookup(f'repetitionRecord{ply}',[
            f"    sub @RepeatMeta {first}' {exact_ep.applications()} lookup repetitionStartDoublePushEpoch {tail} [sanCommitWEP sanCommitBEP];",
            f"    sub @RepeatMeta {first}' lookup repetitionInsertEpoch {tail} {RIGHTS_LOST} @SANCommit;",
            f"    sub @RepeatMeta {first}' lookup repetitionInsertEpoch {tail} @SANCommit [sanKind.P @SANCapture @CastleNotation];",
            f"    sub @RepeatMeta {first}' {application} {tail} @SANCommit;",
            f"    sub [{RIGHTS_LOST} {POTENTIAL}]' lookup repetitionClearGate;",
        ],position),
    ]



def clear_stopped():
    return _lookup('repetitionRestoreQueue',[f'    sub {STOP[0]} by queueW;',f'    sub {STOP[1]} by queueB;'])


def report():
    return [
        *_lookup('repetitionFinalCount',[
            f"    sub {group(COUNTS[2:4])}' @Sq00 by {CLAIM};",
            f"    sub {COUNTS[-1]}' @Sq00 by {DRAW};",
        ],'UseMarkFilteringSet @RepeatCountAndBoard'),
        *_lookup('repetitionReport',[
            f"    sub panel' {CLAIM} by panelDrawClaimThree;",
            f"    sub panelCheck' {CLAIM} by panelCheckDrawClaimThree;",
            f"    sub [panel panelCheck panelLimit panelCheckLimit]' {DRAW} by panelDrawFivefold;",
        ],f'UseMarkFilteringSet [{CLAIM} {DRAW}]'),
        *_lookup('repetitionCleanup',['    sub @RepetitionMarks by NULL;']),
    ]
