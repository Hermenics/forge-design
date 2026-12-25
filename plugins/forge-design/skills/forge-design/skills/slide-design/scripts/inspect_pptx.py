#!/usr/bin/env python3
"""Read-only structural inventory of a PPTX; not a rendering or editability test."""
import argparse
import json
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
C = '{http://schemas.openxmlformats.org/drawingml/2006/chart}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'


def relations(z, part):
    folder, name = posixpath.split(part)
    relfile = posixpath.join(folder, '_rels', name + '.rels')
    if relfile not in z.namelist():
        return {}
    root = ET.fromstring(z.read(relfile))
    result = {}
    for rel in root.findall(REL + 'Relationship'):
        target = rel.get('Target', '')
        external = rel.get('TargetMode') == 'External'
        resolved = target if external else posixpath.normpath(posixpath.join(folder, target.lstrip('/') if target.startswith('/') else target))
        if target.startswith('/') and not external:
            resolved = target.lstrip('/')
        result[rel.get('Id')] = {'target': resolved, 'external': external, 'type': rel.get('Type', '')}
    return result


def inventory(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError('duplicate package names')
        bad = z.testzip()
        if bad:
            raise ValueError('corrupt ZIP entry: ' + bad)
        pres = ET.fromstring(z.read('ppt/presentation.xml'))
        presrels = relations(z, 'ppt/presentation.xml')
        slideids = pres.findall('.//' + P + 'sldId')
        slides = []
        warnings = []
        for index, item in enumerate(slideids, 1):
            rid = item.get(R + 'id')
            relation = presrels.get(rid)
            if not relation or relation['external'] or relation['target'] not in names:
                warnings.append(f'slide {index}: missing slide relationship')
                continue
            part = relation['target']
            root = ET.fromstring(z.read(part))
            sr = relations(z, part)
            chartinfo = []
            for chart in root.iter(C + 'chart'):
                cr = sr.get(chart.get(R + 'id'))
                if not cr or cr['external'] or cr['target'] not in names:
                    chartinfo.append({'status': 'missing chart relationship'})
                    warnings.append(f'slide {index}: missing chart relationship')
                    continue
                chartpart = cr['target']
                chartroot = ET.fromstring(z.read(chartpart))
                chartrels = relations(z, chartpart)
                external_data = chartroot.findall('.//' + C + 'externalData')
                workbooks = []
                for data in external_data:
                    link = chartrels.get(data.get(R + 'id'))
                    if link:
                        workbooks.append({'target': link['target'], 'external': link['external'], 'present': not link['external'] and link['target'] in names})
                        if not link['external'] and link['target'] not in names:
                            warnings.append(f'slide {index}: chart data target not found')
                    else:
                        warnings.append(f'slide {index}: missing chart data relationship')
                chartinfo.append({'part': chartpart, 'data_links': workbooks})
            notes = [v['target'] for v in sr.values() if v['type'].endswith('/notesSlide') and not v['external']]
            titles = [''.join(t.text or '' for t in shape.iter(A + 't')) for shape in root.iter(P + 'sp')]
            speaker_notes = []
            for note_part in notes:
                if note_part not in names:
                    warnings.append(f'slide {index}: notes target not found')
                    continue
                note_root = ET.fromstring(z.read(note_part))
                for shape in note_root.iter(P + 'sp'):
                    placeholder = shape.find('./' + P + 'nvSpPr/' + P + 'nvPr/' + P + 'ph')
                    if placeholder is not None and placeholder.get('type') not in {'body', 'obj'}:
                        continue
                    paragraphs = [''.join(t.text or '' for t in p.iter(A + 't')) for p in shape.iter(A + 'p')]
                    note = '\n'.join(p for p in paragraphs if p.strip())
                    if note:
                        speaker_notes.append(note)
            slides.append({'number': index, 'part': part, 'first_text': next((t for t in titles if t.strip()), ''), 'shapes': len(list(root.iter(P + 'sp'))), 'connectors': len(list(root.iter(P + 'cxnSp'))), 'pictures': len(list(root.iter(P + 'pic'))), 'tables': len(list(root.iter(A + 'tbl'))), 'charts': chartinfo, 'notes_parts': notes, 'speaker_notes': speaker_notes})
        return {'file': str(path), 'slide_count': len(slideids), 'slides': slides, 'embedded_files': [n for n in names if n.startswith('ppt/embeddings/') and not n.endswith('/')], 'embedded_font_parts': [n for n in names if n.startswith('ppt/fonts/') and not n.endswith('/')], 'warnings': warnings}


def compare(a, b):
    with zipfile.ZipFile(a) as x, zipfile.ZipFile(b) as y:
        xn, yn = set(x.namelist()), set(y.namelist())
        return {'added': sorted(yn - xn), 'removed': sorted(xn - yn), 'changed': sorted(n for n in xn & yn if x.read(n) != y.read(n))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file')
    parser.add_argument('--compare', metavar='ORIGINAL')
    args = parser.parse_args()
    try:
        report = inventory(args.file)
        if args.compare:
            report['comparison_to_original'] = compare(args.compare, args.file)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError) as error:
        print(f'Cannot inspect PPTX: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
