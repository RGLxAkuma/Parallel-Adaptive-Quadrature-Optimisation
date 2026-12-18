"""Export final single-queue and work-stealing logs using the solver1 Excel format."""
from collections import defaultdict
from pathlib import Path
import re
import statistics
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from export_solver1_logs import NS, column, write_workbook

ROOT = Path(__file__).resolve().parent / 'Solver 2 Logs'


def export(log, implementation):
    source = log.read_text(encoding='utf-8-sig')
    compiler = re.search(r'^Compiler:\s*\n([^\n]+)', source, re.M)[1].strip()
    if compiler.startswith('gcc'):
        family = 'GNU'
    else:
        assert compiler.startswith('Cray clang'), compiler
        family = 'Cray'
    job = int(re.search(r'^Job ID:\s*(\d+)', source, re.M)[1])
    cpus = int(re.search(r'^Allocated CPUs:\s*(\d+)', source, re.M)[1])
    banner = re.search(r'^Solver_2[^\n]+', source, re.M)[0]
    banner_family = re.search(r'with (Cray|GNU)', banner)[1]
    compiler_note = ('Banner agrees with compiler output.' if family == banner_family else
                     f'Banner says {banner_family}, but compiler output identifies {family}; compiler output is used.')
    blocks = list(re.finditer(r'^BEGIN ([^\n]+)\n(.*?)^END ([^\n]+)$', source, re.M | re.S))
    assert len(blocks) == len(re.findall(r'^BEGIN ', source, re.M)) == len(re.findall(r'^END ', source, re.M))
    assert len(blocks) == len(re.findall(r'^Time\(s\)', source, re.M))
    runs = [['Compiler', 'Implementation', 'Threads', 'Repeat', 'Result', 'Runtime (s)', 'Job ID', 'Source line']]
    groups = defaultdict(list)
    seen = set()
    for block in blocks:
        label, body, end = block.groups()
        assert label == end
        fields = dict(re.findall(r'(\w+)=(\d+)', label))
        threads, repeat = int(fields['threads']), int(fields['repeat'])
        assert (threads, repeat) not in seen
        seen.add((threads, repeat))
        assert len(re.findall(r'^Result = ', body, re.M)) == 1
        assert len(re.findall(r'^Time\(s\) = ', body, re.M)) == 1
        result = float(re.search(r'^Result = (\S+)', body, re.M)[1])
        runtime = float(re.search(r'^Time\(s\) = (\S+)', body, re.M)[1])
        assert runtime > 0
        groups[threads].append((repeat, runtime, result))
        runs.append([family, implementation, threads, repeat, result, runtime, job, source.count('\n', 0, block.start()) + 1])
    threads = sorted(groups)
    assert threads == [1, 2, 4, 6, 12, 24, 36]
    baseline = statistics.median(t for _, t, _ in groups[1])
    summary = [['Threads', 'Runs', 'Repeat 1 (s)', 'Repeat 2 (s)', 'Repeat 3 (s)', 'Mean (s)', 'Median (s)', 'Min (s)', 'Max (s)', 'Sample std dev (s)', 'Speedup (median)', 'Efficiency (median)', 'Min result', 'Max result']]
    for thread_count in threads:
        entries = sorted(groups[thread_count])
        assert [r for r, _, _ in entries] == [1, 2, 3]
        values = [t for _, t, _ in entries]
        results = [v for _, _, v in entries]
        median = statistics.median(values)
        summary.append([thread_count, len(values), *values, statistics.mean(values), median, min(values), max(values), statistics.stdev(values), baseline / median, baseline / median / thread_count, min(results), max(results)])
    matrix = [['Implementation / median runtime (s)', *[f'{t} thread(s)' for t in threads]],
              [implementation, *[statistics.median(t for _, t, _ in groups[n]) for n in threads]]]
    metadata = [['Field', 'Value'], ['Source log', str(log)], ['Solver', 'solver2'], ['Implementation', implementation], ['Compiler family', family], ['Compiler version', compiler], ['Original banner', banner], ['Compiler label check', compiler_note], ['Job ID', job], ['Allocated CPUs', cpus], ['Parsed runs', len(blocks)], ['Thread counts', ', '.join(map(str, threads))], ['Timing units', 'Seconds'], ['Repeat aggregation', 'Arithmetic mean, median, min, max, sample standard deviation'], ['Speedup definition', 'Median one-thread runtime / median runtime, within this log'], ['Efficiency definition', 'Speedup / thread count; displayed as a percentage'], ['Result precision', 'Copied from log; printed precision does not prove numerical correctness'], ['Validation', 'All BEGIN/END labels, repeats, results, and timings checked; all required thread counts present.']]
    sheets = [('Runs', runs, {5: 4, 6: 2}), ('Summary', summary, {**{i: 2 for i in range(3, 12)}, 12: 3, 13: 4, 14: 4}), ('Timing Matrix', matrix, {i: 2 for i in range(2, len(threads) + 2)}), ('Metadata', metadata, {}), ('Source Log', [['Line', 'Log text'], *[[i, line] for i, line in enumerate(source.splitlines(), 1)]], {})]
    output = log.with_suffix('.xlsx')
    write_workbook(output, sheets)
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
                    cell = cells[f'{column(c)}{row.attrib["r"]}']
                    if isinstance(value, (float, int)):
                        assert float(cell.find(f'{{{NS}}}v').text) == value
                    else:
                        assert ''.join(cell.itertext()) == str(value)
    print(f'{output.relative_to(ROOT)}: {family}; {len(blocks)} runs; 7 summary rows; 5 sheets; validated')
    if family != banner_family:
        print(f'  Metadata note: {compiler_note}')


if __name__ == '__main__':
    for folder, implementation in [('Parallel (Single Queue)', 'Single Queue'), ('Parallel(Work Stealing)', 'Work Stealing')]:
        for path in sorted((ROOT / folder / 'Final').glob('*.out')):
            export(path, implementation)
