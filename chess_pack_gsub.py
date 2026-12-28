"""Pack standard OpenType GSUB with physically deduplicated Extension lookups."""
from struct import pack

from fontTools.ttLib.tables.DefaultTable import DefaultTable
from fontTools.ttLib.tables.otBase import OTTableWriter, CountReference


def _raw(table, font):
    writer = OTTableWriter(localState={"LookupType": CountReference({"LookupType": None}, "LookupType")}, tableTag="GSUB")
    table.compile(writer, font)
    return writer.getAllData()


def _u16_list(values):
    values = tuple(values)
    return pack(f">{len(values)}H", *values)


def _place_lookup_records(lookups, offset_table_size, child_count):
    starts = []
    cursor = offset_table_size
    last_reference = [-1] * child_count
    references = []
    for i, key in enumerate(lookups):
        starts.append(cursor)
        _, mark_filter, children = key
        cursor += 6 + 2 * (len(children) + len(mark_filter))
        for child in children:
            last_reference[child] = i
            references.append((i, child))
    header_end = cursor

    def placement(cut, bank):
        extra = 8 * len(bank)
        headers = [start + (extra if i >= cut else 0) for i, start in enumerate(starts)]
        wrappers = [0] * child_count
        offset = starts[cut] if cut < len(starts) else header_end
        for child in bank:
            wrappers[child] = offset
            offset += 8
        tail = []
        offset = header_end + extra
        for child, placed in enumerate(wrappers):
            if not placed:
                wrappers[child] = offset
                offset += 8
                tail.append(child)
        largest = max(wrappers[child] - headers[i] for i, child in references)
        return largest, headers, wrappers, cut, bank, tail

    straight = placement(len(starts), [])
    if straight[0] <= 65535 and straight[1][-1] <= 65535:
        return straight
    # A wrapper may appear between lookup headers when every lookup pointing
    # to it is earlier. This keeps both kinds of Offset16 in range while the
    # extension target data remains in the Offset32-addressable tail.
    max_bank = min(child_count, (65535 - starts[-1]) // 8)
    if max_bank > 0:
        for cut in range(32, len(starts), 32):
            eligible = [c for c, last in enumerate(last_reference) if last < cut]
            for count in range(min(max_bank, len(eligible)), 0, -48):
                candidate = placement(cut, eligible[:count])
                if candidate[0] <= 65535 and candidate[1][-1] <= 65535:
                    return candidate
    raise OverflowError(f"GSUB header offset {starts[-1]}, extension offset {straight[0]}")


def pack_gsub(font, *, verbose=True):
    """Serialize the decoded table in font; preserve every logical lookup ID."""
    layout = font["GSUB"].table
    if layout.Version != 0x10000:
        raise NotImplementedError("Only GSUB v1.0 is needed for this font")
    scripts = _raw(layout.ScriptList, font)
    features = _raw(layout.FeatureList, font)
    lookups = layout.LookupList.Lookup

    children = []
    child_by_key = {}
    lookup_keys = []
    encoding_cache = {}
    for lookup in lookups:
        referenced = []
        flag = lookup.LookupFlag
        mark_filter = (lookup.MarkFilteringSet,) if flag & 0x0010 else ()
        for sub in lookup.SubTable:
            if lookup.LookupType == 7:
                lookup_type, inner = sub.ExtensionLookupType, sub.ExtSubTable
            else:
                lookup_type, inner = lookup.LookupType, sub
            inner_identity = id(inner)
            if inner_identity not in encoding_cache:
                encoding_cache[inner_identity] = _raw(inner, font)
            child = (lookup_type, encoding_cache[inner_identity])
            if child not in child_by_key:
                child_by_key[child] = len(children)
                children.append(child)
            referenced.append(child_by_key[child])
        lookup_keys.append((flag, mark_filter, tuple(referenced)))

    # LookupList stores offsets, so byte-identical headers can share an offset.
    # The list remains the same size and order for logical references.
    distinct = list(dict.fromkeys(lookup_keys))
    directory_size = 2 + 2 * len(lookups)
    try:
        placement = _place_lookup_records(distinct, directory_size, len(children))
    except OverflowError:
        # Only a lookup's start needs to fit in the directory. Put the
        # longest record last so its trailing offsets can extend past it.
        longest = max(distinct, key=lambda key: len(key[1]) + len(key[2]))
        if distinct[-1] == longest:
            raise
        distinct.remove(longest)
        distinct.append(longest)
        placement = _place_lookup_records(distinct, directory_size, len(children))
    max_wrap, offsets, wrappers, cut, bank, tail = placement
    lookup_at = dict(zip(distinct, offsets))
    max_lut = offsets[-1]
    wrapper_end = max(wrappers) + 8
    if verbose:
        print(
            f"GSUB dense layout: {len(lookups)} logical / {len(lookup_at)} physical lookups, "
            f"{len(children)} unique extension wrappers, {len(bank)} interleaved; "
            f"max lookup offset {max_lut}, max wrapper offset {max_wrap}",
            flush=True,
        )
    directory = _u16_list([len(lookups), *(lookup_at[key] for key in lookup_keys)])
    lookup_list = []
    for key, loc in lookup_at.items():
        flag, mark_filter, referenced = key
        lookup_list.append(_u16_list([7, flag, len(referenced),
                                      *(wrappers[child] - loc for child in referenced), *mark_filter]))
    child_data = []
    wrap_data = []
    next_child = wrapper_end
    for i, (lookup_type, raw) in enumerate(children):
        wrap_data.append(pack(">HHI", 1, lookup_type, next_child - wrappers[i]))
        child_data.append(raw)
        next_child += len(raw)
    script_at = 10
    feature_at = script_at + len(scripts)
    lookup_list_at = feature_at + len(features)
    if lookup_list_at > 65535:
        raise OverflowError(f"GSUB header lookup-list offset {lookup_list_at}")
    header = pack(">IHHH", 0x00010000, script_at, feature_at, lookup_list_at)
    return b"".join([header, scripts, features, directory, *lookup_list[:cut],
                     *(wrap_data[i] for i in bank), *lookup_list[cut:],
                     *(wrap_data[i] for i in tail), *child_data])


def replace_gsub(font, *, verbose=True):
    data = pack_gsub(font, verbose=verbose)
    raw = DefaultTable("GSUB")
    raw.data = data
    font["GSUB"] = raw
    return data
