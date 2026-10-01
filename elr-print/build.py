# Builds the two print specs from the live ELR dashboard spec so the data logic stays identical.
import re
base = open('../elr-dashboard/elr-dashboard.deneb.jsonc').read().split('\n')
core = '\n'.join(base[12:65])          # transform lines: PY parsing ... SectionLabel
assert core.strip().startswith('// Column order') and 'SectionLabel' in core.split('\n')[-1], core.split('\n')[-1]

def spec(expanded):
    title = "Expected Loss+ALAE Ratio"
    head = '''{
  // ELR dashboard - PRINT version (%s)
  // Same fields as the ELR dashboard visual, plus (optional, for the header):
  //   As Of Label  (or ELR Evaluation Date)   ·   ELR Filter Summary
  "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
  "data": {"name": "dataset"},
''' % ("programs and LOBs, paged - set printPage on each print page" if expanded else "programs only, Letter portrait - one page if it fits, otherwise two")
    params = '''  "params": [
    // Pixel width of the label column on the left
    {"name": "labelWidth", "value": %d},
%s    // Header text read straight from the fields (blank if a field isn't in the visual)
    {"name": "asOfText", "expr": "length(data('dataset')) && isValid(data('dataset')[0]['As Of Label']) ? toString(data('dataset')[0]['As Of Label']) : length(data('dataset')) && isValid(data('dataset')[0]['ELR Evaluation Date']) ? 'As of ' + timeFormat(toDate(data('dataset')[0]['ELR Evaluation Date']), '%%m/%%d/%%Y') : ''"},
    {"name": "filterText", "expr": "length(data('dataset')) && isValid(data('dataset')[0]['ELR Filter Summary']) ? toString(data('dataset')[0]['ELR Filter Summary']) : ''"}
  ],
''' % (230 if expanded else 240, '''    // ── Paging: change printPage to 1, 2, 3 ... on each print page; rowsPerPage must fit the page height ──
    {"name": "printPage", "value": 1},
    {"name": "rowsPerPage", "value": 40},
''' if expanded else '''    // ── Paging: set printPage to 1 on the first print page and 2 on the second.
    //    Up to maxRowsPerPage rows fit on one Letter portrait page; more than that splits
    //    evenly over two pages (page 2 is blank when everything fits on page 1) ──
    {"name": "printPage", "value": 1},
    {"name": "maxRowsPerPage", "value": 36},
''')
    size = ('''  // Width fills the visual; every row is a fixed 20 px (fits rowsPerPage rows on a Letter portrait page)
  "width": "container",
  "height": {"step": 20},
''' if expanded else '''  // Width fills the visual; every row is a fixed 24 px (fits maxRowsPerPage rows on a Letter portrait page)
  "width": "container",
  "height": {"step": 24},
''')
    tail_tf = '''
    {"calculate": "datum.Programs === 'Active'", "as": "IsActive"},
    {"calculate": "datum.CurrentFlag == 1", "as": "IsCurrent"},
    {"calculate": "datum.Type === 100", "as": "IsRateChange"},
    {"calculate": "abs(datum.Value) < 0.0005 ? '0.0%' : format(datum.Value, '+.1%')", "as": "RateLabel"},
    {"calculate": "upper(datum.Programs) + ' PROGRAMS'", "as": "SectionLabel"},
''' if False else ''
    tf = '''  "transform": [
''' + core + '''

    // Header counts: programs and LOBs (segments) in the current filters
    {"calculate": "datum.Level === 'Program' ? datum.RowProgram : '~'", "as": "ProgKey"},
    {"calculate": "datum.Level === 'Segment' ? datum.RowProgram + '|' + datum.RowSegment : '~'", "as": "LobKey"},
    {"joinaggregate": [{"op": "distinct", "field": "ProgKey", "as": "ProgDistinct"}, {"op": "distinct", "field": "LobKey", "as": "LobDistinct"}]},
    {"calculate": "datum.ProgDistinct - 1", "as": "NProg"},
    {"calculate": "datum.LobDistinct - 1", "as": "NLob"},
'''
    if expanded:
        tf += '''
    // Row order: Active first, then other statuses, then program, then its LOBs
    {
      "calculate": "(datum.IsActive ? '0' : '1' + datum.Programs) + '\\\\t' + (datum.Level === 'Section' ? '0' : '1' + datum.RowProgram + '\\\\t' + (datum.Level === 'Program' ? '0' : '1' + datum.RowSegment))",
      "as": "RowKey"
    },
    // Page break: row number -> page; pages after the last one stay empty
    {"window": [{"op": "dense_rank", "as": "RowIdx"}], "sort": [{"field": "RowKey"}]},
    {"joinaggregate": [{"op": "max", "field": "RowIdx", "as": "NRows"}]},
    {"calculate": "ceil(datum.NRows / rowsPerPage)", "as": "NPages"},
    {"filter": "ceil(datum.RowIdx / rowsPerPage) === printPage"},
    // First row on the page: if it continues a program / section, say so above the table
    {"calculate": "datum.RowIdx === (printPage - 1) * rowsPerPage + 1", "as": "PageFirst"},
    {"calculate": "datum.Level === 'Section' ? '' : datum.SectionLabel + ' (CONTINUED)'", "as": "ContSection"},
    {"calculate": "datum.Level === 'Segment' ? datum.RowProgram + ' (continued)' : ''", "as": "ContProgram"},
'''
    else:
        tf += '''
    // Programs only - LOB rows are never shown in this version
    {"filter": "datum.Level !== 'Segment'"},
    {
      "calculate": "(datum.IsActive ? '0' : '1' + datum.Programs) + '\\\\t' + (datum.Level === 'Section' ? '0' : '1' + datum.RowProgram)",
      "as": "RowKey"
    },
    // Page break: one page if everything fits, otherwise rows split evenly over the pages
    {"window": [{"op": "dense_rank", "as": "RowIdx"}], "sort": [{"field": "RowKey"}]},
    {"joinaggregate": [{"op": "max", "field": "RowIdx", "as": "NRows"}]},
    {"calculate": "ceil(datum.NRows / maxRowsPerPage)", "as": "NPages"},
    {"calculate": "ceil(datum.NRows / datum.NPages)", "as": "PageRows"},
    {"filter": "ceil(datum.RowIdx / datum.PageRows) === printPage"},
    // First row on the page: if it continues a section, say so above the table
    {"calculate": "datum.RowIdx === (printPage - 1) * datum.PageRows + 1", "as": "PageFirst"},
    {"calculate": "datum.Level === 'Section' ? '' : datum.SectionLabel + ' (CONTINUED)'", "as": "ContSection"},
    {"calculate": "''", "as": "ContProgram"},
'''
    tf += '''    // First record of each row (labels, dividers) and of the whole table (header)
    {"window": [{"op": "row_number", "as": "RowRank"}], "groupby": ["RowKey"]},
    {"window": [{"op": "row_number", "as": "TableRank"}]}
  ],
'''
    # font size helpers
    fs = lambda big, small: str(big)
    T = '''
  "encoding": {
    "y": {"field": "RowKey", "type": "ordinal", "axis": null, "scale": {"paddingInner": 0, "paddingOuter": 0}}
  },

  "layer": [
    {
      // Divider above each program and section
      "transform": [{"filter": "datum.Level !== 'Segment' && datum.RowRank === 1"}],
      "mark": {"type": "rule", "color": "#e8e7e3", "strokeWidth": 1},
      "encoding": {
        "y": {"field": "RowKey", "type": "ordinal", "bandPosition": 0},
        "x": {"value": {"expr": "-labelWidth"}},
        "x2": {"value": "width"}
      }
    },
    {
      // Section headers - ACTIVE / INACTIVE PROGRAMS
      "transform": [{"filter": "datum.Level === 'Section' && datum.RowRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "middle", "fontSize": %(fsSec)s, "fontWeight": 700, "color": "#8a8984"},
      "encoding": {
        "x": {"value": {"expr": "-labelWidth + 4"}},
        "text": {"field": "SectionLabel"}
      }
    },
    {
      // Program names
      "transform": [{"filter": "datum.Level === 'Program' && datum.RowRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "middle", "fontSize": %(fsProg)s, "fontWeight": 600, "limit": {"expr": "labelWidth - 12"}},
      "encoding": {
        "x": {"value": {"expr": "-labelWidth + 4"}},
        "text": {"field": "RowProgram"},
        "color": {"condition": {"test": "datum.IsActive", "value": "#0b0b0b"}, "value": "#8a8984"}
      }
    },%(segLabel)s
    {
      // ELR tiles - one flat blue; current PY outlined in orange
      "transform": [{"filter": "datum.Level !== 'Section' && !datum.IsRateChange && isValid(datum.Value)"}],
      "mark": {"type": "rect", "cornerRadius": %(radius)s, "width": {"band": 0.86}, "height": {"band": 0.78}, "fill": "#d3e4f8"},
      "encoding": {
        "x": {
          "field": "Type",
          "type": "ordinal",
          "title": null,
          "axis": {
            "orient": "top",
            "labelExpr": "datum.value == 100 ? ['Prospective', 'rate change'] : datum.value == 101 ? ['CAT Loss+', 'ALAE ratio*'] : datum.value == 99 ? ['', 'Other'] : ['', 'PY' + datum.value]",
            "labelFontWeight": 600, "labelColor": "#52514e", "labelFontSize": 10.5,
            "labelPadding": %(labPad)s, "labelBaseline": "bottom", "labelAngle": 0, "labelLineHeight": 12,
            "labelOverlap": false, "domain": false, "ticks": false, "grid": false
          },
          // PY1-PY6, rate change and CAT always show; extra PYs (PY7...) are added automatically
          "scale": {"domain": {"unionWith": [1, 2, 3, 4, 5, 6, 100, 101]}, "paddingInner": 0, "paddingOuter": 0}
        },
        "stroke": {"condition": {"test": "datum.IsCurrent", "value": "#eb6834"}, "value": null},
        "strokeWidth": {"condition": {"test": "datum.IsCurrent", "value": 2}, "value": 0},
        "opacity": {"condition": {"test": "datum.IsActive", "value": 1}, "value": 0.55}
      }
    },
    {
      // ELR values - bold-ish on program rows, regular on LOB rows
      "transform": [{"filter": "datum.Level !== 'Section' && !datum.IsRateChange && isValid(datum.Value)"}],
      "mark": {"type": "text", "baseline": "middle", "fontSize": %(fsVal)s},
      "encoding": {
        "x": {"field": "Type", "type": "ordinal"},
        "text": {"field": "Value", "type": "quantitative", "format": ".1%%"},
        "color": {
          "condition": [
            {"test": "!datum.IsActive", "value": "#8a8984"},
            {"test": "datum.Level === 'Segment'", "value": "#3d3d3a"}
          ],
          "value": "#0b0b0b"
        }
      }
    },
    {
      // Prospective rate change - signed text: increases dark blue, decreases deep orange, zeros muted
      "transform": [{"filter": "datum.Level !== 'Section' && datum.IsRateChange && isValid(datum.Value)"}],
      "mark": {"type": "text", "baseline": "middle", "fontSize": %(fsVal)s},
      "encoding": {
        "x": {"field": "Type", "type": "ordinal"},
        "text": {"field": "RateLabel"},
        "color": {
          "condition": [
            {"test": "abs(datum.Value) < 0.0005", "value": "#c3c2bc"},
            {"test": "!datum.IsActive", "value": "#8a8984"},
            {"test": "datum.Value > 0", "value": "#184f95"}
          ],
          "value": "#c4501f"
        }
      }
    },

    // ── Header (drawn once, above the column labels) ──
    {
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "alphabetic", "fontSize": 18, "fontWeight": 600, "color": "#0b0b0b"},
      "encoding": {"x": {"value": {"expr": "-labelWidth"}}, "y": {"value": -128}, "text": {"value": "%(title)s"}}
    },
    {
      // CONFIDENTIAL badge
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "rect", "cornerRadius": 10, "fill": "#fdf3ee", "stroke": "#f1c7b4", "strokeWidth": 1, "height": 20, "width": 112},
      "encoding": {"x": {"value": {"expr": "width - 56"}}, "y": {"value": -134}}
    },
    {
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "text", "align": "center", "baseline": "middle", "fontSize": 9, "fontWeight": 700, "color": "#c4501f"},
      "encoding": {"x": {"value": {"expr": "width - 56"}}, "y": {"value": -133.5}, "text": {"value": "CONFIDENTIAL"}}
    },
    {
      // Counts + as-of date (+ page number)
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "alphabetic", "fontSize": 12, "color": "#3d3d3a"},
      "encoding": {
        "x": {"value": {"expr": "-labelWidth"}},
        "y": {"value": -104},
        "text": {"value": {"expr": "%(countExpr)s"}}
      }
    },%(pageMark)s
    {
      // Filter summary (if the ELR Filter Summary measure is in the visual)
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "alphabetic", "fontSize": 10.5, "color": "#8a8984", "limit": {"expr": "width + labelWidth"}},
      "encoding": {"x": {"value": {"expr": "-labelWidth"}}, "y": {"value": -87}, "text": {"value": {"expr": "filterText"}}}
    },
    {
      // Key: orange outline = current program year
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "rect", "cornerRadius": 3, "fill": "#d3e4f8", "stroke": "#eb6834", "strokeWidth": 2, "width": 16, "height": 11},
      "encoding": {"x": {"value": {"expr": "-labelWidth + 8"}}, "y": {"value": -68}}
    },
    {
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "middle", "fontSize": 10.5, "color": "#52514e"},
      "encoding": {"x": {"value": {"expr": "-labelWidth + 22"}}, "y": {"value": -68}, "text": {"value": "Current program year"}}
    },
    {
      // CAT disclaimer
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "middle", "fontSize": 10.5, "color": "#8a8984"},
      "encoding": {"x": {"value": {"expr": "-labelWidth + 160"}}, "y": {"value": -68}, "text": {"value": "*CAT Loss+ALAE Ratio is included in the Expected Loss+ALAE Ratios to the left"}}
    },
    {
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "rule", "color": "#c9c8c2", "strokeWidth": 1},
      "encoding": {"x": {"value": {"expr": "-labelWidth"}}, "x2": {"value": "width"}, "y": {"value": -54}}
    }%(contMarks)s
  ],

  "config": {
    "font": "Segoe UI, Helvetica Neue, Arial, sans-serif",
    "background": "#ffffff",
    "padding": {"left": 16, "right": 16, "top": 16, "bottom": 16},
    "view": {"stroke": null}
  }
}
'''
    segLabel = '''
    {
      // LOB names (indented)
      "transform": [{"filter": "datum.Level === 'Segment' && datum.RowRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "middle", "fontSize": 10.5, "color": "#52514e", "limit": {"expr": "labelWidth - 30"}},
      "encoding": {
        "x": {"value": {"expr": "-labelWidth + 20"}},
        "text": {"field": "RowSegment"}
      }
    },''' if expanded else ''
    pageMark = '''
    {
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "text", "align": "right", "baseline": "alphabetic", "fontSize": 10.5, "color": "#8a8984"},
      "encoding": {"x": {"value": "width"}, "y": {"value": -104}, "text": {"value": {"expr": "'Page ' + printPage + ' of ' + max(printPage, ceil(data('data_0').length ? 1 : 1))"}}}
    },''' if False else ('''
    {
      // Page x of y
      "transform": [{"filter": "datum.TableRank === 1"}],
      "mark": {"type": "text", "align": "right", "baseline": "alphabetic", "fontSize": 10.5, "color": "#8a8984"},
      "encoding": {"x": {"value": "width"}, "y": {"value": -104}, "text": {"field": "PageText"}}
    },''')
    contMarks = ''',
    {
      // "(continued)" labels when the page starts part-way through a section / program
      "transform": [{"filter": "datum.PageFirst && datum.RowRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "alphabetic", "fontSize": 9.5, "fontWeight": 700, "color": "#8a8984"},
      "encoding": {"x": {"value": {"expr": "-labelWidth + 4"}}, "y": {"value": -26}, "text": {"field": "ContSection"}}
    },
    {
      "transform": [{"filter": "datum.PageFirst && datum.RowRank === 1"}],
      "mark": {"type": "text", "align": "left", "baseline": "alphabetic", "fontSize": 11, "fontWeight": 600, "fontStyle": "italic", "color": "#52514e", "limit": {"expr": "labelWidth - 12"}},
      "encoding": {"x": {"value": {"expr": "-labelWidth + 4"}}, "y": {"value": -8}, "text": {"field": "ContProgram"}}
    }'''
    countExpr = ("datum.NProg + (datum.NProg === 1 ? ' program' : ' programs') + '  ·  ' + datum.NLob + (datum.NLob === 1 ? ' line of business' : ' lines of business') + (asOfText ? '  ·  ' + asOfText : '')" if expanded
                 else "datum.NProg + (datum.NProg === 1 ? ' program' : ' programs') + (asOfText ? '  ·  ' + asOfText : '')")
    # count text uses datum -> must be a field, not value expr
    body = T % dict(fsSec=fs(10, 0), fsProg=fs(12, 0) if not expanded else '11.5', fsVal='11.5' if not expanded else '11',
                    radius=4 if expanded else 5, labPad=12, segLabel=segLabel, title=title, countExpr=countExpr, pageMark=pageMark, contMarks=contMarks)
    body = body.replace('"text": {"value": {"expr": "%s"}}' % countExpr, '"text": {"field": "CountText"}')
    tf2 = tf.replace('''    // First record of each row''', '''    {"calculate": "%s", "as": "CountText"},
    {"calculate": "'Page ' + printPage + ' of ' + datum.NPages", "as": "PageText"},
%s    // First record of each row''' % (countExpr, ''))
    return head + params + size + tf2 + body

from cat_as_text import cat_as_text
open('elr-print-programs.deneb.jsonc', 'w').write(cat_as_text(spec(False)))
open('elr-print-lobs.deneb.jsonc', 'w').write(spec(True))
