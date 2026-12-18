"""Export each final solver1 log to an Excel workbook (standard library only)."""
from pathlib import Path
from collections import defaultdict
import math
import re
import statistics
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

DIRECTORY = Path(__file__).resolve().parent / 'Solver 1 Logs' / 'Parallel' / 'Final'
NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def column(n):
    value = ''
    while n:
        n, remainder = divmod(n - 1, 26)
        value = chr(65 + remainder) + value
    return value


def worksheet(rows, formats=None):
    formats = formats or {}
    last = f'{column(max(map(len, rows)))}{len(rows)}'
    widths = []
    for i in range(max(map(len, rows))):
        width = min(65, max(14, max(len(str(r[i])) if i < len(r) else 0 for r in rows) + 2))
        widths.append(f'<col min="{i+1}" max="{i+1}" width="{width}" customWidth="1"/>')
    data = []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, value in enumerate(row, 1):
            if value is None:
                continue
            style = 1 if r == 1 else formats.get(c, 0)
            ref = f'{column(c)}{r}'
            if isinstance(value, (float, int)):
                assert math.isfinite(value)
                cells.append(f'<c r="{ref}" s="{style}"><v>{value!r}</v></c>')
            else:
                cells.append(f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(str(value))}</t></is></c>')
        data.append(f'<row r="{r}">{"".join(cells)}</row>')
    return (f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<worksheet xmlns="{NS}"><dimension ref="A1:{last}"/>'
            '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            '<sheetFormatPr defaultRowHeight="15"/>'
            f'<cols>{"".join(widths)}</cols><sheetData>{"".join(data)}</sheetData>'
            f'<autoFilter ref="A1:{last}"/></worksheet>')


STYLES = f'''<?xml version="1.0" encoding="UTF-8"?>
<styleSheet xmlns="{NS}">
<numFmts count="3"><numFmt numFmtId="164" formatCode="0.000000"/><numFmt numFmtId="165" formatCode="0.00%"/><numFmt numFmtId="166" formatCode="0.000000E+00"/></numFmts>
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF17365D"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="166" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>'''


def write_workbook(path, sheets):
    content = ['<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
               '<Default Extension="xml" ContentType="application/xml"/>',
               '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
               '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>']
    for i in range(1, len(sheets) + 1):
        content.append(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
    with ZipFile(path, 'w', ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' + ''.join(content) + '</Types>')
        z.writestr('_rels/.rels', f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr('xl/workbook.xml', f'<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>' + ''.join(f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>' for i, (name, _, _) in enumerate(sheets, 1)) + '</sheets></workbook>')
        relationships = ''.join(f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
        z.writestr('xl/_rels/workbook.xml.rels', f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{relationships}<Relationship Id="rId{len(sheets)+1}" Type="{REL}/styles" Target="styles.xml"/></Relationships>')
        z.writestr('xl/styles.xml', STYLES)
        for i, (_, rows, formats) in enumerate(sheets, 1):
            z.writestr(f'xl/worksheets/sheet{i}.xml', worksheet(rows, formats))


def export(log):
    source = log.read_text(encoding='utf-8-sig')
    compiler = re.search(r'^Compiler:\s*\n([^\n]+)', source, re.M)[1].strip()
    family = 'GNU' if compiler.startswith('gcc') else 'Cray'
    job = int(re.search(r'^Job ID:\s*(\d+)', source, re.M)[1])
    cpus = int(re.search(r'^Allocated CPUs:\s*(\d+)', source, re.M)[1])
    blocks = list(re.finditer(r'^BEGIN ([^\n]+)\n(.*?)^END ([^\n]+)$', source, re.M | re.S))
    assert len(blocks) == len(re.findall(r'^BEGIN ', source, re.M)) == len(re.findall(r'^END ', source, re.M))
    assert len(blocks) == len(re.findall(r'^Time\(s\)', source, re.M))
    runs = [['Compiler', 'Mode', 'Task depth', 'Threads', 'Repeat', 'Result', 'Runtime (s)', 'Job ID', 'Source line']]
    groups = defaultdict(list)
    keys = set()
    for block in blocks:
        label, body, end = block.groups()
        assert label == end
        fields = dict(re.findall(r'(\w+)=(\d+)', label))
        depth = int(fields['depth']) if 'depth' in fields else None
        threads, repeat = int(fields['threads']), int(fields['repeat'])
        key = (depth, threads, repeat)
        assert key not in keys
        keys.add(key)
        if depth is not None:
            assert int(re.search(r'^Task depth = (\d+)', body, re.M)[1]) == depth
        result = float(re.search(r'^Result = (\S+)', body, re.M)[1])
        runtime = float(re.search(r'^Time\(s\) = (\S+)', body, re.M)[1])
        assert runtime > 0
        groups[depth, threads].append((repeat, runtime, result))
        runs.append([family, 'No cutoff' if depth is None else 'Depth cutoff', depth, threads, repeat, result, runtime, job, source.count('\n', 0, block.start()) + 1])
    summary = [['Task depth', 'Threads', 'Runs', 'Repeat 1 (s)', 'Repeat 2 (s)', 'Repeat 3 (s)', 'Mean (s)', 'Median (s)', 'Min (s)', 'Max (s)', 'Sample std dev (s)', 'Speedup (median)', 'Efficiency (median)', 'Min result', 'Max result']]
    for (depth, threads), entries in sorted(groups.items(), key=lambda pair: (-1 if pair[0][0] is None else pair[0][0], pair[0][1])):
        ordered = sorted(entries)
        assert [r for r, _, _ in ordered] == [1, 2, 3]
        values = [t for _, t, _ in ordered]
        results = [v for _, _, v in ordered]
        median = statistics.median(values)
        baseline = statistics.median(t for _, t, _ in groups[depth, 1])
        summary.append([depth, threads, len(values), *values, statistics.mean(values), median, min(values), max(values), statistics.stdev(values), baseline / median, baseline / median / threads, min(results), max(results)])
    threads = sorted({t for _, t in groups})
    depths = sorted({d for d, _ in groups}, key=lambda d: -1 if d is None else d)
    assert threads == [1, 2, 4, 6, 12, 24, 36]
    assert len(groups) == len(threads) * len(depths)
    matrix = [['Task depth / median runtime (s)', *[f'{t} thread(s)' for t in threads]]]
    for d in depths:
        matrix.append(['No cutoff' if d is None else d, *[statistics.median(t for _, t, _ in groups[d, n]) for n in threads]])
    metadata = [['Field', 'Value'], ['Source log', str(log)], ['Compiler family', family], ['Compiler version', compiler], ['Job ID', job], ['Allocated CPUs', cpus], ['Parsed runs', len(blocks)], ['Thread counts', ', '.join(map(str, threads))], ['Task depths', ', '.join(map(str, depths)) if depths != [None] else 'No cutoff'], ['Timing units', 'Seconds'], ['Repeat aggregation', 'Arithmetic mean, median, min, max, sample standard deviation'], ['Speedup definition', 'Median one-thread runtime / median runtime, within the same log and depth'], ['Efficiency definition', 'Speedup / thread count; displayed as a percentage'], ['No-cutoff depth cells', 'Blank; no numerical cutoff is inferred'], ['Result precision', 'Values copied from log; printed precision does not prove numerical correctness'], ['Source code context', 'Current solver1.c supports TASK_DEPTH; historical no-cutoff runs are labelled from their logs.'], ['Validation', 'Every BEGIN/END pair, depth, repeat, result, and timing parsed and checked.']]
    sheets = [('Runs', runs, {6: 4, 7: 2}), ('Summary', summary, {**{i: 2 for i in range(4, 13)}, 13: 3, 14: 4, 15: 4}), ('Timing Matrix', matrix, {i: 2 for i in range(2, len(threads) + 2)}), ('Metadata', metadata, {}), ('Source Log', [['Line', 'Log text'], *[[i, line] for i, line in enumerate(source.splitlines(), 1)]], {})]
    output = log.with_suffix('.xlsx')
    write_workbook(output, sheets)
    # Reopen the actual output and verify XML, relationships, and cell values.
    with ZipFile(output) as z:
        assert z.testzip() is None
        for name in z.namelist():
            ET.fromstring(z.read(name))
        for i, (_, expected, _) in enumerate(sheets, 1):
            root = ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'))
            actual = root.findall(f'{{{NS}}}sheetData/{{{NS}}}row')
            assert len(actual) == len(expected)
            for row, values in zip(actual, expected):
                cells = {c.attrib['r']: c for c in row}
                for c, value in enumerate(values, 1):
                    if value is None:
                        continue
                    cell = cells[f'{column(c)}{row.attrib["r"]}']
                    if isinstance(value, (float, int)):
                        assert float(cell.find(f'{{{NS}}}v').text) == value
                    else:
                        assert ''.join(cell.itertext()) == str(value)
    print(f'{output.name}: {len(blocks)} runs; {len(groups)} summary rows; 5 sheets; validated')


if __name__ == '__main__':
    for path in sorted(DIRECTORY.glob('*.out')):
        export(path)
