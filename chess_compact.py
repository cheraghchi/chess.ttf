"""Compact disjoint GSUB Format 3 rules into equivalent Format 2 rule sets."""
from collections import Counter

from fontTools.ttLib.tables import otTables
from fontTools.ttLib.tables.otBase import OTLOffsetOverflowError

from chess_pack_gsub import _raw


class Partition:
    """A GSUB class definition for pairwise disjoint or identical coverages."""
    def __init__(self):
        self._coverage_ids = {}
        self._glyph_classes = {}

    def encode(self, coverages):
        classes = []
        for coverage in coverages:
            members = frozenset(coverage.glyphs)
            if members not in self._coverage_ids:
                if members.intersection(self._glyph_classes):
                    return None
                klass = len(self._coverage_ids) + 1
                self._coverage_ids[members] = klass
                self._glyph_classes.update((n, klass) for n in members)
            classes.append(self._coverage_ids[members])
        return classes

    def table(self):
        result = otTables.ClassDef()
        result.classDefs = self._glyph_classes
        return result

    def length(self):
        return len(self._coverage_ids) + 1


def compact_one(subtables, lookup_type, sort_gid):
    if lookup_type not in (5, 6) or len(subtables) < 2:
        return
    if any(sub.Format != 3 for sub in subtables):
        return
    inc = Partition()
    before = Partition()
    after = Partition()
    first_coverage = set()
    raw = []
    for sub in subtables:
        input_coverage = sub.InputCoverage if lookup_type == 6 else sub.Coverage
        backtrack = before.encode(sub.BacktrackCoverage) if lookup_type == 6 else []
        lookahead = after.encode(sub.LookAheadCoverage) if lookup_type == 6 else []
        glyphs = inc.encode(input_coverage)
        if glyphs is None or backtrack is None or lookahead is None or not glyphs:
            return
        first_coverage.update(input_coverage[0].glyphs)
        raw.append((backtrack, glyphs, lookahead, sub.SubstLookupRecord))
    coverage = otTables.Coverage()
    coverage.glyphs = sorted(first_coverage, key=sort_gid.__getitem__)
    if lookup_type == 5:
        result = otTables.ContextSubst()
        result.Format = 2
        result.Coverage = coverage
        result.ClassDef = inc.table()
        sets = [None] * inc.length()
        for _, glyphs, _, records in raw:
            a = sets[glyphs[0]]
            if a is None:
                a = sets[glyphs[0]] = otTables.SubClassSet()
                a.SubClassRule = []
            rule = otTables.SubClassRule()
            rule.GlyphCount = len(glyphs)
            rule.Class = glyphs[1:]
            rule.SubstCount = len(records)
            rule.SubstLookupRecord = records
            a.SubClassRule.append(rule)
        for s in sets:
            if s is not None:
                s.SubClassRuleCount = len(s.SubClassRule)
        result.SubClassSetCount = len(sets)
        result.SubClassSet = sets
    else:
        result = otTables.ChainContextSubst()
        result.Format = 2
        result.Coverage = coverage
        result.BacktrackClassDef = before.table()
        result.InputClassDef = inc.table()
        result.LookAheadClassDef = after.table()
        sets = [None] * inc.length()
        for backtrack, glyphs, lookahead, records in raw:
            a = sets[glyphs[0]]
            if a is None:
                a = sets[glyphs[0]] = otTables.ChainSubClassSet()
                a.ChainSubClassRule = []
            rule = otTables.ChainSubClassRule()
            rule.BacktrackGlyphCount = len(backtrack)
            rule.Backtrack = backtrack
            rule.InputGlyphCount = len(glyphs)
            rule.Input = glyphs[1:]
            rule.LookAheadGlyphCount = len(lookahead)
            rule.LookAhead = lookahead
            rule.SubstCount = len(records)
            rule.SubstLookupRecord = records
            a.ChainSubClassRule.append(rule)
        for s in sets:
            if s is not None:
                s.ChainSubClassRuleCount = len(s.ChainSubClassRule)
        result.ChainSubClassSetCount = len(sets)
        result.ChainSubClassSet = sets
    return result


def _compact_blocks(subtables, lookup_type, sort_gid, font):
    if len(subtables) < 2:
        return subtables
    compacted = compact_one(subtables, lookup_type, sort_gid)
    if compacted is not None:
        try:
            _raw(compacted, font)
        except OTLOffsetOverflowError:
            pass
        else:
            return [compacted]

    # A conflicting rule need not prevent its neighbors from sharing classes.
    # Keep the blocks contiguous so the lookup retains its original priority.
    split = len(subtables) // 2
    return [*_compact_blocks(subtables[:split], lookup_type, sort_gid, font),
            *_compact_blocks(subtables[split:], lookup_type, sort_gid, font)]


def compact(font):
    lookups=font['GSUB'].table.LookupList.Lookup
    reduced=Counter()
    sort_gid=font.getReverseGlyphMap()
    for lookup in lookups:
        table_count=len(lookup.SubTable)
        if table_count < 2:
            continue
        if lookup.LookupType == 7:
            types={s.ExtensionLookupType for s in lookup.SubTable}
            if len(types)!=1:
                continue
            t=types.pop()
            subs=[s.ExtSubTable for s in lookup.SubTable]
        else:
            t=lookup.LookupType
            subs=lookup.SubTable
        if t not in (5, 6):
            continue
        compacted = _compact_blocks(subs, t, sort_gid, font)
        if len(compacted) == table_count:
            continue
        if lookup.LookupType == 7:
            wrappers = []
            for child in compacted:
                wrapper = otTables.ExtensionSubst()
                wrapper.Format = 1
                wrapper.ExtensionLookupType = t
                wrapper.ExtSubTable = child
                wrappers.append(wrapper)
            compacted = wrappers
        lookup.SubTable = compacted
        lookup.SubTableCount = len(compacted)
        reduced[(t,table_count)] += 1
    return reduced


def extend_substitutions(font):
    """Keep lookup headers near the directory and give their subtables wide offsets."""
    for lookup in font["GSUB"].table.LookupList.Lookup:
        if lookup.LookupType == 7:
            continue
        subtype = lookup.LookupType
        extended = []
        for child in lookup.SubTable:
            record = otTables.ExtensionSubst()
            record.Format = 1
            record.ExtensionLookupType = subtype
            record.ExtSubTable = child
            extended.append(record)
        lookup.LookupType = 7
        lookup.SubTable = extended
        lookup.SubTableCount = len(extended)
