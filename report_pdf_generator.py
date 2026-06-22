"""
report_pdf_generator.py
Genera un reporte de ventas formal en PDF (tamaño carta), con resumen de
ingresos, ventas por forma de pago, productos mas vendidos y el detalle
completo de ventas del periodo seleccionado. Pensado para imprimir o
guardar como respaldo del corte de un dia, semana o mes.
"""

import os
from datetime import datetime

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
)

import database as db

REPORTS_DIR = os.path.join(db.BASE_DIR, "reportes")


def _ensure_dir():
    if not os.path.exists(REPORTS_DIR):
        os.makedirs(REPORTS_DIR)


def generate_sales_report_pdf(date_from, date_to):
    """
    Genera un PDF con el reporte de ventas del rango de fechas indicado.
    Devuelve la ruta del archivo generado.
    """
    _ensure_dir()

    settings = db.get_all_settings()
    currency = settings.get("currency_symbol", "$")
    business_name = settings.get("business_name", "Mi Negocio")

    summary, by_method = db.get_sales_summary(date_from, date_to)
    sales = db.get_sales_between(date_from, date_to)
    top_products = db.get_best_selling_products(date_from, date_to, limit=15)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = os.path.join(REPORTS_DIR, f"reporte_{date_from}_a_{date_to}_{timestamp}.pdf")

    doc = SimpleDocTemplate(
        filepath, pagesize=letter,
        topMargin=18 * mm, bottomMargin=18 * mm, leftMargin=18 * mm, rightMargin=18 * mm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Title"], fontSize=18, spaceAfter=2)
    subtitle_style = ParagraphStyle("Subtitle", parent=styles["Normal"], fontSize=11,
                                     textColor=colors.HexColor("#555555"))
    heading_style = ParagraphStyle("Heading", parent=styles["Heading2"], fontSize=13,
                                    spaceBefore=14, spaceAfter=6, textColor=colors.HexColor("#1f2937"))

    elements = []
    elements.append(Paragraph(business_name, title_style))
    elements.append(Paragraph(f"Reporte de ventas del {date_from} al {date_to}", subtitle_style))
    elements.append(Paragraph(f"Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')}", subtitle_style))
    elements.append(Spacer(1, 10 * mm))

    # ---- Resumen general ----
    elements.append(Paragraph("Resumen general", heading_style))
    resumen_data = [
        ["Ingresos totales", f"{currency}{summary['total_revenue']:.2f}"],
        ["Numero de ventas", str(summary["num_sales"])],
        ["IVA cobrado", f"{currency}{summary['total_tax']:.2f}"],
        ["Descuentos otorgados", f"{currency}{summary['total_discount']:.2f}"],
    ]
    t = Table(resumen_data, colWidths=[90 * mm, 60 * mm])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, colors.HexColor("#e5e7eb")),
    ]))
    elements.append(t)

    # ---- Ventas por forma de pago ----
    elements.append(Paragraph("Ventas por forma de pago", heading_style))
    if by_method:
        data = [["Forma de pago", "Numero de ventas", "Total"]]
        for m in by_method:
            data.append([m["payment_method"], str(m["cnt"]), f"{currency}{m['total']:.2f}"])
        t = Table(data, colWidths=[60 * mm, 50 * mm, 40 * mm])
        t.setStyle(_table_style_with_header())
        elements.append(t)
    else:
        elements.append(Paragraph("No hay ventas registradas en este periodo.", styles["Normal"]))

    # ---- Productos mas vendidos ----
    elements.append(Paragraph("Productos mas vendidos", heading_style))
    if top_products:
        data = [["Producto", "Unidades vendidas", "Total vendido"]]
        for p in top_products:
            data.append([p["product_name"], str(p["total_qty"]), f"{currency}{p['total_sold']:.2f}"])
        t = Table(data, colWidths=[90 * mm, 40 * mm, 40 * mm])
        t.setStyle(_table_style_with_header())
        elements.append(t)
    else:
        elements.append(Paragraph("No hay productos vendidos en este periodo.", styles["Normal"]))

    # ---- Detalle de ventas ----
    elements.append(Paragraph("Detalle de ventas", heading_style))
    if sales:
        data = [["#", "Fecha", "Cajero", "Cliente", "Total", "Pago", "Estado"]]
        for s in sales:
            fecha = datetime.fromisoformat(s["date"]).strftime("%d/%m/%y %H:%M")
            data.append([
                str(s["id"]), fecha, s["cashier_name"] or "-",
                s["customer_name"] or "Publico general",
                f"{currency}{s['total']:.2f}", s["payment_method"], s["status"]
            ])
        t = Table(data, colWidths=[15 * mm, 28 * mm, 28 * mm, 35 * mm, 25 * mm, 25 * mm, 25 * mm],
                   repeatRows=1)
        style = _table_style_with_header()
        style.add("FONTSIZE", (0, 1), (-1, -1), 8)
        t.setStyle(style)
        elements.append(t)
    else:
        elements.append(Paragraph("No hay ventas registradas en este periodo.", styles["Normal"]))

    doc.build(elements)
    return filepath


def generate_cash_register_pdf(register_id):
    """
    Genera un PDF con el corte de caja: fondo inicial, ventas en efectivo del
    turno, lo esperado contra lo contado, la diferencia, y quien abrio y
    quien cerro la caja. Sirve como respaldo formal de cada cierre de turno.
    """
    _ensure_dir()
    reg = db.get_cash_register(register_id)
    if not reg:
        return None

    settings = db.get_all_settings()
    currency = settings.get("currency_symbol", "$")
    business_name = settings.get("business_name", "Mi Negocio")

    filepath = os.path.join(REPORTS_DIR, f"corte_caja_{register_id}.pdf")

    doc = SimpleDocTemplate(
        filepath, pagesize=letter,
        topMargin=18 * mm, bottomMargin=18 * mm, leftMargin=18 * mm, rightMargin=18 * mm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Title"], fontSize=18, spaceAfter=2)
    subtitle_style = ParagraphStyle("Subtitle", parent=styles["Normal"], fontSize=11,
                                     textColor=colors.HexColor("#555555"))
    heading_style = ParagraphStyle("Heading", parent=styles["Heading2"], fontSize=13,
                                    spaceBefore=14, spaceAfter=6, textColor=colors.HexColor("#1f2937"))

    apertura = datetime.fromisoformat(reg["open_datetime"]).strftime("%d/%m/%Y %H:%M")
    cierre = datetime.fromisoformat(reg["close_datetime"]).strftime("%d/%m/%Y %H:%M") \
        if reg["close_datetime"] else "—"

    ventas_efectivo = (reg["closing_amount_expected"] or 0) - (reg["opening_amount"] or 0)
    diferencia = reg["difference"] or 0
    if abs(diferencia) < 0.01:
        estado_diferencia = "Exacto (sin diferencia)"
    elif diferencia > 0:
        estado_diferencia = f"Sobrante de {currency}{diferencia:.2f}"
    else:
        estado_diferencia = f"Faltante de {currency}{abs(diferencia):.2f}"

    elements = []
    elements.append(Paragraph(business_name, title_style))
    elements.append(Paragraph("Corte de caja", subtitle_style))
    elements.append(Spacer(1, 8 * mm))

    elements.append(Paragraph("Datos del turno", heading_style))
    data = [
        ["Apertura", apertura],
        ["Cierre", cierre],
        ["Abierta por", reg.get("user_name") or "—"],
        ["Cerrada por", reg.get("closed_by_name") or "—"],
    ]
    t = Table(data, colWidths=[45 * mm, 105 * mm])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(t)

    elements.append(Paragraph("Resumen de efectivo", heading_style))
    data2 = [
        ["Fondo inicial", f"{currency}{reg['opening_amount']:.2f}"],
        ["Ventas en efectivo del turno", f"{currency}{ventas_efectivo:.2f}"],
        ["Total esperado en caja", f"{currency}{reg['closing_amount_expected']:.2f}"],
        ["Total contado en caja", f"{currency}{reg['closing_amount_actual']:.2f}"],
        ["Diferencia", estado_diferencia],
    ]
    t2 = Table(data2, colWidths=[80 * mm, 70 * mm])
    t2.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, colors.HexColor("#e5e7eb")),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#1f2937")),
        ("FONTNAME", (1, -1), (1, -1), "Helvetica-Bold"),
    ]))
    elements.append(t2)

    if reg.get("notes"):
        elements.append(Paragraph("Notas", heading_style))
        elements.append(Paragraph(reg["notes"].replace("\n", "<br/>"), styles["Normal"]))

    doc.build(elements)
    return filepath


def _table_style_with_header():
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#e5e7eb")),
    ])


def generate_technical_report_pdf(report_id):
    """
    Genera un PDF con una observacion/reporte tecnico: quien lo escribio,
    cuando, y el contenido completo. Pensado para que quede un registro
    para conocimiento de quien lo revise despues (dueño, contador, etc).
    """
    _ensure_dir()
    report = db.get_technical_report(report_id)
    if not report:
        return None

    settings = db.get_all_settings()
    business_name = settings.get("business_name", "Mi Negocio")

    filepath = os.path.join(REPORTS_DIR, f"reporte_tecnico_{report_id}.pdf")

    doc = SimpleDocTemplate(
        filepath, pagesize=letter,
        topMargin=18 * mm, bottomMargin=18 * mm, leftMargin=18 * mm, rightMargin=18 * mm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Title"], fontSize=18, spaceAfter=2)
    subtitle_style = ParagraphStyle("Subtitle", parent=styles["Normal"], fontSize=11,
                                     textColor=colors.HexColor("#555555"))
    heading_style = ParagraphStyle("Heading", parent=styles["Heading2"], fontSize=13,
                                    spaceBefore=14, spaceAfter=6, textColor=colors.HexColor("#1f2937"))
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10.5, leading=15)

    fecha = datetime.fromisoformat(report["date"]).strftime("%d/%m/%Y %H:%M")

    elements = []
    elements.append(Paragraph(business_name, title_style))
    elements.append(Paragraph("Reporte tecnico", subtitle_style))
    elements.append(Spacer(1, 8 * mm))

    elements.append(Paragraph(report["title"], heading_style))

    info_data = [
        ["Fecha", fecha],
        ["Realizado por", report.get("author_name") or "—"],
    ]
    t = Table(info_data, colWidths=[40 * mm, 110 * mm])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 6 * mm))

    elements.append(Paragraph("Observacion:", heading_style))
    # Reemplazar saltos de linea por <br/> para que reportlab los respete dentro del parrafo
    observation_html = report["observation"].replace("\n", "<br/>")
    elements.append(Paragraph(observation_html, body_style))

    doc.build(elements)
    return filepath
