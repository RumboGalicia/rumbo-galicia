#!/usr/bin/env python3
"""Genera scripts/tarifas.json con los precios oficiales entre los concellos de scripts/concellos.json.
Fuente: calculadora de tarifas del Plan de Transporte Público de Galicia (Xunta), hoja PTPG_Tarifas_<año>:
https://tmg.xunta.gal/c/document_library/get_file?folderId=48507&name=DLFE-79244.xlsx
Uso: python3 scripts/build_tarifas.py ruta/a/calculadora.xlsx   (necesita openpyxl)"""
import json, os, sys, openpyxl
HERE = os.path.dirname(os.path.abspath(__file__))
names = {v for k, v in json.load(open(os.path.join(HERE, 'concellos.json'), encoding='utf-8')).items() if not k.startswith('_')}
wb = openpyxl.load_workbook(sys.argv[1], read_only=True, data_only=True)
ws = next(w for w in wb.worksheets if w.title.startswith('PTPG_Tarifas'))
out = {}
for r in ws.iter_rows(min_row=2, values_only=True):
    if r[0] in names and r[1] in names and r[4] is not None:
        out[f'{r[0]}|{r[1]}'] = [round(float(r[4]), 2), round(float(r[5]), 2)]   # efectivo, con TMG
missing = [f'{a}|{b}' for a in names for b in names if f'{a}|{b}' not in out]
if missing: sys.exit('Faltan precios: ' + ', '.join(missing[:10]))
json.dump(dict(fuente=ws.title, precios=out), open(os.path.join(HERE, 'tarifas.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(out), 'precios de', ws.title)
