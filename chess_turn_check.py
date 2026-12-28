"""Annotate shortlisted moves that give check using reversible board probes."""

from board_geom import PIECES, SLOTS, at, board_class, group, name, named_lookup, single_lookup
import chess_ep_query as en_passant
import chess_mate_probe as mate
import chess_turn_display as display
import chess_turn_promotion as promotion

VICTIMS = ".PNBRQpnbrq"
TRIAL_FROM = tuple(f"turnCheckOrigin{i:02}" for i in range(SLOTS))
TRIAL_TO = tuple(f"turnCheckDestination{i:02}" for i in range(SLOTS))
BACKUPS = [name("turnCheckBackup", i, p) for i in range(SLOTS) for p in VICTIMS]


def glyphs():
    yield from ((glyph, None, 0) for glyph in (*TRIAL_FROM, *TRIAL_TO, *BACKUPS))


def idle_board_definitions(panels):
    """Reuse the inverted outlines to park boards during inactive probes."""
    result = []
    opening = group(panels)
    half = SLOTS // 2
    for label, squares in (("Lower", range(half)), ("Upper", range(half, SLOTS))):
        cells = tuple(f"@Sq{i:02}" for i in squares)
        scope = f"@TurnIdleBoard{label}Scope"
        result.append(f"{scope} = [{' '.join(cells)}];")
        marked = " ".join(f"{cell}' lookup flipArt" for cell in cells)
        result += named_lookup(f"turnIdleBoard{label}", [
            f"    sub {opening}' {marked};",
        ], lookup_flag=f"UseMarkFilteringSet {scope}", extension=False)
    return result


def idle_board_start(panels):
    """Keep live shortlist positions visible to the expensive check probes."""
    opening = group(panels)
    return named_lookup("turnParkIdleBoard", [
        f"    ignore sub {opening}' @Queue @TurnQueries;",
        f"    sub {opening}' lookup turnIdleBoardLower lookup turnIdleBoardUpper;",
    ], lookup_flag="IgnoreMarks", extension=False)


def idle_board_end():
    """Restore ordinary tiles before applying the user's board orientation."""
    return named_lookup("turnRestoreIdleBoard", [
        "    sub @Inverted by @Upright;",
    ], extension=False)


def definitions():
    result = [
        f"@TurnCheckOrigins = {group(TRIAL_FROM)};",
        f"@TurnCheckDestinations = {group(TRIAL_TO)};",
        f"@TurnCheckBackups = {group(BACKUPS)};",
        "@TurnCheckMarks = [@TurnCheckOrigins @TurnCheckDestinations @TurnCheckBackups];",
        "@TurnCheckFocus = [@TurnProbeOrdinals @TurnMoveFromCodes @TurnMoveToCodes @EpQueryPending @TurnMovePromotionBase @CastleHintPending];",
        "@TurnCheckNotice = [@SanSafetyBadWatch @TurnCheckDestinations];",
        "@TurnCheckRollback = [@SANBase @TurnCheckBackups];",
        "@TurnCheckPair = [@SANLifted @SANLanding @TurnPromotionFocused];",
        f"@TurnCheckWhiteLift = {board_class(('sanLift',), 'PNBRQK')};",
        f"@TurnCheckBlackLift = {board_class(('sanLift',), 'pnbrqk')};",
        "@TurnCheckKings = [@SANBothKings @TurnCheckWhiteLift @TurnCheckBlackLift];",
        single_lookup("turnCheckFocusFrom", "@TurnMoveFromCodes", "@TurnCheckOrigins"),
        single_lookup("turnCheckFocusTo", "@TurnMoveToCodes", "@TurnCheckDestinations"),
        single_lookup("turnCheckLift", board_class(("tile",), PIECES[1:]), "@SANLifted"),
        single_lookup("turnCheckLand", board_class(("tile",), VICTIMS), board_class(("sanTarget",), VICTIMS)),
        single_lookup("turnCheckWatch", board_class(("tile",), "Kk"), board_class(("sanWatch",), "Kk")),
    ]
    dispatch = []
    for i in range(SLOTS):
        entries = []
        ep_filter = ""
        if i in en_passant.VICTIMS:
            tag = en_passant.focused(i)
            ep_filter = f" {tag}"
            pawn = name("tile", i, en_passant.VICTIMS[i])
            entries.append(f"    sub {tag} {pawn}' lookup epQueryVacateVictim;")
        result.append(f"@TurnCheckSquare{i:02} = [@Sq{i:02} {TRIAL_FROM[i]} {TRIAL_TO[i]}{ep_filter}];")
        for tag, lookup, symbols in (
            (TRIAL_FROM[i], "turnCheckLift", PIECES[1:]),
            (TRIAL_TO[i], "turnCheckLand", VICTIMS),
        ):
            tile = at(i, symbols)
            entries += [f"    sub {tile}' lookup {lookup} {tag};",
                        f"    sub {tag} {tile}' lookup {lookup};"]
        result += named_lookup(f"turnCheckSquare{i:02}", entries,
                               lookup_flag=f"UseMarkFilteringSet @TurnCheckSquare{i:02}", extension=False)
        dispatch.append(f"    sub {at(i)}' lookup turnCheckSquare{i:02};")
    result += named_lookup("turnCheckChooseSquares", dispatch, extension=False)

    place = []
    for piece in PIECES[1:]:
        role = piece if piece.isupper() else "dark" + piece.upper()
        opponents = ".pnbrq" if piece.isupper() else ".PNBRQ"
        result += named_lookup(f"turnCheckPlace{role}", [
            f"    sub {name('sanTarget', i, old)} by {name('tile', i, piece)} {name('turnCheckBackup', i, old)};"
            for i in range(SLOTS) for old in opponents
        ], extension=False)
        place += [
            f"    sub @SANLift{role} @SANLanding' lookup turnCheckPlace{role};",
            f"    sub @SANLanding' lookup turnCheckPlace{role} @SANLift{role};",
        ]
    promoted = []
    for piece, focused in promotion.FOCUSED.items():
        promoted.extend([
            f"    sub {focused} @SANLiftP @SANLanding' lookup turnCheckPlace{piece};",
            f"    sub {focused} @SANLanding' lookup turnCheckPlacedark{piece} @SANLiftdarkP;",
        ])
    result += named_lookup("turnCheckPlacePiece", [*promoted, *place],
                           lookup_flag="UseMarkFilteringSet @TurnCheckPair", extension=False)
    watch = []
    for side, opponent in (("White", "Black"), ("Black", "White")):
        target = f"@SAN{opponent}King' lookup turnCheckWatch"
        for between in ("", f"@SAN{side}King "):
            watch.extend([
                f"    sub @TurnCheck{side}Lift {between}{target};",
                f"    sub {target} {between}@TurnCheck{side}Lift;",
            ])
    result += named_lookup("turnCheckWatchOpponent", watch,
                           lookup_flag="UseMarkFilteringSet @TurnCheckKings", extension=False)

    result += named_lookup("turnCheckWatchMover", [
        f"    sub {board_class(('tile',), pieces)}' @TurnCheckBackups by {board_class((state,), pieces)};"
        for state, pieces in (("sanKWhite", "PNBRQ"), ("sanKBlack", "pnbrq"))
    ], extension=False)
    result += named_lookup("turnCheckRecordPlus", [
        f"    sub {glyph} by {glyph} {display.NOTES['+']};" for glyph in TRIAL_TO
    ], extension=False)
    result += named_lookup("turnCheckShowPlus", [
        "    sub @SanSafetyBadWatch @TurnCheckDestinations' lookup turnCheckRecordPlus;",
        "    sub @TurnCheckDestinations' lookup turnCheckRecordPlus @SanSafetyBadWatch;",
    ], lookup_flag="UseMarkFilteringSet @TurnCheckNotice", extension=False)
    result += named_lookup("turnCheckReplaceOccupant", [
        "    sub @SANBase' @TurnCheckBackups by NULL;",
    ], lookup_flag="UseMarkFilteringSet @TurnCheckRollback", extension=False)
    result += named_lookup("turnCheckRestoreOccupant", [
        f"    sub @TurnCheckBackups by {board_class(('tile',), VICTIMS)};",
        "    sub @TurnCheckOrigins by @TurnMoveFromCodes;",
        "    sub @TurnCheckDestinations by @TurnMoveToCodes;",
    ], extension=False)
    return result


def program():
    result = mate.shared_program()
    for i, ordinal in enumerate(display.PROBE_ORDINALS):
        stages = (
            ("Rank", [f"    sub @TurnRankPositions' lookup turnRankActivate {ordinal};"], "UseMarkFilteringSet @TurnRankFocus"),
            ("Focus", [
                f"    sub {ordinal} @TurnMoveFromCodes' lookup turnCheckFocusFrom "
                "@TurnMoveToCodes' lookup turnCheckFocusTo @TurnMovePromotionBase' lookup turnPromotionFocus;",
                f"    sub {ordinal} @TurnMoveFromCodes' lookup turnCheckFocusFrom "
                "@TurnMoveToCodes' lookup turnCheckFocusTo @EpQueryPending' lookup epQueryFocusVictim;",
                f"    sub {ordinal} @TurnMoveFromCodes' lookup turnCheckFocusFrom "
                "@TurnMoveToCodes' lookup turnCheckFocusTo @CastleHintPending' lookup castleHintFocus;",
                f"    sub {ordinal} @TurnMoveFromCodes' lookup turnCheckFocusFrom "
                "@TurnMoveToCodes' lookup turnCheckFocusTo;",
            ], "UseMarkFilteringSet @TurnCheckFocus"),
            ("Select", ["    sub @SANBase' lookup turnCheckChooseSquares;"], "0"),
            ("Place", ["    sub @CastleHintFocused' lookup castleHintPlaceRooks;",
                       "    sub @SANLanding' lookup turnCheckPlacePiece;"], "0"),
            ("Watch", ["    sub @SANBothKings' lookup turnCheckWatchOpponent;"], "0"),
            ("Safety", ["    sub @SANSafetyInput' lookup sanSharedSafety;"], "0"),
            *mate.stages(),
            ("Annotate", ["    sub @TurnCheckDestinations' lookup turnCheckShowPlus;"], "0"),
            ("Material", ["    sub @TurnRankTrial' lookup turnRankReadEpVictim lookup turnRankReadVictim lookup turnRankReadPromotion;"], "0"),
            ("ResetWatch", ["    sub [@SanSafetyWatch @SanSafetyBadWatch]' lookup sanSharedRestore;"], "0"),
            ("WatchMover", ["    sub @SANBase' lookup turnCheckWatchMover;"], "0"),
            ("MoverSafety", ["    sub @SANSafetyInput' lookup sanSharedSafety;"], "0"),
            ("AttackCost", ["    sub @TurnRankTrial' lookup turnRankChargeAttack lookup turnRankFinishTrial;"], "0"),
            *mate.promote_stages(),
            ("ResetMover", ["    sub @CastleHintFocused' lookup castleHintRestoreRooks lookup castleHintUnfocus;",
                            "    sub [@SANKWhite @SANKBlack @SANBadKing]' lookup sanSharedRestore;"], "0"),
            ("Remove", ["    sub @SANBase' lookup turnCheckReplaceOccupant;"], "0"),
            ("Restore", ["    sub @TurnCheckMarks' lookup turnCheckRestoreOccupant;",
                         "    sub @SANScratch' lookup sanSharedRestore;",
                         "    sub @EpQueryVacancies' lookup epQueryRestoreVictim @EpQueryBackups;",
                         "    sub @EpQueryFocused' lookup epQueryClearFocus;",
                         "    sub @TurnPromotionFocused' lookup turnPromotionUnfocus;"], "0"),
        )
        for stage, rules, flag in stages:
            result += named_lookup(f"turnCheck{stage}{i:02}", rules, lookup_flag=flag, extension=False)
    return result
