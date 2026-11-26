"""Assemble SIMULINK_INVENTORY.md from a hand-written template and tables generated
from the extracted model data.

Usage: python3 -I gen_inventory.py <work_dir>
Template placeholders: {{B_TABLES}}, {{C_TABLES}}, {{CODE:<model>:<chart id>}},
{{CHART76}}, {{FILE:<relative path under out/>}}, {{SLIDE_NAME_DIFF}}
"""
import sys, os, json, re, subprocess
import xml.etree.ElementTree as ET

W = sys.argv[1]
OUT = os.path.join(W, 'out')
X = os.path.join(W, 'x')

DEFAULTS = {
    'Constant': [('Value', '1'), ('SampleTime', 'inf')],
    'Integrator': [('InitialCondition', '0'), ('ExternalReset', 'none'), ('LimitOutput', 'off (no upper/lower limit)')],
    'Switch': [('Threshold', '0')],
    'UniformRandomNumber': [('Minimum', '-1'), ('Maximum', '1'), ('Seed', '0'), ('SampleTime', '0.1')],
    'Gain': [('Gain', '1')],
    'Goto': [('GotoTag', 'A'), ('TagVisibility', 'local')],
    'From': [('GotoTag', 'A')],
    'RateTransition': [('Integrity', 'on'), ('Deterministic', 'on'), ('InitialCondition', '0')],
    'MultiPortSwitch': [('DataPortForDefault', 'Last data port')],
    'Product': [('Inputs', '2 (both multiplied)')],
    'ToWorkspace': [('Decimation', '1')],
    'Sin': [('Amplitude', '1'), ('Bias', '0'), ('Frequency', '1 rad/s'), ('Phase', '0')],
}
HIDE = {'NameLocation', 'PortSchema', 'LibrarySourceProduct', 'ErrorFcn', 'PermitHierarchicalResolution',
        'SourceProductName', 'SFunctionDeploymentMode', 'EnableBusSupport', 'SFcnIsStateOwnerBlock', 'FixptAsFi',
        'InputSameDT', 'SaturateOnIntegerOverflow', 'RndMeth', 'DiagnosticForDefault', 'Tag', 'FunctionName'}


def esc(s):
    return str(s).replace('|', '\\|').replace('\n', ' ')


def kind(b):
    src = b['params'].get('SourceBlock')
    t = b['type']
    if src:
        return 'library block `%s`' % src.replace('\n', ' ')
    if t == 'SubSystem':
        sf = b['params'].get('SFBlockType')
        return 'SubSystem (%s)' % ('Stateflow ' + sf if sf == 'Chart' else sf) if sf else 'SubSystem'
    return t


def b_tables(model):
    d = json.load(open(os.path.join(OUT, model + '.json')))
    o = []
    for s in d:
        o.append('\n#### System `%s` (%d blocks, %d connections; file `simulink/systems/%s.xml`)\n' % (s['path'], len(s['blocks']), len(s['lines']), s['file']))
        o.append('| Block name | SID | Kind | Ports (in/out/physical) | Commented out |')
        o.append('|---|---|---|---|---|')
        for b in sorted(s['blocks'], key=lambda b: (b['type'], b['name'])):
            pc = b.get('portcounts', {})
            ports = ', '.join('%s=%s' % kv for kv in pc.items()) if pc else '(default for the block type)'
            o.append('| %s | %s | %s | %s | %s |' % (esc(b['name'].strip() or b['name']), b['sid'], esc(kind(b)), ports, 'YES' if b['params'].get('Commented') == 'on' else ''))
        o.append('\nConnections (source block[SID]:port -> destination block[SID]:port):\n')
        o.append('```')
        for l in s['lines']:
            if l['src'] == 'PHYSICAL NODE':
                o.append('PHYSICAL NODE (undirected Simscape connection): %s' % l['dst'])
            else:
                o.append('%s -> %s%s' % (l['src'], l['dst'], ('    [signal name "%s"]' % l['name']) if l['name'] else ''))
        o.append('```')
        if s['annotations']:
            o.append('\nText annotations on the canvas: ' + '; '.join('"%s"' % esc(a) for a in s['annotations']))
    return '\n'.join(o)


def c_tables(model):
    d = json.load(open(os.path.join(OUT, model + '.json')))
    o = []
    for s in d:
        rows = []
        for b in sorted(s['blocks'], key=lambda b: (b['type'], b['name'])):
            if b['type'] in ('Inport', 'Outport', 'Terminator', 'Demux', 'S-Function'):
                continue
            items = []
            stored = dict(b['params'])
            for k, v in stored.items():
                if k in HIDE or k in ('SourceBlock', 'SourceType', 'Commented', 'SFBlockType', 'TreatAsAtomicUnit', 'NumInputPorts'):
                    continue
                if k.startswith('Scope.') and k != 'Scope.LineNames':
                    continue
                items.append('%s = `%s`' % (k, esc(v)))
            for k, v in DEFAULTS.get(b['type'], []):
                if k not in stored:
                    items.append('%s = `%s` *(default, not stored)*' % (k, v))
            inst = b['instance']
            skip_suffix = ('_conf',)
            for k, v in inst.items():
                if k.endswith(skip_suffix) or k in ('SourceFile', 'ComponentPath'):
                    continue
                if k.endswith('_unit'):
                    continue
                unit = inst.get(k + '_unit')
                items.append('%s = `%s`%s' % (k, esc(v), (' [%s]' % unit) if unit and unit != '1' else ''))
            for ld in b['linkdata']:
                for k, v in ld['params'].items():
                    items.append('inner block `%s`: %s = `%s` (overrides the library value)' % (ld['block'], k, v))
            for pk, pv in b['ports'].items():
                if 'Name' in pv:
                    items.append('output signal name `%s`' % pv['Name'])
            if not items:
                continue
            rows.append('| %s | %s | %s |' % (esc(b['name'].strip()), esc(kind(b)), '; '.join(items)))
        if rows:
            o.append('\n#### Parameters in system `%s`\n' % s['path'])
            o.append('| Block | Kind | Parameters |')
            o.append('|---|---|---|')
            o.extend(rows)
    return '\n'.join(o)


def chart_file(model, cid):
    return os.path.join(X, model, 'simulink', 'stateflow', 'chart_%s.xml' % cid)


def code(model, cid):
    r = ET.parse(chart_file(model, cid)).getroot()
    for p in r.iter('P'):
        if p.get('Name') == 'script':
            return '```matlab\n' + (p.text or '').rstrip('\n') + '\n```'
    return '(no script found)'


def chart_states(model, cid):
    r = ET.parse(chart_file(model, cid)).getroot()
    kids = r.find('Children')
    names = {}
    o = []
    for st in kids.iter('state'):
        lbl = st.find("P[@Name='labelString']").text or ''
        names[st.get('SSID')] = lbl.split('\n')[0].strip()
    o.append('States (label text verbatim; the first line is the state name):\n')
    for st in kids.iter('state'):
        lbl = st.find("P[@Name='labelString']").text or ''
        o.append('State SSID %s:\n```\n%s\n```' % (st.get('SSID'), lbl.rstrip('\n')))
    o.append('\nData:\n')
    o.append('| Name | Scope | Type | Initial value |')
    o.append('|---|---|---|---|')
    for dt in kids.iter('data'):
        info = {}
        for p in dt.iter('P'):
            info.setdefault(p.get('Name'), p.text)
        o.append('| %s | %s | %s | %s |' % (dt.get('name'), info.get('scope'), info.get('dataType'), info.get('initialValue', '(none stored)')))
    o.append('\nTransitions (label verbatim; "order" is the evaluation order among the transitions leaving the same state):\n')
    o.append('| SSID | From | To | Order | Label |')
    o.append('|---|---|---|---|---|')
    for tr in kids.iter('transition'):
        s = tr.find("src/P[@Name='SSID']")
        dd = tr.find("dst/P[@Name='SSID']")
        lab = (tr.find("P[@Name='labelString']").text or '').replace('\n', ' ')
        o.append('| %s | %s | %s | %s | `%s` |' % (tr.get('SSID'), names.get(s.text) if s is not None else '(default transition, taken at start)', names.get(dd.text) if dd is not None else '?', tr.find("P[@Name='executionOrder']").text, lab))
    return '\n'.join(o)


def slide_name_diff():
    def load(fn):
        d = json.load(open(fn)); model = d[0]['path']; blocks = {}
        for s in d:
            sp = s['path'][len(model):] or '/'
            for b in s['blocks']:
                p = {'BlockType': b['type']}
                for k, v in b['params'].items():
                    if k in ('PortSchema', 'LibrarySourceProduct', 'NameLocation'):
                        continue
                    p[k] = v
                for k, v in b['instance'].items():
                    p['I.' + k] = v
                blocks.setdefault(b['name'].replace('\n', ' '), []).append((sp, p))
        return blocks
    ba = load(os.path.join(OUT, 'mine_pump_system_GA.json'))
    bb = load(os.path.join(OUT, 'mine_pump_system_slide.json'))
    o = ['Blocks (matched by name, ignoring which subsystem they sit in) present only in mine_pump_system_GA:']
    for n in sorted(set(ba) - set(bb)):
        for sp, p in ba[n]:
            o.append('  - %s | %s | %s' % (sp, n, {k: v for k, v in p.items() if len(str(v)) < 120}))
    o.append('\nBlocks present only in mine_pump_system_slide:')
    for n in sorted(set(bb) - set(ba)):
        for sp, p in bb[n]:
            o.append('  + %s | %s | %s' % (sp, n, {k: v for k, v in p.items() if len(str(v)) < 120}))
    o.append('\nBlocks with the same name: moved to another subsystem and/or changed parameters:')
    for n in sorted(set(ba) & set(bb)):
        if len(ba[n]) != 1 or len(bb[n]) != 1:
            continue
        (spa, pa), (spb, pb) = ba[n][0], bb[n][0]
        ds = [(k, pa.get(k, '(default)'), pb.get(k, '(default)')) for k in sorted(set(pa) | set(pb)) if pa.get(k) != pb.get(k)]
        if ds or spa != spb:
            o.append('  * %s : GA in %s -> slide in %s' % (n, spa, spb))
            for k, va, vb in ds:
                o.append('       %s: GA=%r | slide=%r' % (k, str(va)[:150], str(vb)[:150]))
    return '\n'.join(o)


def main():
    t = open(os.path.join(W, 'scripts', 'template.md')).read()
    t = t.replace('{{B_TABLES}}', b_tables('mine_pump_system_GA'))
    t = t.replace('{{C_TABLES}}', c_tables('mine_pump_system_GA'))
    t = re.sub(r'\{\{CODE:([\w]+):(\d+)\}\}', lambda m: code(m.group(1), m.group(2)), t)
    t = re.sub(r'\{\{CHART:([\w]+):(\d+)\}\}', lambda m: chart_states(m.group(1), m.group(2)), t)
    t = t.replace('{{SLIDE_NAME_DIFF}}', '```\n' + slide_name_diff() + '\n```')

    def infile(m):
        txt = open(os.path.join(OUT, m.group(1))).read().rstrip('\n')
        lines = [(l[:420] + ' ...[cut]') if len(l) > 420 else l for l in txt.split('\n')]
        return '```\n' + '\n'.join(lines) + '\n```'
    t = re.sub(r'\{\{FILE:([^}]+)\}\}', infile, t)
    left = re.findall(r'\{\{[^}]*\}\}', t)
    if left:
        print('UNRESOLVED placeholders:', left)
    dst = os.path.join(W, 'SIMULINK_INVENTORY.md')
    open(dst, 'w').write(t)
    print(dst, len(t), 'characters,', t.count('\n') + 1, 'lines,', len(t.split()), 'words')


main()
