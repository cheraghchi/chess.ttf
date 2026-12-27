"""Compact disjoint GSUB Format 3 rules into equivalent Format 2 rule sets."""
from collections import Counter
from itertools import product
from math import prod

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


def _refine_coverages(coverages):
    """Split overlapping sets into disjoint classes by glyph membership."""
    choices = {frozenset(coverage.glyphs): [] for coverage in coverages}
    membership = {}
    for i, glyphs in enumerate(choices):
        bit = 1 << i
        for glyph in glyphs:
            membership[glyph] = membership.get(glyph, 0) | bit

    cells = {}
    for glyph, mask in membership.items():
        cells.setdefault(mask, []).append(glyph)

    partition = Partition()
    index = list(choices)
    for klass, (mask, glyphs) in enumerate(sorted(cells.items()), 1):
        partition._coverage_ids[frozenset(glyphs)] = klass
        partition._glyph_classes.update((glyph, klass) for glyph in glyphs)
        while mask:
            first = mask & -mask
            choices[index[first.bit_length() - 1]].append(klass)
            mask ^= first
    return partition, choices


def _expanded_rules(subtables, lookup_type):
    """Bound the rule count so large overlaps can fall back to smaller groups."""
    def coverages(sub):
        if lookup_type == 6:
            return sub.BacktrackCoverage, sub.InputCoverage, sub.LookAheadCoverage
        return [], sub.Coverage, []

    patterns = [coverages(sub) for sub in subtables]
    compiled = [_refine_coverages(c for pattern in patterns for c in pattern[i]) for i in range(3)]
    partitions, selectors = zip(*compiled)
    count = 0
    raw = []
    for pattern, sub in zip(patterns, subtables):
        choices = [[classes[frozenset(coverage.glyphs)] for coverage in group]
                   for classes, group in zip(selectors, pattern)]
        count += prod(len(options) for group in choices for options in group)
        if count > 4096:
            return
        for backtrack, glyphs, lookahead in product(*(product(*group) for group in choices)):
            raw.append((backtrack, glyphs, lookahead, sub.SubstLookupRecord))
    before, inc, after = partitions
    first_coverage = {glyph for _, glyphs, _ in patterns for glyph in glyphs[0].glyphs}
    return before, inc, after, raw, first_coverage


def compact_one(subtables, lookup_type, sort_gid, refine=False):
    if lookup_type not in (5, 6) or len(subtables) < 2:
        return
    if any(sub.Format != 3 for sub in subtables):
        return
    if refine:
        data = _expanded_rules(subtables, lookup_type)
    else:
        data = _disjoint_rules(subtables, lookup_type, sort_gid)
    if data is None:
        return
    before, inc, after, raw, first_coverage = data
    return _format_two(lookup_type, sort_gid, before, inc, after, raw, first_coverage)


def _disjoint_rules(subtables, lookup_type, sort_gid):
    inc = Partition()
    before = Partition()
    after = Partition()
    first_coverage = set()
    raw = []
    single_input = lookup_type == 5 and all(len(sub.Coverage) == 1 for sub in subtables)
    for sub in subtables:
        input_coverage = sub.InputCoverage if lookup_type == 6 else sub.Coverage
        if single_input:
            # With no other context, an earlier coverage always takes precedence.
            remaining = set(input_coverage[0].glyphs) - first_coverage
            if not remaining:
                continue
            coverage = otTables.Coverage()
            coverage.glyphs = sorted(remaining, key=sort_gid.__getitem__)
            input_coverage = [coverage]
        backtrack = before.encode(sub.BacktrackCoverage) if lookup_type == 6 else []
        lookahead = after.encode(sub.LookAheadCoverage) if lookup_type == 6 else []
        glyphs = inc.encode(input_coverage)
        if glyphs is None or backtrack is None or lookahead is None or not glyphs:
            return
        first_coverage.update(input_coverage[0].glyphs)
        raw.append((backtrack, glyphs, lookahead, sub.SubstLookupRecord))
    return before, inc, after, raw, first_coverage


def _format_two(lookup_type, sort_gid, before, inc, after, raw, first_coverage):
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
    if compacted is None and len(subtables) >= 4:
        compacted = compact_one(subtables, lookup_type, sort_gid, refine=True)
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
        if len(compacted) > 1:
            # New block boundaries can put formerly separated rules together.
            compacted = _compact_blocks(compacted, t, sort_gid, font)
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
