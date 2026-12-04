#!/usr/bin/env python3
"""Build regional language composites, region upper-left/language lower-right.

Use country artwork at each variant's level of detail, with uniform scaling to
preserve emblems' proportions. Run from any directory.
"""
from copy import deepcopy
from pathlib import Path
import sys
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent / 'subdivisions'))
import svgtools as st
from clean import establish_size

ROOT = Path(__file__).resolve().parent.parent
PAIRS = {
    'en-ca': ('countries/ca', 'countries/gb'),
    'en-us': ('countries/us', 'countries/gb'),
    'es-mx': ('countries/mx', 'countries/es'),
    'es-us': ('countries/us', 'countries/es'),
    'fr-ca': ('countries/ca', 'countries/fr'),
    'fr-ca-qc': ('states/ca-qc', 'countries/fr'),
    'pt-br': ('countries/br', 'countries/pt'),
}


def build(variant, code, pair):
    compact = variant in ('circle', 'square')
    width, height = (512, 512) if compact else (900, 600)
    root = etree.Element(st.svg_tag('svg'), nsmap={None: st.SVG_NS},
                         width=str(width), height=str(height), viewBox=f'0 0 {width} {height}')
    defs = etree.SubElement(root, st.svg_tag('defs'))
    frame = root
    source_variant = variant
    if variant == 'circle':
        clip = etree.SubElement(defs, st.svg_tag('clipPath'), id=f'{code}-circle')
        etree.SubElement(clip, st.svg_tag('circle'), cx='256', cy='256', r='256')
        frame = etree.SubElement(root, st.svg_tag('g'), {'clip-path': f'url(#{code}-circle)'})
        source_variant = 'square'

    halves = (f'0,0 {width},0 0,{height}', f'{width},0 {width},{height} 0,{height}')
    for i, (source, points) in enumerate(zip(pair, halves)):
        clip_id = f'{code}-half-{i}'
        clip = etree.SubElement(defs, st.svg_tag('clipPath'), id=clip_id)
        etree.SubElement(clip, st.svg_tag('polygon'), points=points)
        art = etree.parse(str(ROOT / source_variant / (source + '.svg'))).getroot()
        _, _, (x, y, w, h) = establish_size(art, {})
        st.prefix_ids(art, f'{code}-{i}')
        artwork = list(art)
        scale = max(width / w, height / h)
        outer = etree.SubElement(frame, st.svg_tag('g'), {'clip-path': f'url(#{clip_id})'})
        anchor_x = target_x = target_y = 0.5
        if code == 'pt-br':
            # Move both emblems inside their triangles and extend the fields
            # beneath the shifted artwork to cover the corners.
            if i == 0:
                target_x = target_y = 0.365
                scale *= 0.87
                etree.SubElement(outer, st.svg_tag('rect'), width=str(width), height=str(height), fill='#009440')
            else:
                anchor_x = 167 / 512 if compact else 0.4
                target_x = target_y = 0.635
                # Replace the source's field shapes and keep its emblem.
                artwork = artwork[3 if compact else 2:]
                etree.SubElement(outer, st.svg_tag('rect'), width=str(width), height=str(height), fill='#FF0000')
                etree.SubElement(outer, st.svg_tag('rect'), width=f'{width * target_x:g}', height=str(height),
                                 fill='#006600')
        offset_x = width * target_x - (x + w * anchor_x) * scale
        offset_y = height * target_y - (y + h / 2) * scale
        group = etree.SubElement(outer, st.svg_tag('g'),
            transform=f'translate({offset_x:g} {offset_y:g}) scale({scale:g})')
        for key, value in art.attrib.items():
            if key in st.PRESENTATION_ATTRS:
                group.set(key, value)
        group.extend(deepcopy(artwork))
    st.normalize_colors(root)
    etree.cleanup_namespaces(root)
    (ROOT / variant / 'languages' / f'{code}.svg').write_bytes(etree.tostring(root) + b'\n')


if __name__ == '__main__':
    for variant in ('full-size', 'full-size-simplified'):
        for code, pair in PAIRS.items():
            build(variant, code, pair)
    for variant in ('circle', 'square'):
        build(variant, 'pt-br', PAIRS['pt-br'])
