"""Print Stateflow charts / MATLAB Function blocks of an unzipped .slx folder.

Usage: python3 -I sf.py <unzipped_model_dir> <out_file>
"""
import sys, os, glob
import xml.etree.ElementTree as ET

SKIP = {'position', 'fontSize', 'subviewer', 'labelPosition', 'midPoint', 'dataLimits', 'drawStyle',
        'windowPosition', 'viewLimits', 'stateColor', 'stateLabelColor', 'transitionColor',
        'transitionLabelColor', 'junctionColor', 'chartColor', 'screen', 'viewObj', 'zoomFactor',
        'intersection', 'stampAngle', 'arrowSize', 'chartFileNumber'}


def text(el):
    return el.text if el is not None and el.text is not None else ''


def main():
    base, outfn = sys.argv[1], sys.argv[2]
    out = open(outfn, 'w')
    sfdir = os.path.join(base, 'simulink', 'stateflow')
    single = os.path.join(base, 'simulink', 'stateflow.xml')
    files = sorted(glob.glob(os.path.join(sfdir, 'chart_*.xml')))
    mach = os.path.join(sfdir, 'machine.xml')
    if os.path.exists(mach):
        out.write('--- machine.xml instances ---\n')
        r = ET.parse(mach).getroot()
        for inst in r.iter('instance'):
            out.write('  instance %s\n' % {p.get('Name'): p.text for p in inst.findall('P')})
    if os.path.exists(single):
        files.append(single)
    for fn in files:
        r = ET.parse(fn).getroot()
        charts = [r] if r.tag == 'chart' else list(r.iter('chart'))
        for ch in charts:
            out.write('\n' + '#' * 100 + '\nCHART id=%s file=%s\n' % (ch.get('id'), os.path.basename(fn)))
            for p in ch.findall('P'):
                if p.get('Name') not in SKIP:
                    out.write('  chart.%s = %s\n' % (p.get('Name'), text(p)))
            for sub in ch.findall('eml'):
                for p in sub.findall('P'):
                    out.write('  chart.eml.%s = %s\n' % (p.get('Name'), text(p)))
            kids = ch.find('Children')
            if kids is None:
                continue
            names = {}
            for st in kids.iter('state'):
                lbl = text(st.find("P[@Name='labelString']"))
                names[st.get('SSID')] = lbl.split('\n')[0].strip()
            for st in kids.iter('state'):
                out.write('\n  STATE SSID=%s\n' % st.get('SSID'))
                for p in st.findall('P'):
                    if p.get('Name') in SKIP:
                        continue
                    if p.get('Name') == 'labelString':
                        out.write('    label (verbatim):\n')
                        for l in text(p).split('\n'):
                            out.write('      | %s\n' % l)
                    else:
                        out.write('    %s = %s\n' % (p.get('Name'), text(p)))
                eml = st.find('eml')
                if eml is not None:
                    for p in eml.findall('P'):
                        if p.get('Name') == 'script':
                            out.write('    eml.script (verbatim):\n')
                            for i, l in enumerate(text(p).split('\n'), 1):
                                out.write('      %4d| %s\n' % (i, l))
                        else:
                            out.write('    eml.%s = %s\n' % (p.get('Name'), text(p)))
            for d in kids.iter('data'):
                info = {'name': d.get('name'), 'SSID': d.get('SSID')}
                for p in d.iter('P'):
                    if p.get('Name') in ('scope', 'initialValue', 'dataType', 'size', 'primitive', 'method', 'name'):
                        info.setdefault(p.get('Name'), text(p))
                out.write('  DATA %s\n' % info)
            for e in kids.iter('event'):
                out.write('  EVENT %s %s\n' % (e.get('name'), {p.get('Name'): text(p) for p in e.findall('P')}))
            for j in kids.iter('junction'):
                out.write('  JUNCTION SSID=%s %s\n' % (j.get('SSID'), {p.get('Name'): text(p) for p in j.findall('P') if p.get('Name') not in SKIP}))
            for tr in kids.iter('transition'):
                s = tr.find("src/P[@Name='SSID']")
                d = tr.find("dst/P[@Name='SSID']")
                sid = text(s) if s is not None else None
                did = text(d) if d is not None else None
                out.write('  TRANSITION SSID=%s  %s -> %s  order=%s\n' % (
                    tr.get('SSID'),
                    ('%s(%s)' % (names.get(sid, 'junction?'), sid)) if sid else '(default transition)',
                    ('%s(%s)' % (names.get(did, 'junction?'), did)) if did else '?',
                    text(tr.find("P[@Name='executionOrder']"))))
                for l in text(tr.find("P[@Name='labelString']")).split('\n'):
                    out.write('      | %s\n' % l)
    out.close()


main()
