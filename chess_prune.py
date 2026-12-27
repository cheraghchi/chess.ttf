"""Share equivalent nested GSUB lookup references, while retaining feature order."""
from collections import Counter
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.tables.otBase import BaseTable
from chess_pack_gsub import _raw


def _nested_records(value, cache):
    if isinstance(value, otTables.SubstLookupRecord):
        return (value,)
    if isinstance(value, BaseTable):
        ref = id(value)
        cached = cache.get(ref)
        if cached is not None:
            return cached
        value.ensureDecompiled()
        found = tuple(r for field in vars(value).values() for r in _nested_records(field, cache))
        cache[ref] = found
        return found
    if isinstance(value, (list, tuple)):
        return tuple(r for child in value for r in _nested_records(child, cache))
    return ()


def canonicalize_nested(font, rounds=4):
    layout = font['GSUB'].table
    assert layout.Version == 0x00010000
    assert 'JSTF' not in font
    lookup = layout.LookupList.Lookup
    features = [rec.Feature for rec in layout.FeatureList.FeatureRecord]
    roots = set(i for f in features for i in f.LookupListIndex)
    cache = {}
    references = [_nested_records(l, cache) for l in lookup]
    all_records = {id(record): record for records in references for record in records}
    serialized = {}

    def signature(l):
        parts = []
        for t in l.SubTable:
            kind, inner = (t.ExtensionLookupType,t.ExtSubTable) if l.LookupType==7 else (l.LookupType,t)
            key = id(inner), tuple(r.LookupListIndex for r in _nested_records(inner, cache))
            raw = serialized.get(key)
            if raw is None:
                raw = serialized[key] = _raw(inner, font)
            parts.append((kind, raw))
        return l.LookupFlag, getattr(l,'MarkFilteringSet',None), tuple(parts)

    # Once a called lookup is canonicalized, callers may become equal in the
    # next pass. Lookup IDs only ever move toward an earlier equivalent ID.
    for pass_index in range(rounds):
        observed = {}
        mapping = {}
        for index,l in enumerate(lookup):
            if pass_index == 0 and references[index]:
                mapping[index] = index
                continue
            mapping[index] = observed.setdefault(signature(l),index)
        changed = 0
        for record in all_records.values():
            old = record.LookupListIndex
            new = mapping[old]
            if new != old:
                record.LookupListIndex = new
                changed += 1
        print(f"nested canonicalization pass {pass_index+1}: {changed} aliases",flush=True)
        if changed==0 and pass_index>0:
            break

    live = set(roots)
    work = list(live)
    while work:
        i=work.pop()
        for record in references[i]:
            j=record.LookupListIndex
            if j not in live:
                live.add(j)
                work.append(j)
    kept=sorted(live)
    remap={old:new for new,old in enumerate(kept)}
    remapped_records=set()
    for i in kept:
        for rec in references[i]:
            if id(rec) in remapped_records: continue
            remapped_records.add(id(rec))
            rec.LookupListIndex=remap[rec.LookupListIndex]
    for f in features:
        # Distinct feature occurrences retain distinct validated logical slots.
        f.LookupListIndex=[remap[i] for i in f.LookupListIndex]
        f.LookupCount=len(f.LookupListIndex)
    removed = len(lookup)-len(kept)
    layout.LookupList.Lookup=[lookup[i] for i in kept]
    layout.LookupList.LookupCount=len(kept)
    print(f"pruned {removed} unreachable intermediate lookups; {len(kept)} remain",flush=True)
    return removed
