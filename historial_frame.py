"""
historial_frame.py
Modulo de historial: consulta de ventas por periodo, resumen de ingresos,
ventas por forma de pago, productos mas vendidos, detalle de cada venta y
cancelacion de ventas. Esto es para CONSULTAR lo que ya paso; para generar
documentos de reporte (PDF/CSV) usa el modulo "Reportes".
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta

import database as db
import theme
from tooltip import add_tooltip


class HistorialFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # Filtros de fecha
        top = ttk.Frame(self, padding=15)
        top.grid(row=0, column=0, sticky="ew")

        ttk.Label(top, text="Desde:").pack(side="left")
        self.entry_from = ttk.Entry(top, width=12)
        self.entry_from.pack(side="left", padx=(5, 15))
        add_tooltip(self.entry_from, "Fecha inicial del periodo a consultar (formato AAAA-MM-DD)")

        ttk.Label(top, text="Hasta:").pack(side="left")
        self.entry_to = ttk.Entry(top, width=12)
        self.entry_to.pack(side="left", padx=(5, 15))
        add_tooltip(self.entry_to, "Fecha final del periodo a consultar (formato AAAA-MM-DD)")

        today = datetime.now().strftime("%Y-%m-%d")
        self.entry_from.insert(0, today)
        self.entry_to.insert(0, today)

        for label, days in [("Hoy", 0), ("Ultimos 7 dias", 7), ("Este mes", 30)]:
            btn = ttk.Button(top, text=label, command=lambda d=days: self._set_range(d))
            btn.pack(side="left", padx=(0, 6))
            add_tooltip(btn, f"Filtra rapidamente el reporte para mostrar: {label.lower()}")

        btn_apply = ttk.Button(top, text="Consultar", style="Primary.TButton", command=self._refresh)
        btn_apply.pack(side="left", padx=(10, 0))
        add_tooltip(btn_apply, "Aplica el rango de fechas capturado y actualiza el historial")

        # Tarjetas resumen
        summary = ttk.Frame(self, padding=(15, 0, 15, 15))
        summary.grid(row=1, column=0, sticky="ew")
        for i in range(4):
            summary.columnconfigure(i, weight=1)

        self.card_revenue = self._build_card(summary, 0, "Ingresos totales")
        self.card_sales = self._build_card(summary, 1, "Numero de ventas")
        self.card_tax = self._build_card(summary, 2, "IVA cobrado")
        self.card_discount = self._build_card(summary, 3, "Descuentos otorgados")

        # Notebook con detalle de ventas y productos mas vendidos
        notebook = ttk.Notebook(self)
        notebook.grid(row=2, column=0, sticky="nsew", padx=15, pady=(0, 15))

        sales_tab = ttk.Frame(notebook)
        notebook.add(sales_tab, text="Detalle de ventas")
        sales_tab.rowconfigure(0, weight=1)
        sales_tab.columnconfigure(0, weight=1)

        columns = ("id", "fecha", "cajero", "cliente", "total", "metodo", "estado")
        self.tree_sales = ttk.Treeview(sales_tab, columns=columns, show="headings")
        headers = {"id": "#", "fecha": "Fecha", "cajero": "Cajero", "cliente": "Cliente",
                   "total": "Total", "metodo": "Pago", "estado": "Estado"}
        widths = {"id": 50, "fecha": 130, "cajero": 130, "cliente": 150, "total": 90, "metodo": 100, "estado": 90}
        for col in columns:
            self.tree_sales.heading(col, text=headers[col])
            self.tree_sales.column(col, width=widths[col])
        self.tree_sales.grid(row=0, column=0, sticky="nsew")
        self.tree_sales.bind("<Double-1>", self._show_sale_detail)
        scroll1 = ttk.Scrollbar(sales_tab, orient="vertical", command=self.tree_sales.yview)
        scroll1.grid(row=0, column=1, sticky="ns")
        self.tree_sales.configure(yscrollcommand=scroll1.set)

        ttk.Label(sales_tab, text="Doble clic en una venta para ver el detalle. Tambien puedes cancelarla.",
                  foreground=theme.COLOR_TEXT_LIGHT).grid(row=1, column=0, sticky="w", pady=(5, 0))

        products_tab = ttk.Frame(notebook)
        notebook.add(products_tab, text="Productos mas vendidos")
        products_tab.rowconfigure(0, weight=1)
        products_tab.columnconfigure(0, weight=1)

        columns2 = ("producto", "cantidad", "total")
        self.tree_products = ttk.Treeview(products_tab, columns=columns2, show="headings")
        self.tree_products.heading("producto", text="Producto")
        self.tree_products.heading("cantidad", text="Unidades vendidas")
        self.tree_products.heading("total", text="Total vendido")
        self.tree_products.grid(row=0, column=0, sticky="nsew")
        scroll2 = ttk.Scrollbar(products_tab, orient="vertical", command=self.tree_products.yview)
        scroll2.grid(row=0, column=1, sticky="ns")
        self.tree_products.configure(yscrollcommand=scroll2.set)

        methods_tab = ttk.Frame(notebook)
        notebook.add(methods_tab, text="Ventas por forma de pago")
        methods_tab.rowconfigure(0, weight=1)
        methods_tab.columnconfigure(0, weight=1)

        columns3 = ("metodo", "ventas", "total")
        self.tree_methods = ttk.Treeview(methods_tab, columns=columns3, show="headings")
        self.tree_methods.heading("metodo", text="Forma de pago")
        self.tree_methods.heading("ventas", text="Numero de ventas")
        self.tree_methods.heading("total", text="Total")
        self.tree_methods.grid(row=0, column=0, sticky="nsew")

    def _build_card(self, parent, col, title):
        card = ttk.Frame(parent, style="Card.TFrame", padding=15)
        card.grid(row=0, column=col, sticky="ew", padx=5)
        ttk.Label(card, text=title, background=theme.COLOR_WHITE,
                  foreground=theme.COLOR_TEXT_LIGHT).pack(anchor="w")
        value_lbl = ttk.Label(card, text="—", style="BigNumber.TLabel")
        value_lbl.pack(anchor="w", pady=(5, 0))
        return value_lbl

    # -----------------------------------------------------------------
    def on_show(self):
        self._refresh()

    def _set_range(self, days):
        today = datetime.now()
        self.entry_to.delete(0, tk.END)
        self.entry_to.insert(0, today.strftime("%Y-%m-%d"))
        self.entry_from.delete(0, tk.END)
        self.entry_from.insert(0, (today - timedelta(days=days)).strftime("%Y-%m-%d"))
        self._refresh()

    def _refresh(self):
        date_from = self.entry_from.get().strip()
        date_to = self.entry_to.get().strip()
        currency = db.get_setting("currency_symbol", "$")

        try:
            summary, by_method = db.get_sales_summary(date_from, date_to)
        except Exception:
            messagebox.showwarning("Fecha invalida", "Usa el formato AAAA-MM-DD para las fechas.")
            return

        self.card_revenue.config(text=f"{currency}{summary['total_revenue']:.2f}")
        self.card_sales.config(text=str(summary["num_sales"]))
        self.card_tax.config(text=f"{currency}{summary['total_tax']:.2f}")
        self.card_discount.config(text=f"{currency}{summary['total_discount']:.2f}")

        self.tree_sales.delete(*self.tree_sales.get_children())
        self._sales_cache = db.get_sales_between(date_from, date_to)
        for sale in self._sales_cache:
            fecha = datetime.fromisoformat(sale["date"]).strftime("%d/%m/%Y %H:%M")
            self.tree_sales.insert("", "end", iid=str(sale["id"]), values=(
                sale["id"], fecha, sale["cashier_name"] or "—", sale["customer_name"] or "Publico en general",
                f"{currency}{sale['total']:.2f}", sale["payment_method"], sale["status"]
            ))

        self.tree_products.delete(*self.tree_products.get_children())
        for p in db.get_best_selling_products(date_from, date_to, limit=20):
            self.tree_products.insert("", "end", values=(
                p["product_name"], p["total_qty"], f"{currency}{p['total_sold']:.2f}"
            ))

        self.tree_methods.delete(*self.tree_methods.get_children())
        for m in by_method:
            self.tree_methods.insert("", "end", values=(
                m["payment_method"], m["cnt"], f"{currency}{m['total']:.2f}"
            ))

    def _show_sale_detail(self, event=None):
        selection = self.tree_sales.selection()
        if not selection:
            return
        sale_id = int(selection[0])
        sale, items = db.get_sale(sale_id)
        if not sale:
            return

        currency = db.get_setting("currency_symbol", "$")
        dialog = tk.Toplevel(self)
        dialog.title(f"Detalle de venta #{sale_id}")
        dialog.geometry("420x420")
        dialog.transient(self)

        fecha = datetime.fromisoformat(sale["date"]).strftime("%d/%m/%Y %H:%M")
        ttk.Label(dialog, text=f"Venta #{sale_id}  ·  {fecha}", style="Subtitle.TLabel").pack(
            anchor="w", padx=15, pady=(15, 10))

        tree = ttk.Treeview(dialog, columns=("p", "c", "t"), show="headings", height=8)
        tree.heading("p", text="Producto")
        tree.heading("c", text="Cant.")
        tree.heading("t", text="Subtotal")
        tree.pack(fill="both", expand=True, padx=15)
        for item in items:
            tree.insert("", "end", values=(item["product_name"], item["quantity"],
                                            f"{currency}{item['subtotal']:.2f}"))

        info = ttk.Frame(dialog)
        info.pack(fill="x", padx=15, pady=15)
        ttk.Label(info, text=f"Subtotal: {currency}{sale['subtotal']:.2f}").pack(anchor="w")
        ttk.Label(info, text=f"Descuento: {currency}{sale['discount']:.2f}").pack(anchor="w")
        ttk.Label(info, text=f"IVA: {currency}{sale['tax']:.2f}").pack(anchor="w")
        ttk.Label(info, text=f"Total: {currency}{sale['total']:.2f}", font=theme.FONT_BOLD).pack(anchor="w")
        ttk.Label(info, text=f"Forma de pago: {sale['payment_method']}").pack(anchor="w", pady=(8, 0))
        ttk.Label(info, text=f"Estado: {sale['status']}").pack(anchor="w")

        if sale["status"] == "completada" and self.app.user["role"] == "admin":
            def cancel():
                if messagebox.askyesno("Cancelar venta",
                                        "¿Seguro que quieres cancelar esta venta? "
                                        "El stock de los productos se regresara al inventario."):
                    db.cancel_sale(sale_id)
                    dialog.destroy()
                    self._refresh()
            btn = ttk.Button(dialog, text="Cancelar esta venta", style="Danger.TButton", command=cancel)
            btn.pack(fill="x", padx=15, pady=(0, 15))
            add_tooltip(btn, "Marca la venta como cancelada y regresa los productos al inventario")

