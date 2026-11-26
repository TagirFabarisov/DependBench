"""Mechanical comparison of two extracted models (JSON written by walk.py).

Usage: python3 -I diffmodels.py <a.json> <b.json>   (reports B relative to A)
Blocks are matched by (subsystem path without model name, block name).
"""
import sys, json


def load(fn):
    d = json.load(open(fn))
    model = d[0]['path']
    blocks, lines = {}, set()
    for s in d:
        sp = s['path'][len(model):] or '/'
        for b in s['blocks']:
            key = (sp, b['name'].replace('\n', ' '))
            p = {}
            p['BlockType'] = b['type']
            for k, v in b['params'].items():
                if k in ('PortSchema', 'LibrarySourceProduct', 'NameLocation', 'UserData', 'UserDataPersistent'):
                    continue
                p[k] = v
            for k, v in b['instance'].items():
                p['I.' + k] = v
            for ld in b['linkdata']:
                for k, v in ld['params'].items():
                    p['Link.%s.%s' % (ld['block'], k)] = v
            if b.get('portcounts'):
                p['PortCounts'] = json.dumps(b['portcounts'], sort_keys=True)
            blocks[key] = p
        for l in s['lines']:
            import re
            strip = lambda x: re.sub(r'\[[\d:]+\]', '', x)
            lines.add((sp, strip(l['src']), strip(l['dst']), l['name'] or ''))
    return model, blocks, lines


def main():
    ma, ba, la = load(sys.argv[1])
    mb, bb, lb = load(sys.argv[2])
    print('### %s  versus  %s' % (mb, ma))
    only_a = sorted(set(ba) - set(bb))
    only_b = sorted(set(bb) - set(ba))
    print('\nBlocks only in %s (%d):' % (ma, len(only_a)))
    for k in only_a:
        extra = {x: y for x, y in ba[k].items() if x not in ('PortCounts',) and len(str(y)) < 200}
        print('  - %s | %s | %s' % (k[0], k[1], extra))
    print('\nBlocks only in %s (%d):' % (mb, len(only_b)))
    for k in only_b:
        extra = {x: y for x, y in bb[k].items() if x not in ('PortCounts',) and len(str(y)) < 200}
        print('  + %s | %s | %s' % (k[0], k[1], extra))
    print('\nBlocks in both with different parameters:')
    for k in sorted(set(ba) & set(bb)):
        pa, pb = ba[k], bb[k]
        ds = []
        for name in sorted(set(pa) | set(pb)):
            va, vb = pa.get(name, '(not stored = default)'), pb.get(name, '(not stored = default)')
            if va != vb:
                va, vb = str(va), str(vb)
                if len(va) > 160:
                    va = va[:160] + '...'
                if len(vb) > 160:
                    vb = vb[:160] + '...'
                ds.append('      %s: %s = %r   |   %s = %r' % (name, ma, va, mb, vb))
        if ds:
            print('  * %s | %s' % k)
            print('\n'.join(ds))
    print('\nConnections only in %s (%d):' % (ma, len(la - lb)))
    for l in sorted(la - lb):
        print('  - [%s] %s -> %s %s' % l)
    print('\nConnections only in %s (%d):' % (mb, len(lb - la)))
    for l in sorted(lb - la):
        print('  + [%s] %s -> %s %s' % l)


main()
