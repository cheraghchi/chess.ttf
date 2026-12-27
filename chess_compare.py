# Copyright (c) 2026 Mahdi Cheraghchi
# SPDX-License-Identifier: OFL-1.1

"""Open two independent move streams at a typed comparison divider."""

from board_geom import group, named_lookup
from san_game import UNASSISTED
from san_lex import RAW_CHARS, scoped_glyph


START = "compareStart"
START_SOLO = "compareStartSolo"
CURSOR = "compareFollow"
DIVIDER = "compareDivider"
PIPE = "uni007C"


def glyph_names():
    return (START, START_SOLO, CURSOR)


def definitions():
    return [
        *named_lookup("compareStartCommand", [f"    sub uni005C by {START};"], extension=False),
        *named_lookup("compareStartSoloCommand", [f"    sub uni005C by {START_SOLO};"], extension=False),
        *named_lookup("compareCarrySolo", [
            f"    sub uni{ord(char):04X} by {scoped_glyph(char)} {CURSOR};" for char in RAW_CHARS if char != "|"
        ], extension=False),
    ]


def program_before():
    recognize = []
    for keyword, opener in (("compare", "compareStartCommand"), ("no-eval-compare", "compareStartSoloCommand")):
        word = [group([f"uni{ord(char):04X}", f"uni{ord(char.upper()):04X}"]) for char in keyword]
        command = " ".join(["uni005C'", *(glyph + "'" for glyph in word)])
        tail = " ".join(f"{glyph}' lookup sanEraseCommandGlyph" for glyph in word)
        recognize.extend((f"    ignore sub {command} @SANCommandContinuation;",
                          f"    sub uni005C' lookup {opener} {tail};"))
    return [
        *named_lookup("compareRecognize", recognize, extension=False),
        *named_lookup("compareTrimCommand", ["    sub sanLexDrop by NULL;"], extension=False),
        *named_lookup("compareStartCarry", [f"    sub {START_SOLO} by {START_SOLO} {CURSOR};"], extension=False),
        *named_lookup("compareScopeLeft", [
            f"    ignore sub [{START} @SanLexScoped] {PIPE}';",
            f"    sub [{START} @SanLexScoped] @SanLexRaw' by @SanLexScoped;",
        ], extension=False),
        *named_lookup("compareScopeLeftSolo", [
            f"    sub {CURSOR} @SanLexRaw' lookup compareCarrySolo;",
        ], extension=False),
        *named_lookup("compareOpenRight", [
            f"    sub [{START} @SanLexScoped] {PIPE}' by {DIVIDER} sanStart;",
            f"    sub {CURSOR} {PIPE}' by {DIVIDER} {UNASSISTED} sanStart;",
        ], extension=False),
        *named_lookup("compareClearCarry", [f"    sub {CURSOR} by NULL;"], extension=False),
        *named_lookup("compareOpenLeft", [
            f"    sub {START} by sanStart;",
        ], extension=False),
        *named_lookup("compareOpenLeftSolo", [
            f"    sub {START_SOLO} by {UNASSISTED} sanStart;",
        ], extension=False),
    ]
