"""
receipt_generator.py
Genera el recibo/ticket de venta en formato PDF usando reportlab.
Los recibos se guardan en la carpeta 'recibos' dentro del proyecto.
"""

import os
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors

import database as db

RECEIPTS_DIR = os.path.join(db.BASE_DIR, "recibos")


def _ensure_dir():
    if not os.path.exists(RECEIPTS_DIR):
        os.makedirs(RECEIPTS_DIR)


def generate_receipt_pdf(sale_id):
    """
    Genera un PDF tipo ticket (ancho angosto, como impresora de punto de venta)
    con los datos de la venta indicada. Devuelve la ruta del archivo generado.
    """
    _ensure_dir()
    sale, items = db.get_sale(sale_id)
    if not sale:
        return None

    settings = db.get_all_settings()
    currency = settings.get("currency_symbol", "$")

    width = 80 * mm
    # alto dinamico segun cantidad de productos
    height = (110 + len(items) * 6) * mm
    filepath = os.path.join(RECEIPTS_DIR, f"venta_{sale_id}.pdf")

    c = canvas.Canvas(filepath, pagesize=(width, height))
    y = height - 10 * mm
    x_left = 4 * mm
    x_right = width - 4 * mm

    def line(dash=False):
        nonlocal y
        if dash:
            c.setDash(1, 2)
        c.line(x_left, y, x_right, y)
        c.setDash()
        y -= 4 * mm

    # Encabezado
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(width / 2, y, settings.get("business_name", "Mi Negocio"))
    y -= 5 * mm
    c.setFont("Helvetica", 7)
    if settings.get("business_address"):
        c.drawCentredString(width / 2, y, settings.get("business_address"))
        y -= 4 * mm
    if settings.get("business_phone"):
        c.drawCentredString(width / 2, y, f"Tel: {settings.get('business_phone')}")
        y -= 4 * mm
    if settings.get("business_rfc"):
        c.drawCentredString(width / 2, y, f"RFC: {settings.get('business_rfc')}")
        y -= 4 * mm

    y -= 1 * mm
    line()

    c.setFont("Helvetica", 7)
    fecha = datetime.fromisoformat(sale["date"]).strftime("%d/%m/%Y %H:%M")
    c.drawString(x_left, y, f"Ticket #: {sale_id}")
    y -= 4 * mm
    c.drawString(x_left, y, f"Fecha: {fecha}")
    y -= 4 * mm
    if sale.get("customer_name"):
        c.drawString(x_left, y, f"Cliente: {sale['customer_name']}")
        y -= 4 * mm
    line()

    # Productos
    c.setFont("Helvetica-Bold", 7)
    c.drawString(x_left, y, "Producto")
    c.drawRightString(x_right, y, "Importe")
    y -= 4 * mm
    c.setFont("Helvetica", 7)

    for item in items:
        nombre = item["product_name"]
        if len(nombre) > 28:
            nombre = nombre[:28] + "..."
        c.drawString(x_left, y, nombre)
        y -= 3.6 * mm
        detalle = f"  {item['quantity']} x {currency}{item['unit_price']:.2f}"
        c.drawString(x_left, y, detalle)
        c.drawRightString(x_right, y, f"{currency}{item['subtotal']:.2f}")
        y -= 4.2 * mm

    line(dash=True)

    c.setFont("Helvetica", 8)
    c.drawString(x_left, y, "Subtotal")
    c.drawRightString(x_right, y, f"{currency}{sale['subtotal']:.2f}")
    y -= 4.2 * mm

    if sale["discount"] and sale["discount"] > 0:
        c.drawString(x_left, y, "Descuento")
        c.drawRightString(x_right, y, f"-{currency}{sale['discount']:.2f}")
        y -= 4.2 * mm

    if sale["tax"] and sale["tax"] > 0:
        c.drawString(x_left, y, "IVA")
        c.drawRightString(x_right, y, f"{currency}{sale['tax']:.2f}")
        y -= 4.2 * mm

    c.setFont("Helvetica-Bold", 10)
    c.drawString(x_left, y, "TOTAL")
    c.drawRightString(x_right, y, f"{currency}{sale['total']:.2f}")
    y -= 5.5 * mm

    c.setFont("Helvetica", 7)
    c.drawString(x_left, y, f"Forma de pago: {sale['payment_method']}")
    y -= 4 * mm
    if sale["payment_method"] == "Efectivo":
        c.drawString(x_left, y, f"Recibido: {currency}{sale['amount_paid']:.2f}")
        y -= 4 * mm
        c.drawString(x_left, y, f"Cambio: {currency}{sale['change_given']:.2f}")
        y -= 4 * mm

    y -= 2 * mm
    line()
    c.setFont("Helvetica-Oblique", 8)
    c.drawCentredString(width / 2, y, settings.get("receipt_footer", "¡Gracias por su compra!"))

    c.save()
    return filepath
