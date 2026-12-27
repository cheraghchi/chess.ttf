"""Bring normal Inter text into the Chess TrueType build."""

from copy import copy
from io import BytesIO

from fontTools.merge import Merger
from fontTools.merge.layout import layoutPostMerge, layoutPreMerge
from fontTools.ttLib import TTFont, newTable
from fontTools.varLib.instancer import instantiateVariableFont

from chess_type import _FONT, _STYLES


def source_font():
    """Return static, native-size Inter outlines with Chess's printable ASCII names."""
    font = TTFont(_FONT, recalcTimestamp=False)
    weight, optical_size = _STYLES["regular"]
    instantiateVariableFont(font, {"wght": weight, "opsz": optical_size}, inplace=True)
    cmap = font.getBestCmap()
    ascii_names = {cmap[code]: f"uni{code:04X}" for code in range(32, 127)}
    glyph_order = [
        glyph if glyph == ".notdef" else ascii_names.get(glyph, "plain." + glyph)
        for glyph in font.getGlyphOrder()
    ]

    # Reopen the binary before naming the glyphs. Tables then resolve their stored
    # glyph IDs against the new names, including composites and both layout tables.
    data = BytesIO()
    font.save(data)
    font = TTFont(data, lazy=True, recalcTimestamp=False)
    font.setGlyphOrder(glyph_order)
    font.ensureDecompiled()
    return font


def _language_systems(script):
    if script.DefaultLangSys is not None:
        yield script.DefaultLangSys
    yield from (record.LangSys for record in script.LangSysRecord)


def _extend_languages(chess_layout, inter_layout):
    # Inter declares a few Latin language systems and Chess declares only the
    # defaults. Give those explicit languages the same Chess feature path.
    chess_scripts = {entry.ScriptTag: entry.Script for entry in chess_layout.ScriptList.ScriptRecord}
    for entry in inter_layout.ScriptList.ScriptRecord:
        script = chess_scripts.get(entry.ScriptTag)
        if script is not None and script.DefaultLangSys is not None:
            for record in entry.Script.LangSysRecord:
                language = record.LangSys
                language.FeatureIndex.extend(script.DefaultLangSys.FeatureIndex)
                language.FeatureCount = len(language.FeatureIndex)


def _copy_feature_names(font, base):
    target_names = font["name"].names
    shift = max(255, *(record.nameID for record in target_names)) - 255
    for original in base["name"].names:
        if original.nameID >= 256:
            record = copy(original)
            record.nameID += shift
            target_names.append(record)

    # Chess's ss01 must remain reserved for the Black-at-bottom view.
    for record in base["GSUB"].table.FeatureList.FeatureRecord:
        if record.FeatureTag == "ss01":
            record.FeatureTag = "ss09"
        params = record.Feature.FeatureParams
        if params is not None:
            for key, value in vars(params).items():
                if key.endswith("NameID") and value >= 256:
                    setattr(params, key, value + shift)


def _restore_feature_metadata(layout, parameters):
    used_features = {}
    for entry in layout.ScriptList.ScriptRecord:
        for system in _language_systems(entry.Script):
            # LangSys.FeatureIndex is temporarily an array of feature objects.
            system.FeatureIndex.sort(key=lambda record: record.FeatureTag)
            for record in system.FeatureIndex:
                record.Feature.FeatureParams = parameters.get(record.FeatureTag)
                used_features[id(record)] = record
    layout.FeatureList.FeatureRecord = sorted(used_features.values(), key=lambda record: record.FeatureTag)
    layout.FeatureList.FeatureCount = len(used_features)


def merge_layout(font, base):
    """Merge Inter layout after Chess, preserving Chess's earlier GSUB lookup order.

    The caller must have installed the renamed Inter glyphs in the destination
    before compiling its Chess layout. The base font is consumed by this merge.
    """
    _copy_feature_names(font, base)
    layoutPreMerge(font)
    layoutPreMerge(base)

    merger = Merger()
    # Both inputs already refer to the same ASCII glyphs by name.
    merger.duplicateGlyphsPerFont = [{}, {}]
    font["GDEF"] = newTable("GDEF").merge(merger, [font["GDEF"], base["GDEF"]])
    for tag in ("GSUB", "GPOS"):
        chess_table, plain_table = font[tag], base[tag]
        parameters = {
            record.FeatureTag: record.Feature.FeatureParams
            for table in (chess_table, plain_table)
            for record in table.table.FeatureList.FeatureRecord
            if record.Feature.FeatureParams is not None
        }
        _extend_languages(chess_table.table, plain_table.table)
        font[tag] = newTable(tag).merge(merger, [chess_table, plain_table])
        _restore_feature_metadata(font[tag].table, parameters)

    layoutPostMerge(font)
