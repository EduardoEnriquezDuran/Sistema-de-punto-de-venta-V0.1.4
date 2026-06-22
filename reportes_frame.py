"""
reportes_frame.py
Modulo dedicado a GENERAR documentos de reporte:
- Reportes de ventas: PDF formal o CSV de un periodo determinado.
- Reportes tecnicos: observaciones/notas internas (por ejemplo, incidentes,
  fallas de equipo, pendientes) que quedan guardadas con fecha y autor para
  el conocimiento de quien las revise despues.

Para solo consultar las ventas pasadas en pantalla, usa el modulo "Historial".
"""

import os
import csv
import platform
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timedelta

import database as db
import theme
import report_pdf_generator
from tooltip import add_tooltip


def _open_file(path):
    try:
        system = platform.system()
        if system == "Windows":
            os.startfile(path)
        elif system == "Darwin":
            subprocess.call(["open", path])
        else:
            subprocess.call(["xdg-open", path])
    except Exception:
        pass


class ReportesFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        notebook = ttk.Notebook(self)
        notebook.grid(row=0, column=0, sticky="nsew")

        sales_tab = ttk.Frame(notebook)
        notebook.add(sales_tab, text="📊 Reportes de ventas")
        self._build_sales_tab(sales_tab)

        technical_tab = ttk.Frame(notebook)
        notebook.add(technical_tab, text="📝 Reportes técnicos")
        self._build_technical_tab(technical_tab)

    # ===================================================================
    # PESTAÑA: REPORTES DE VENTAS
    # ===================================================================
    def _build_sales_tab(self, container):
        container.columnconfigure(0, weight=1)
        container.rowconfigure(4, weight=1)

        intro = ttk.Frame(container, padding=(15, 15, 15, 0))
        intro.grid(row=0, column=0, sticky="ew")
        ttk.Label(intro, text="Genera un reporte formal del periodo que elijas, listo para "
                               "imprimir, guardar o enviar.", foreground=theme.COLOR_TEXT_LIGHT).pack(anchor="w")

        top = ttk.Frame(container, padding=15)
        top.grid(row=1, column=0, sticky="ew")

        ttk.Label(top, text="Desde:").pack(side="left")
        self.entry_from = ttk.Entry(top, width=12)
        self.entry_from.pack(side="left", padx=(5, 15))
        add_tooltip(self.entry_from, "Fecha inicial del periodo que incluira el reporte (formato AAAA-MM-DD)")

        ttk.Label(top, text="Hasta:").pack(side="left")
        self.entry_to = ttk.Entry(top, width=12)
        self.entry_to.pack(side="left", padx=(5, 15))
        add_tooltip(self.entry_to, "Fecha final del periodo que incluira el reporte (formato AAAA-MM-DD)")

        today = datetime.now().strftime("%Y-%m-%d")
        self.entry_from.insert(0, today)
        self.entry_to.insert(0, today)

        for label, days in [("Hoy", 0), ("Ultimos 7 dias", 7), ("Este mes", 30)]:
            btn = ttk.Button(top, text=label, command=lambda d=days: self._set_range(d))
            btn.pack(side="left", padx=(0, 6))
            add_tooltip(btn, f"Ajusta el rango de fechas para generar el reporte de: {label.lower()}")

        actions = ttk.Frame(container, padding=(15, 0, 15, 15))
        actions.grid(row=2, column=0, sticky="new")

        btn_pdf = ttk.Button(actions, text="📄 Generar reporte PDF", style="Primary.TButton",
                              command=self._generate_pdf)
        btn_pdf.pack(side="left", padx=(0, 10))
        add_tooltip(btn_pdf,
                    "Crea un documento PDF con el resumen de ingresos, ventas por forma de pago, "
                    "productos mas vendidos y el detalle completo del periodo seleccionado")

        btn_csv = ttk.Button(actions, text="⬇ Exportar a CSV", command=self._export_csv)
        btn_csv.pack(side="left")
        add_tooltip(btn_csv,
                    "Descarga el detalle de ventas del periodo seleccionado en un archivo CSV para Excel")

        ttk.Separator(container).grid(row=3, column=0, sticky="ew", padx=15)

        list_frame = ttk.Frame(container, padding=15)
        list_frame.grid(row=4, column=0, sticky="nsew")
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(1, weight=1)

        header_row = ttk.Frame(list_frame)
        header_row.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(header_row, text="Reportes PDF generados anteriormente",
                  style="Subtitle.TLabel").pack(side="left")
        btn_refresh = ttk.Button(header_row, text="🔄 Actualizar lista", command=self._refresh_sales_list)
        btn_refresh.pack(side="right")
        add_tooltip(btn_refresh, "Vuelve a leer la carpeta de reportes para ver los archivos mas recientes")

        columns = ("nombre", "fecha")
        self.tree_sales_reports = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")
        self.tree_sales_reports.heading("nombre", text="Archivo")
        self.tree_sales_reports.heading("fecha", text="Generado el")
        self.tree_sales_reports.column("nombre", width=420)
        self.tree_sales_reports.column("fecha", width=180)
        self.tree_sales_reports.grid(row=1, column=0, sticky="nsew")
        self.tree_sales_reports.bind("<Double-1>", lambda e: self._open_selected_sales_report())

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree_sales_reports.yview)
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.tree_sales_reports.configure(yscrollcommand=scrollbar.set)

        bottom = ttk.Frame(list_frame)
        bottom.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        btn_open = ttk.Button(bottom, text="Abrir reporte seleccionado", command=self._open_selected_sales_report)
        btn_open.pack(side="left")
        add_tooltip(btn_open, "Abre el archivo PDF seleccionado de la lista")

    def _set_range(self, days):
        today = datetime.now()
        self.entry_to.delete(0, tk.END)
        self.entry_to.insert(0, today.strftime("%Y-%m-%d"))
        self.entry_from.delete(0, tk.END)
        self.entry_from.insert(0, (today - timedelta(days=days)).strftime("%Y-%m-%d"))

    def _generate_pdf(self):
        date_from = self.entry_from.get().strip()
        date_to = self.entry_to.get().strip()
        try:
            path = report_pdf_generator.generate_sales_report_pdf(date_from, date_to)
        except Exception as e:
            messagebox.showerror("Error al generar el reporte",
                                  f"No se pudo generar el reporte.\nRevisa que las fechas tengan "
                                  f"el formato AAAA-MM-DD.\n\nDetalle: {e}")
            return

        self._refresh_sales_list()
        if messagebox.askyesno("Reporte generado",
                                "El reporte se genero correctamente.\n\n¿Deseas abrirlo ahora?"):
            _open_file(path)

    def _export_csv(self):
        date_from = self.entry_from.get().strip()
        date_to = self.entry_to.get().strip()
        try:
            sales = db.get_sales_between(date_from, date_to)
        except Exception:
            messagebox.showwarning("Fecha invalida", "Usa el formato AAAA-MM-DD para las fechas.")
            return

        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                             initialfile=f"ventas_{date_from}_a_{date_to}.csv")
        if not path:
            return

        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "fecha", "cajero", "cliente", "subtotal", "descuento", "iva",
                              "total", "forma_pago", "estado"])
            for s in sales:
                writer.writerow([s["id"], s["date"], s["cashier_name"], s["customer_name"],
                                  s["subtotal"], s["discount"], s["tax"], s["total"],
                                  s["payment_method"], s["status"]])
        messagebox.showinfo("Exportado", f"El archivo se guardo correctamente en:\n{path}")

    def _refresh_sales_list(self):
        self.tree_sales_reports.delete(*self.tree_sales_reports.get_children())
        folder = report_pdf_generator.REPORTS_DIR
        if not os.path.exists(folder):
            return
        files = [f for f in os.listdir(folder) if f.lower().endswith(".pdf") and not f.startswith("reporte_tecnico_")]
        files.sort(key=lambda f: os.path.getmtime(os.path.join(folder, f)), reverse=True)
        for f in files:
            full_path = os.path.join(folder, f)
            mtime = datetime.fromtimestamp(os.path.getmtime(full_path)).strftime("%d/%m/%Y %H:%M")
            self.tree_sales_reports.insert("", "end", iid=full_path, values=(f, mtime))

    def _open_selected_sales_report(self):
        selection = self.tree_sales_reports.selection()
        if not selection:
            messagebox.showinfo("Selecciona un reporte", "Primero selecciona un reporte de la lista.")
            return
        _open_file(selection[0])

    # ===================================================================
    # PESTAÑA: REPORTES TECNICOS
    # ===================================================================
    def _build_technical_tab(self, container):
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)

        intro = ttk.Frame(container, padding=(15, 15, 15, 0))
        intro.grid(row=0, column=0, sticky="ew")
        ttk.Label(intro, text="Registra observaciones, incidentes o pendientes importantes para "
                               "que queden documentados y los pueda consultar quien los necesite.",
                  foreground=theme.COLOR_TEXT_LIGHT, wraplength=700, justify="left").pack(anchor="w")

        actions = ttk.Frame(container, padding=15)
        actions.grid(row=1, column=0, sticky="ew")

        btn_new = ttk.Button(actions, text="📝 Nuevo reporte técnico", style="Primary.TButton",
                              command=self._open_new_technical_report_dialog)
        btn_new.pack(side="left")
        add_tooltip(btn_new,
                    "Escribe una observacion o nota tecnica que quedara guardada con tu nombre y "
                    "la fecha, para conocimiento de quien la revise despues")

        btn_refresh = ttk.Button(actions, text="🔄 Actualizar lista", command=self._refresh_technical_list)
        btn_refresh.pack(side="left", padx=(10, 0))
        add_tooltip(btn_refresh, "Vuelve a cargar la lista de reportes tecnicos guardados")

        list_frame = ttk.Frame(container, padding=(15, 0, 15, 15))
        list_frame.grid(row=2, column=0, sticky="nsew")
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        columns = ("titulo", "fecha", "autor")
        self.tree_technical = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")
        self.tree_technical.heading("titulo", text="Título")
        self.tree_technical.heading("fecha", text="Fecha")
        self.tree_technical.heading("autor", text="Realizado por")
        self.tree_technical.column("titulo", width=320)
        self.tree_technical.column("fecha", width=150)
        self.tree_technical.column("autor", width=180)
        self.tree_technical.grid(row=0, column=0, sticky="nsew")
        self.tree_technical.bind("<Double-1>", lambda e: self._view_technical_report())

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree_technical.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree_technical.configure(yscrollcommand=scrollbar.set)

        bottom = ttk.Frame(list_frame)
        bottom.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        btn_view = ttk.Button(bottom, text="👁 Ver reporte", command=self._view_technical_report)
        btn_view.pack(side="left")
        add_tooltip(btn_view, "Muestra el contenido completo de la observacion seleccionada")

        if self.app.user["role"] == "admin":
            btn_delete = ttk.Button(bottom, text="🗑 Eliminar", style="Danger.TButton",
                                     command=self._delete_technical_report)
            btn_delete.pack(side="left", padx=(8, 0))
            add_tooltip(btn_delete, "Elimina permanentemente el reporte tecnico seleccionado. Solo administradores.")

    def on_show(self):
        self._refresh_sales_list()
        self._refresh_technical_list()

    def _refresh_technical_list(self):
        self.tree_technical.delete(*self.tree_technical.get_children())
        for r in db.get_all_technical_reports():
            fecha = datetime.fromisoformat(r["date"]).strftime("%d/%m/%Y %H:%M")
            self.tree_technical.insert("", "end", iid=str(r["id"]),
                                        values=(r["title"], fecha, r["author_name"] or "—"))

    def _open_new_technical_report_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Nuevo reporte técnico")
        dialog.geometry("480x440")
        dialog.transient(self)
        dialog.grab_set()

        ttk.Label(dialog, text="Título*").pack(anchor="w", padx=15, pady=(15, 4))
        entry_title = ttk.Entry(dialog)
        entry_title.pack(fill="x", padx=15)
        entry_title.focus()

        ttk.Label(dialog, text="Observación*").pack(anchor="w", padx=15, pady=(15, 4))
        text_frame = ttk.Frame(dialog)
        text_frame.pack(fill="both", expand=True, padx=15)
        text_obs = tk.Text(text_frame, wrap="word", font=theme.FONT_NORMAL, height=10)
        text_obs.pack(side="left", fill="both", expand=True)
        text_scroll = ttk.Scrollbar(text_frame, orient="vertical", command=text_obs.yview)
        text_scroll.pack(side="right", fill="y")
        text_obs.configure(yscrollcommand=text_scroll.set)
        add_tooltip(text_obs, "Escribe aqui los detalles de la observacion, incidente o pendiente")

        def save():
            title = entry_title.get().strip()
            observation = text_obs.get("1.0", "end-1c").strip()
            if not title or not observation:
                messagebox.showwarning("Falta informacion",
                                        "El título y la observación son obligatorios.")
                return

            report_id = db.create_technical_report(self.app.user["id"], title, observation)
            try:
                path = report_pdf_generator.generate_technical_report_pdf(report_id)
            except Exception:
                path = None

            dialog.destroy()
            self._refresh_technical_list()

            if path and messagebox.askyesno("Reporte guardado",
                                             "El reporte técnico se guardó correctamente.\n\n"
                                             "¿Deseas abrirlo en PDF ahora?"):
                _open_file(path)
            else:
                messagebox.showinfo("Reporte guardado", "El reporte técnico se guardó correctamente.")

        ttk.Button(dialog, text="Guardar reporte", style="Success.TButton", command=save).pack(
            fill="x", padx=15, pady=15)

    def _get_selected_technical_id(self):
        selection = self.tree_technical.selection()
        if not selection:
            messagebox.showinfo("Selecciona un reporte", "Primero selecciona un reporte técnico de la lista.")
            return None
        return int(selection[0])

    def _view_technical_report(self):
        report_id = self._get_selected_technical_id()
        if report_id is None:
            return
        report = db.get_technical_report(report_id)
        if not report:
            return

        dialog = tk.Toplevel(self)
        dialog.title(report["title"])
        dialog.geometry("480x420")
        dialog.transient(self)

        fecha = datetime.fromisoformat(report["date"]).strftime("%d/%m/%Y %H:%M")
        ttk.Label(dialog, text=report["title"], style="Subtitle.TLabel", wraplength=440).pack(
            anchor="w", padx=15, pady=(15, 2))
        ttk.Label(dialog, text=f"{fecha}  ·  Realizado por: {report['author_name'] or '—'}",
                  foreground=theme.COLOR_TEXT_LIGHT).pack(anchor="w", padx=15, pady=(0, 10))

        text_frame = ttk.Frame(dialog)
        text_frame.pack(fill="both", expand=True, padx=15)
        text_obs = tk.Text(text_frame, wrap="word", font=theme.FONT_NORMAL)
        text_obs.pack(side="left", fill="both", expand=True)
        text_obs.insert("1.0", report["observation"])
        text_obs.configure(state="disabled")
        text_scroll = ttk.Scrollbar(text_frame, orient="vertical", command=text_obs.yview)
        text_scroll.pack(side="right", fill="y")
        text_obs.configure(yscrollcommand=text_scroll.set)

        def open_pdf():
            path = os.path.join(report_pdf_generator.REPORTS_DIR, f"reporte_tecnico_{report_id}.pdf")
            if os.path.exists(path):
                _open_file(path)
            else:
                messagebox.showwarning("No encontrado", "No se encontro el archivo PDF de este reporte.")

        ttk.Button(dialog, text="Abrir PDF", command=open_pdf).pack(fill="x", padx=15, pady=15)

    def _delete_technical_report(self):
        report_id = self._get_selected_technical_id()
        if report_id is None:
            return
        if messagebox.askyesno("Eliminar reporte técnico",
                                "¿Seguro que quieres eliminar permanentemente este reporte técnico?"):
            db.delete_technical_report(report_id)
            self._refresh_technical_list()
