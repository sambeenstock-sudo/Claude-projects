# Post-process for the programs print spec: draw the CAT Loss+ALAE ratio column as plain
# text, like Prospective rate change (no blue tile). Called from build.py.

REPLACEMENTS = [
    ('{"calculate": "datum.Type === 100", "as": "IsRateChange"},',
     '// Text-only columns (no tile): Prospective rate change (100) and CAT Loss+ALAE ratio (101)\n'
     '    {"calculate": "datum.Type === 100 || datum.Type === 101", "as": "IsTextCol"},'),
    ("{\"calculate\": \"abs(datum.Value) < 0.0005 ? '0.0%' : format(datum.Value, '+.1%')\", \"as\": \"RateLabel\"},",
     "// Rate change is signed (+/-); the CAT ratio is a plain percentage\n"
     "    {\"calculate\": \"abs(datum.Value) < 0.0005 ? '0.0%' : format(datum.Value, datum.Type === 100 ? '+.1%' : '.1%')\", \"as\": \"TextLabel\"},"),
    ('!datum.IsRateChange', '!datum.IsTextCol'),
    ('datum.IsRateChange', 'datum.IsTextCol'),
    ('"text": {"field": "RateLabel"}', '"text": {"field": "TextLabel"}'),
    ('// Prospective rate change - signed text: increases dark blue, decreases deep orange, zeros muted',
     '// Prospective rate change + CAT Loss+ALAE ratio - text only: positive dark blue, negative deep orange, zeros muted'),
    ('// ELR tiles - one flat blue; current PY outlined in orange',
     '// ELR tiles (PY columns) - one flat blue; current PY outlined in orange'),
]


def cat_as_text(text):
    for old, new in REPLACEMENTS:
        assert old in text, old
        text = text.replace(old, new)
    return text
