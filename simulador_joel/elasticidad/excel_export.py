"""Completa una plantilla Excel de presentación con los estados de Python."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
from .materials import MATERIALS

NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
ET.register_namespace('x', NS)
def tag(name):
    return '{' + NS + '}' + name


def excel_bytes(result):
    """Datos numéricos nativos; formato y filtros se conservan de la plantilla."""
    template = Path(__file__).resolve().parent / 'assets' / 'lecturas_template.xlsx'
    output = BytesIO()
    with ZipFile(template) as source:
        sheet = ET.fromstring(source.read('xl/worksheets/sheet1.xml'))
        data = sheet.find(tag('sheetData'))
        cells = {c.attrib['r']: c for c in sheet.iter(tag('c'))}
        def set_cell(cell, value):
            for child in list(cell):
                cell.remove(child)
            cell.attrib.pop('t', None)
            if isinstance(value, str):
                cell.set('t', 'inlineStr')
                ET.SubElement(ET.SubElement(cell, tag('is')), tag('t')).text = value
            else:
                ET.SubElement(cell, tag('v')).text = repr(value)

        p = result['params']
        material = MATERIALS.get(p['material_id'], {}).get('name', 'Personalizado')
        for address, value in {
            'A2': 'Simulación ' + str(result.get('simulation_number', 1)),
            'C6': material.replace(' (genérico)', ''), 'F6': p['area_m2'] * 1e6,
            'C7': p['young_modulus_Pa'] / 1e9, 'F7': p['length_m'] * 1000,
            'C8': 'Personalizado' if 'explícita' in p.get('modulus_source', '') else 'Nominal',
            'F8': p['force_N'],
            'A10': 'Datos teóricos · ' + ('Fuera de los criterios: extrapolación de Hooke.' if result['domain'] == 'outside' else 'Modelo elástico lineal; el dominio de la muestra requiere un límite documentado.'),
        }.items():
            set_cell(cells[address], value)

        prototypes = [deepcopy(next(row for row in data if row.attrib['r'] == str(n))) for n in (13, 14)]
        final_style = {c.attrib['r'][0]: c.attrib.get('s') for c in next(row for row in data if row.attrib['r']=='53')}
        background = deepcopy(next(row for row in data if row.attrib['r']=='54'))
        for row in list(data):
            if int(row.attrib['r']) >= 13:
                data.remove(row)
        curve = result['curve']
        for index, point in enumerate(curve):
            row_number = 13 + index
            row = deepcopy(prototypes[index % 2])
            row.set('r', str(row_number))
            fraction = index / (len(curve)-1) if len(curve) > 1 else 1
            elongation = point['strain'] * p['length_m']
            values = [index, p['force_N'] * fraction, point['stress_Pa'] / 1e6,
                      point['strain'], elongation * 1000, (p['length_m'] + elongation) * 1000]
            for col, cell, value in zip('ABCDEF', row, values):
                cell.set('r', col + str(row_number))
                if index == len(curve)-1 and final_style.get(col):
                    cell.set('s', final_style[col])
                set_cell(cell, value)
            data.append(row)
        end = 12 + len(curve)
        for row_number in range(end + 1, max(end, 70) + 1):
            row = deepcopy(background)
            row.set('r', str(row_number))
            for cell in row:
                col = ''.join(c for c in cell.attrib['r'] if c.isalpha())
                cell.set('r', col + str(row_number))
            data.append(row)
        dimension = sheet.find(tag('dimension'))
        if dimension is not None:
            dimension.set('ref', f'A1:P{max(end,70)}')
        with ZipFile(output, 'w', ZIP_DEFLATED) as target:
            for item in source.infolist():
                content = source.read(item.filename)
                if item.filename == 'xl/worksheets/sheet1.xml':
                    content = ET.tostring(sheet, encoding='utf-8', xml_declaration=True)
                elif item.filename == 'xl/tables/table1.xml':
                    table = ET.fromstring(content)
                    table.set('ref', f'A12:F{end}')
                    auto_filter = table.find(tag('autoFilter'))
                    if auto_filter is not None:
                        auto_filter.set('ref', f'A12:F{end}')
                    content = ET.tostring(table, encoding='utf-8', xml_declaration=True)
                target.writestr(item, content)
    return output.getvalue()
