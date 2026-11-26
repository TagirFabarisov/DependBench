"""Walk an unzipped .slx folder and write block and connection tables.

Usage: python3 -I walk.py <unzipped_model_dir> <out_prefix>
Writes <out_prefix>.json (machine readable) and <out_prefix>.txt (readable).
"""
import sys, os, json, re
import xml.etree.ElementTree as ET

COSMETIC = {
    'Position', 'ZOrder', 'BlockRotation', 'BlockMirror', 'BackgroundColor',
    'ForegroundColor', 'ShowName', 'NamePlacement', 'FontSize', 'FontName',
    'FontWeight', 'FontAngle', 'DropShadow', 'HideAutomaticName', 'Location',
    'Open', 'ZoomFactor', 'ReportName', 'SIDHighWatermark', 'IconShape',
    'ContentPreviewEnabled', 'Points', 'Labels', 'PortBlocksUseCompactNotation',
    'ScrollOffset', 'ModelBrowserVisibility', 'ModelBrowserWidth',
    'ScreenColor', 'PaperOrientation', 'PaperPositionMode', 'PaperType',
    'PaperUnits', 'TiledPaperMargins', 'TiledPageScale', 'ShowPageBoundaries',
    'SimulinkSubDomain', 'IconDisplay', 'ShowPortLabels', 'Ports',
    'RTWMemSecFuncInitTerm', 'RTWMemSecFuncExecute', 'RTWMemSecDataConstants',
    'RTWMemSecDataInternal', 'RTWMemSecDataParameters',
    'InternalSimscapePortConfiguration', 'SscBlockScalableBuild',
    'ComponentVariants', 'ComponentVariantNames', 'LibraryVersion',
    'SimscapeInstrumentationVariables', 'SimscapeInstrumentationLogging',
    'LogSimulationData', 'SchemaVersion', 'ClassName', 'Floating',
}


def short(v, n=400):
    if v is None:
        return ''
    v = v.strip()
    if len(v) > n:
        return v[:n] + ' ...[%d chars]' % len(v)
    return v


def read_system(base, ref, path, out):
    fn = os.path.join(base, 'simulink', 'systems', ref + '.xml')
    root = ET.parse(fn).getroot()
    sysinfo = {'path': path, 'file': ref, 'blocks': [], 'lines': [], 'annotations': []}
    out.append(sysinfo)
    sid2name = {}
    children = []
    for b in root.findall('Block'):
        d = {
            'name': b.get('Name'), 'sid': b.get('SID'), 'type': b.get('BlockType'),
            'params': {}, 'instance': {}, 'mask': {}, 'ports': {}, 'linkdata': [],
        }
        sid2name[d['sid']] = d['name']
        pc = b.find('PortCounts')
        if pc is not None:
            d['portcounts'] = dict(pc.attrib)
        for p in b.findall('P'):
            n = p.get('Name')
            if n in COSMETIC:
                continue
            if n == 'ScopeSpecificationString':
                txt = p.text or ''
                m = re.search(r"'DataLoggingVariableName','([^']*)'", txt)
                d['params']['Scope.DataLoggingVariableName'] = m.group(1) if m else ''
                m = re.search(r"'LineNames',\{\{([^}]*)\}\}", txt)
                d['params']['Scope.LineNames'] = m.group(1) if m else ''
                for key in ('DataLogging', 'DataLoggingSaveFormat', 'DataLoggingLimitDataPoints', 'DataLoggingMaxPoints', 'DataLoggingDecimation', 'DataLoggingDecimateData'):
                    m = re.search(r"'%s',([^,)]*)" % key, txt)
                    if m:
                        d['params']['Scope.' + key] = m.group(1)
                continue
            d['params'][n] = p.text if p.text is not None else (('Ref=' + p.get('Ref')) if p.get('Ref') else '')
        inst = b.find('InstanceData')
        if inst is not None:
            for p in inst.findall('P'):
                n = p.get('Name')
                if n in COSMETIC:
                    continue
                d['instance'][n] = p.text if p.text is not None else (('Ref=' + p.get('Ref')) if p.get('Ref') else '')
        ld = b.find('LinkData')
        if ld is not None:
            for dp in ld.findall('DialogParameters'):
                d['linkdata'].append({'block': dp.get('BlockName'), 'params': {p.get('Name'): p.text for p in dp.findall('P')}})
        pp = b.find('PortProperties')
        if pp is not None:
            for port in pp.findall('Port'):
                key = '%s:%s' % (port.get('Type'), port.get('Index'))
                d['ports'][key] = {p.get('Name'): p.text for p in port.findall('P')}
        for port in b.findall('Port'):
            pn = port.find("P[@Name='PortNumber']")
            key = 'outport:%s' % (pn.text if pn is not None else '1')
            d['ports'][key] = {p.get('Name'): p.text for p in port.findall('P')}
        m = b.find('Mask')
        if m is not None:
            mk = {}
            for ch in m:
                if ch.tag == 'MaskParameter':
                    val = ch.find('Value')
                    prm = ch.find('Prompt')
                    mk.setdefault('parameters', []).append({
                        'name': ch.get('Name'), 'type': ch.get('Type'),
                        'prompt': prm.text if prm is not None else '',
                        'value': val.text if val is not None else '',
                        'options': [o.text for o in ch.findall('TypeOptions/Option')],
                        'callback': (ch.find('Callback').text if ch.find('Callback') is not None else ''),
                    })
                elif ch.tag in ('Display', 'Initialization', 'Description', 'Type', 'Help'):
                    mk[ch.tag] = ch.text
            d['mask'] = mk
        sub = b.find('System')
        if sub is not None and sub.get('Ref'):
            d['system_ref'] = sub.get('Ref')
            children.append((sub.get('Ref'), path + '/' + d['name'].replace('\n', ' ')))
        sysinfo['blocks'].append(d)

    def ep(s):
        # e.g. "84#out:1" or "3#lconn:1"
        m = re.match(r'([\d:]+)#(\w+):(\d+)', s)
        if not m:
            return s
        return '%s[%s]:%s%s' % (sid2name.get(m.group(1), '?').replace('\n', ' '), m.group(1), m.group(2), m.group(3))

    def walk_line(el, src, name, acc):
        dst = el.find("P[@Name='Dst']")
        if dst is not None:
            acc.append((src, ep(dst.text), name))
        for br in el.findall('Branch'):
            walk_line(br, src, name, acc)

    for ln in root.findall('Line'):
        namep = ln.find("P[@Name='Name']")
        name = namep.text if namep is not None else ''
        extra = {p.get('Name'): p.text for p in ln.findall('P') if p.get('Name') not in ('Src', 'Dst', 'Name', 'Points', 'ZOrder', 'Labels')}
        if ln.get('LineType') == 'Connection':
            # physical (Simscape) connection: an undirected node joining all listed ports
            ends = [ep(p.text) for p in ln.iter('P') if p.get('Name') in ('Src', 'Dst')]
            sysinfo['lines'].append({'src': 'PHYSICAL NODE', 'dst': ' -- '.join(ends) if len(ends) > 1 else ends[0] + ' -- (open end, nothing attached)', 'name': name, 'extra': extra})
            continue
        srcp = ln.find("P[@Name='Src']")
        src = ep(srcp.text) if srcp is not None else '(no source)'
        acc = []
        walk_line(ln, src, name, acc)
        if not acc:
            acc.append((src, '(unconnected)', name))
        for a in acc:
            sysinfo['lines'].append({'src': a[0], 'dst': a[1], 'name': a[2], 'extra': extra})
    for an in root.findall('Annotation'):
        t = an.find("P[@Name='Name']")
        sysinfo['annotations'].append(t.text if t is not None else '')
    for ref, p in children:
        read_system(base, ref, p, out)


def main():
    base, prefix = sys.argv[1], sys.argv[2]
    model = os.path.basename(base.rstrip('/'))
    out = []
    read_system(base, 'system_root', model, out)
    with open(prefix + '.json', 'w') as f:
        json.dump(out, f, indent=1)
    with open(prefix + '.txt', 'w') as f:
        for s in out:
            f.write('\n' + '=' * 100 + '\nSYSTEM %s   (file %s.xml; %d blocks, %d connections)\n' % (s['path'], s['file'], len(s['blocks']), len(s['lines'])) + '=' * 100 + '\n')
            for b in sorted(s['blocks'], key=lambda b: (b['type'], b['name'])):
                src = b['params'].get('SourceBlock', '')
                f.write('\n[%s] %s  SID=%s  type=%s%s  ports=%s\n' % (
                    s['path'], b['name'].replace('\n', ' '), b['sid'], b['type'],
                    ('  lib=' + src.replace('\n', ' ')) if src else '', b.get('portcounts', {})))
                for k, v in b['params'].items():
                    if k in ('SourceBlock',):
                        continue
                    f.write('    P  %s = %s\n' % (k, short(v, 2000)))
                for k, v in b['instance'].items():
                    f.write('    I  %s = %s\n' % (k, short(v, 2000)))
                for ld in b['linkdata']:
                    f.write('    LinkData[%s] %s\n' % (ld['block'], ld['params']))
                for k, v in b['ports'].items():
                    f.write('    Port %s %s\n' % (k, v))
                if b['mask']:
                    for k, v in b['mask'].items():
                        if k == 'parameters':
                            for mp in v:
                                f.write('    MaskParam %s (%s) prompt=%r value=%r options=%s callback=%r\n' % (mp['name'], mp['type'], mp['prompt'], mp['value'], mp['options'], mp['callback']))
                        else:
                            f.write('    Mask.%s = %s\n' % (k, short(v, 3000)))
            f.write('\n-- connections --\n')
            for l in s['lines']:
                f.write('  %s %s %s%s%s\n' % (l['src'], ':' if l['src'] == 'PHYSICAL NODE' else '->', l['dst'], ('   name="%s"' % l['name']) if l['name'] else '', ('   %s' % l['extra']) if l['extra'] else ''))
            if s['annotations']:
                f.write('\n-- annotations --\n')
                for a in s['annotations']:
                    f.write('  %s\n' % short(a, 1500))


main()
