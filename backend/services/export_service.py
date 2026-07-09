from datetime import datetime
from pathlib import Path
import re

from flask import current_app, send_file
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont


def exports_dir():
    path = Path(current_app.config["UPLOAD_FOLDER"]) / "exports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def timestamp_name(prefix, suffix):
    return f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{suffix}"


def autosize(ws):
    for column in ws.columns:
        max_length = 10
        column_letter = get_column_letter(column[0].column)
        for cell in column:
            value = "" if cell.value is None else str(cell.value)
            max_length = max(max_length, min(len(value) + 2, 40))
        ws.column_dimensions[column_letter].width = max_length


def write_workbook(title, headers, rows, filename_prefix):
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(headers)
    for row in rows:
        ws.append(row)

    header_fill = PatternFill("solid", fgColor="DCEBFF")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    autosize(ws)

    path = exports_dir() / timestamp_name(filename_prefix, "xlsx")
    wb.save(path)
    return path


def _work_result_row_index(result):
    text = " ".join([
        str(result.remark or ""),
        str(result.position_name or ""),
    ])
    match = re.search(r"第\s*(\d+)\s*行", text)
    if not match:
        return None
    return max(int(match.group(1)) - 1, 0)


def _work_result_column_id(result, columns):
    remark = str(result.remark or "")
    cell_match = re.search(r"\[cell:([^:\]]+):([^\]]+)\]", remark)
    if cell_match:
        return cell_match.group(2)

    label = ""
    label_match = re.search(r"/\s*(.*?)(?:\s*\[cell:|$)", remark)
    if label_match:
        label = label_match.group(1).strip()
    if not label and result.position_name and not re.search(r"第\s*\d+\s*行", str(result.position_name)):
        label = str(result.position_name).strip()
    if label:
        for column in columns:
            if str(column.get("label") or "").strip() == label:
                return column.get("id")
    return None


def _work_result_text(result):
    person = result.person
    return person.name if person else "空缺"


def _work_member_input_text(row_results):
    lines = []
    for result in row_results:
        person = result.person
        name = person.name if person else "空缺"
        if result.member_input_content:
            lines.append(f"{name}: {result.member_input_content}")
        if result.member_input_file_url:
            lines.append(f"{name}附件: {result.member_input_file_url}")
        if result.member_input_submitted_at and not result.member_input_content and not result.member_input_file_url:
            lines.append(f"{name}: 已提交")
    return "\n".join(lines) if lines else "成员填写/上传"


def write_work_template_excel(title, config, results, filename_prefix):
    columns = list(config.get("columns") or [])
    rows = list(config.get("rows") or [])
    if not columns:
        columns = [{"id": "col-1", "label": "", "width": 160, "member_input": False}]
    if not rows:
        rows = [{"id": "row-1", "cells": {}}]

    wb = Workbook()
    ws = wb.active
    ws.title = (title or "工作安排")[:31]

    max_col = max(len(columns), 1)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    title_cell = ws.cell(row=1, column=1, value=config.get("title") or title or "")
    title_cell.font = Font(bold=True, size=16)
    title_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 28

    result_map = {}
    row_result_map = {}
    for result in results:
        row_index = _work_result_row_index(result)
        if row_index is None or row_index >= len(rows):
            continue
        row_result_map.setdefault(row_index, []).append(result)
        column_id = _work_result_column_id(result, columns)
        if not column_id:
            row = rows[row_index]
            cells = row.get("cells") or {}
            candidates = [
                column.get("id")
                for column in columns
                if not column.get("member_input") and not str(cells.get(column.get("id")) or "").strip()
            ]
            if not candidates:
                candidates = [column.get("id") for column in columns if not column.get("member_input")]
            column_id = min(candidates, key=lambda item: len(result_map.get((row_index, item), []))) if candidates else columns[0].get("id")
        result_map.setdefault((row_index, column_id), []).append(result)

    for row_index, row in enumerate(rows, start=2):
        cells = row.get("cells") or {}
        source_row_index = row_index - 2
        for column_index, column in enumerate(columns, start=1):
            column_id = column.get("id")
            if column.get("member_input"):
                value = _work_member_input_text(row_result_map.get(source_row_index, []))
            else:
                assigned = result_map.get((source_row_index, column_id), [])
                assigned_text = "\n".join(_work_result_text(item) for item in assigned)
                value = assigned_text or cells.get(column_id) or ""
            ws.cell(row=row_index, column=column_index, value=value)

    for merge in config.get("merges") or []:
        row_id = merge.get("row_id")
        column_id = merge.get("column_id")
        start_row = next((index for index, item in enumerate(rows, start=2) if item.get("id") == row_id), None)
        start_column = next((index for index, item in enumerate(columns, start=1) if item.get("id") == column_id), None)
        if not start_row or not start_column:
            continue
        end_row = min(start_row + max(int(merge.get("rowspan") or 1), 1) - 1, len(rows) + 1)
        end_column = min(start_column + max(int(merge.get("colspan") or 1), 1) - 1, len(columns))
        if end_row > start_row or end_column > start_column:
            ws.merge_cells(start_row=start_row, start_column=start_column, end_row=end_row, end_column=end_column)

    thin = Side(style="thin", color="334155")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    member_fill = PatternFill("solid", fgColor="EAF3FF")
    for column_index, column in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(column_index)].width = max(min(int(column.get("width") or 140) / 8, 42), 10)
    for row in ws.iter_rows(min_row=1, max_row=len(rows) + 1, min_col=1, max_col=max_col):
        for cell in row:
            cell.border = border
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            if cell.row == 1:
                cell.font = Font(bold=True, size=16)
            elif columns[cell.column - 1].get("member_input"):
                cell.fill = member_fill
        if row[0].row > 1:
            ws.row_dimensions[row[0].row].height = 42

    path = exports_dir() / timestamp_name(filename_prefix, "xlsx")
    wb.save(path)
    return path


def write_multi_sheet_workbook(sheets, filename_prefix):
    wb = Workbook()
    default = wb.active
    wb.remove(default)

    for sheet in sheets:
        ws = wb.create_sheet((sheet.get("title") or "Sheet")[:31])
        headers = sheet.get("headers") or []
        rows = sheet.get("rows") or []
        ws.append(headers)
        for row in rows:
            ws.append(row)

    style_workbook(wb)
    path = exports_dir() / timestamp_name(filename_prefix, "xlsx")
    wb.save(path)
    return path


def style_workbook(wb):
    header_fill = PatternFill("solid", fgColor="DCEBFF")
    for ws in wb.worksheets:
        if ws.max_row >= 1:
            for cell in ws[1]:
                cell.font = Font(bold=True)
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="center", vertical="center")
        for row in ws.iter_rows():
            for cell in row:
                cell.alignment = Alignment(vertical="center", wrap_text=True)
        autosize(ws)
    return wb


def read_workbook_sheets(file_storage):
    wb = load_workbook(file_storage, data_only=True)
    result = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            result[ws.title] = []
            continue
        header_index = find_header_row(rows)
        if header_index is None:
            result[ws.title] = []
            continue
        headers = [clean_header(item) for item in rows[header_index]]
        sheet_rows = []
        for row in rows[header_index + 1:]:
            if not any(row):
                continue
            sheet_rows.append({headers[index]: row[index] for index in range(len(headers)) if headers[index]})
        result[ws.title] = sheet_rows
    return result


def send_export_file(path, download_name=None):
    return send_file(
        path,
        as_attachment=True,
        download_name=download_name or Path(path).name,
    )


def read_excel_rows(file_storage):
    wb = load_workbook(file_storage, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    header_index = find_header_row(rows)
    if header_index is None:
        return []
    headers = [clean_header(item) for item in rows[header_index]]
    data = []
    for row in rows[header_index + 1:]:
        if not any(row):
            continue
        data.append({headers[index]: row[index] for index in range(len(headers)) if headers[index]})
    return data


def pick(row, *keys, default=None):
    normalized_row = {normalize_key(key): value for key, value in row.items()}
    for key in keys:
        value = row.get(key)
        if value is None:
            value = normalized_row.get(normalize_key(key))
        if value is not None and value != "":
            return value
    return default


def clean_header(value):
    return str(value).strip() if value is not None else ""


def normalize_key(value):
    text = str(value or "").strip().lower()
    return re.sub(r"[\s　:_：/\\()（）【】\\[\\]-]+", "", text)


def find_header_row(rows):
    for index, row in enumerate(rows[:20]):
        values = [cell for cell in row if cell not in (None, "")]
        if len(values) < 2:
            continue
        text_count = sum(1 for cell in values if isinstance(cell, str))
        if text_count >= 2:
            return index
    for index, row in enumerate(rows[:20]):
        if sum(1 for cell in row if cell not in (None, "")) >= 2:
            return index
    return None


def write_schedule_pdf(title, headers, rows, filename_prefix):
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    path = exports_dir() / timestamp_name(filename_prefix, "pdf")
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), rightMargin=24, leftMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    title_style.fontName = "STSong-Light"
    normal = styles["Normal"]
    normal.fontName = "STSong-Light"

    table_data = [headers] + rows
    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "STSong-Light"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCEBFF")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    doc.build([Paragraph(title, title_style), Spacer(1, 12), table])
    return path


def write_duty_table_pdf(data, filename_prefix):
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    path = exports_dir() / timestamp_name(filename_prefix, "pdf")
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), rightMargin=18, leftMargin=18, topMargin=18, bottomMargin=18)
    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    title_style.fontName = "STSong-Light"
    title_style.fontSize = 18

    weekdays = data.get("weekdays") or []
    slots = data.get("time_slots") or []
    contacts = data.get("contacts") or []
    show_contacts = data.get("show_contacts") is not False and bool(contacts)
    contact_text = "\n".join([f"{item.get('name', '')}{item.get('phone', '')}" for item in contacts])

    table_data = [[
        data.get("corner_header") or "",
        data.get("row_header") or "时间",
        *[item.get("label") for item in weekdays],
        *(([data.get("side_header") or "联系方式"] if show_contacts else [])),
    ]]
    spans = []
    group_start = {}
    group_count = {}
    for row_index, slot in enumerate(slots, start=1):
        group = slot.get("group") or ""
        group_start.setdefault(group, row_index)
        group_count[group] = group_count.get(group, 0) + 1
        row = [group, slot.get("label")]
        for weekday in weekdays:
            row.append(data.get("matrix", {}).get(str(slot.get("key")), {}).get(str(weekday.get("value")), ""))
        if show_contacts:
            row.append(contact_text if row_index == 1 else "")
        table_data.append(row)

    for group, start in group_start.items():
        count = group_count.get(group, 0)
        if count > 1:
            spans.append(("SPAN", (0, start), (0, start + count - 1)))
    if show_contacts and slots:
        contact_column = len(table_data[0]) - 1
        spans.append(("SPAN", (contact_column, 1), (contact_column, len(slots))))

    column_widths = [48, 74] + [82 for _ in weekdays] + ([150] if show_contacts else [])
    table = Table(table_data, colWidths=column_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "STSong-Light"),
        ("GRID", (0, 0), (-1, -1), 0.7, colors.black),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("LEADING", (0, 0), (-1, -1), 13),
        *spans,
    ]))
    doc.build([Paragraph(data.get("title") or data["task"]["task_name"], title_style), Spacer(1, 8), table])
    return path


def write_duty_table_excel(title, time_slots, weekdays, matrix, contacts, filename_prefix):
    wb = Workbook()
    ws = wb.active
    ws.title = "值班表"

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(weekdays) + 1)
    title_cell = ws.cell(row=1, column=1, value=title)
    title_cell.font = Font(bold=True, size=16)
    title_cell.alignment = Alignment(horizontal="center", vertical="center")

    ws.append(["时间段"] + [item["label"] for item in weekdays])
    for slot in time_slots:
        row = [slot["label"]]
        for weekday in weekdays:
            row.append(matrix.get(str(slot["key"]), {}).get(str(weekday["value"]), ""))
        ws.append(row)

    start_row = ws.max_row + 3
    ws.cell(row=start_row, column=1, value="联系人名单")
    ws.cell(row=start_row, column=1).font = Font(bold=True)
    ws.append(["姓名", "手机号", "学院", "班级", "学号"])
    for contact in contacts:
        ws.append([
            contact.get("name"),
            contact.get("phone"),
            contact.get("college"),
            contact.get("class_name"),
            contact.get("student_no"),
        ])

    header_fill = PatternFill("solid", fgColor="DCEBFF")
    for row_index in [2, start_row + 1]:
        for cell in ws[row_index]:
            cell.font = Font(bold=True)
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="center", wrap_text=True)

    autosize(ws)
    path = exports_dir() / timestamp_name(filename_prefix, "xlsx")
    wb.save(path)
    return path
