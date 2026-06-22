"""
caja_frame.py
- Cada usuario maneja su propio turno de caja de forma independiente.
- Administrador ve TODAS las cajas abiertas y todo el historial.
- Cajero solo ve su propia caja y su propio historial.
- Caja chica: registra ingresos o gastos en efectivo durante el turno
  (se descuentan/suman al efectivo esperado en el corte).
- Al cerrar la caja se genera un PDF del corte automaticamente.
"""
import os, platform, subprocess
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import database as db, theme, report_pdf_generator
from tooltip import add_tooltip

def _open_file(path):
    try:
        s = platform.system()
        if s=="Windows": os.startfile(path)
        elif s=="Darwin": subprocess.call(["open",path])
        else: subprocess.call(["xdg-open",path])
    except: pass

class CajaFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Panel de estado (se reconstruye en cada refresh)
        self.status_frame = ttk.Frame(self, padding=20, style="Card.TFrame")
        self.status_frame.grid(row=0, column=0, sticky="ew", padx=20, pady=20)
        self.status_frame.columnconfigure(1, weight=1)

        # Panel historial
        hist = ttk.Frame(self, padding=(20,0,20,5))
        hist.grid(row=1, column=0, sticky="nsew")
        hist.rowconfigure(1, weight=1)
        hist.columnconfigure(0, weight=1)

        hdr = ttk.Frame(hist)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0,8))
        hdr.columnconfigure(0, weight=1)

        self.lbl_hist_title = ttk.Label(hdr, text="Historial de turnos", style="Subtitle.TLabel")
        self.lbl_hist_title.grid(row=0, column=0, sticky="w")

        if self.app.user["role"] == "admin":
            btn_clear = ttk.Button(hdr, text="🗑 Limpiar historial", style="Danger.TButton",
                                    command=self._clear_history)
            btn_clear.grid(row=0, column=1, sticky="e")
            add_tooltip(btn_clear, "Borra el historial de turnos cerrados. Solo administradores.")

        cols = ("usuario","apertura","cierre","fondo","esperado","contado","diferencia","cerrado_por")
        self.tree = ttk.Treeview(hist, columns=cols, show="headings", selectmode="browse")
        hdrs = {"usuario":"Usuario","apertura":"Apertura","cierre":"Cierre",
                "fondo":"Fondo","esperado":"Esperado","contado":"Contado",
                "diferencia":"Diferencia","cerrado_por":"Cerrado por"}
        for col in cols:
            self.tree.heading(col, text=hdrs[col])
            self.tree.column(col, width=105)
        self.tree.grid(row=1, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda e: self._open_history_pdf())
        self.tree.tag_configure("diff", foreground=theme.COLOR_WARNING)

        sb = ttk.Scrollbar(hist, orient="vertical", command=self.tree.yview)
        sb.grid(row=1, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb.set)

        bot = ttk.Frame(self, padding=(20,4,20,15))
        bot.grid(row=2, column=0, sticky="ew")
        btn_pdf = ttk.Button(bot, text="📄 Abrir PDF del turno seleccionado", command=self._open_history_pdf)
        btn_pdf.pack(side="left")
        add_tooltip(btn_pdf, "Abre el PDF del corte de caja del turno seleccionado en el historial")

    def on_show(self):
        self._refresh()

    # ── Refresh principal ─────────────────────────────────────────────────
    def _refresh(self):
        for w in self.status_frame.winfo_children(): w.destroy()
        currency = db.get_setting("currency_symbol","$")
        is_admin = self.app.user["role"] == "admin"
        uid      = self.app.user["id"]
        reg      = db.get_open_cash_register(uid)

        if is_admin:
            # El admin ve TODAS las cajas abiertas, no solo la suya
            open_regs = db.get_all_open_cash_registers()
            ttk.Label(self.status_frame, text="Estado general de cajas:", style="Subtitle.TLabel",
                      background=theme.COLOR_WHITE).grid(row=0, column=0, columnspan=3, sticky="w")

            if not open_regs:
                ttk.Label(self.status_frame, text="No hay ninguna caja abierta en este momento.",
                          background=theme.COLOR_WHITE, foreground=theme.COLOR_TEXT_LIGHT).grid(
                    row=1, column=0, columnspan=3, sticky="w", pady=(8,10))
            else:
                for i, r in enumerate(open_regs, start=1):
                    since = datetime.fromisoformat(r["open_datetime"]).strftime("%H:%M")
                    lbl = ttk.Label(self.status_frame,
                                    text=f"  ● {r['user_name']}  —  abierta desde {since}  |  fondo: {currency}{r['opening_amount']:.2f}",
                                    background=theme.COLOR_WHITE, foreground=theme.COLOR_SUCCESS, font=theme.FONT_BOLD)
                    lbl.grid(row=i, column=0, columnspan=3, sticky="w", pady=2)

            # El admin siempre puede abrir SU propia caja
            row_btn = len(open_regs) + 2
            if reg:
                b = ttk.Button(self.status_frame, text="🔒 Cerrar mi turno", style="Danger.TButton",
                                command=lambda: self._open_close_dialog(reg))
                b.grid(row=row_btn, column=0, sticky="w", pady=(12,0))
                add_tooltip(b, "Cierra tu turno de caja, cuenta el efectivo y genera el PDF del corte")

                b2 = ttk.Button(self.status_frame, text="💵 Caja chica",
                                  command=lambda: self._open_petty_cash_dialog(reg))
                b2.grid(row=row_btn, column=1, sticky="w", pady=(12,0), padx=(10,0))
                add_tooltip(b2, "Registra un gasto o ingreso de efectivo durante este turno (caja chica)")
            else:
                b = ttk.Button(self.status_frame, text="🔓 Abrir mi turno", style="Success.TButton",
                                command=self._open_open_dialog)
                b.grid(row=row_btn, column=0, sticky="w", pady=(12,0))
                add_tooltip(b, "Abre tu turno de caja personal con un fondo inicial de efectivo")

        else:
            # Vista de cajero: solo su propia caja
            ttk.Label(self.status_frame, text="Mi turno de caja:", style="Subtitle.TLabel",
                      background=theme.COLOR_WHITE).grid(row=0, column=0, sticky="w")

            if reg:
                since = datetime.fromisoformat(reg["open_datetime"]).strftime("%d/%m/%Y %H:%M")
                ttk.Label(self.status_frame, text="ABIERTO", foreground=theme.COLOR_SUCCESS,
                          font=theme.FONT_BOLD, background=theme.COLOR_WHITE).grid(row=0, column=1, sticky="w")
                ttk.Label(self.status_frame, text=f"Desde: {since}  |  Fondo: {currency}{reg['opening_amount']:.2f}",
                          background=theme.COLOR_WHITE).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6,10))

                row_btns = ttk.Frame(self.status_frame, style="Card.TFrame")
                row_btns.grid(row=2, column=0, columnspan=2, sticky="w")

                b1 = ttk.Button(row_btns, text="🔒 Cerrar mi turno", style="Danger.TButton",
                                  command=lambda: self._open_close_dialog(reg))
                b1.pack(side="left")
                add_tooltip(b1, "Cierra tu turno, cuenta el efectivo real y genera el PDF del corte")

                b2 = ttk.Button(row_btns, text="💵 Caja chica", command=lambda: self._open_petty_cash_dialog(reg))
                b2.pack(side="left", padx=(10,0))
                add_tooltip(b2, "Registra un gasto o ingreso de efectivo en tu turno (caja chica)")
            else:
                ttk.Label(self.status_frame, text="CERRADO", foreground=theme.COLOR_DANGER,
                          font=theme.FONT_BOLD, background=theme.COLOR_WHITE).grid(row=0, column=1, sticky="w")
                ttk.Label(self.status_frame, text="Necesitas abrir tu turno para poder registrar ventas.",
                          background=theme.COLOR_WHITE).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6,10))
                b = ttk.Button(self.status_frame, text="🔓 Abrir mi turno", style="Success.TButton",
                                command=self._open_open_dialog)
                b.grid(row=2, column=0, columnspan=2, sticky="w")
                add_tooltip(b, "Inicia tu turno de caja capturando el fondo de efectivo inicial")

        self.app.refresh_caja_indicator()
        self._refresh_history()

    def _refresh_history(self):
        self.tree.delete(*self.tree.get_children())
        currency  = db.get_setting("currency_symbol","$")
        is_admin  = self.app.user["role"] == "admin"
        user_id   = None if is_admin else self.app.user["id"]
        for reg in db.get_cash_register_history(user_id=user_id):
            apertura = datetime.fromisoformat(reg["open_datetime"]).strftime("%d/%m/%y %H:%M")
            cierre   = datetime.fromisoformat(reg["close_datetime"]).strftime("%d/%m/%y %H:%M") \
                       if reg["close_datetime"] else "—"
            esperado = f"{currency}{reg['closing_amount_expected']:.2f}" \
                       if reg["closing_amount_expected"] is not None else "—"
            contado  = f"{currency}{reg['closing_amount_actual']:.2f}" \
                       if reg["closing_amount_actual"] is not None else "—"
            diff     = f"{currency}{reg['difference']:.2f}" if reg["difference"] is not None else "—"
            tag = ("diff",) if reg["difference"] is not None and abs(reg["difference"]) > 0.01 else ()
            self.tree.insert("","end", iid=str(reg["id"]), tags=tag, values=(
                reg["user_name"] or "", apertura, cierre,
                f"{currency}{reg['opening_amount']:.2f}", esperado, contado, diff,
                reg.get("closed_by_name") or ""
            ))

    # ── Dialogo abrir turno ───────────────────────────────────────────────
    def _open_open_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Abrir turno de caja")
        dialog.geometry("340x200")
        dialog.transient(self); dialog.grab_set()

        ttk.Label(dialog, text=f"Cajero: {self.app.user['full_name']}", font=theme.FONT_BOLD).pack(padx=15,pady=(15,5),anchor="w")
        ttk.Label(dialog, text="Fondo inicial de efectivo ($):").pack(padx=15,pady=(5,3),anchor="w")
        entry = ttk.Entry(dialog); entry.pack(padx=15,fill="x"); entry.insert(0,"0"); entry.focus()

        def confirm():
            try: amount = float(entry.get())
            except ValueError: messagebox.showwarning("Dato invalido","Captura un monto valido."); return
            if amount < 0:
                messagebox.showwarning("Dato invalido","El fondo inicial no puede ser negativo."); return
            db.open_cash_register(self.app.user["id"], amount)
            dialog.destroy(); self._refresh()

        ttk.Button(dialog, text="Abrir turno", style="Success.TButton", command=confirm).pack(padx=15,pady=20,fill="x")
        dialog.bind("<Return>", lambda e: confirm())

    # ── Dialogo cerrar turno ──────────────────────────────────────────────
    def _open_close_dialog(self, reg):
        currency = db.get_setting("currency_symbol","$")
        pc       = db.get_petty_cash_summary(reg["id"])
        dialog   = tk.Toplevel(self)
        dialog.title("Cerrar turno de caja"); dialog.geometry("380x340")
        dialog.transient(self); dialog.grab_set()

        ttk.Label(dialog, text=f"Fondo inicial: {currency}{reg['opening_amount']:.2f}").pack(padx=15,pady=(15,2),anchor="w")
        if pc["num_movements"] > 0:
            ttk.Label(dialog, text=f"Gastos caja chica: {currency}{abs(pc['total_expenses']):.2f}  |  Ingresos: {currency}{pc['total_income']:.2f}",
                      foreground=theme.COLOR_TEXT_LIGHT).pack(padx=15,pady=(0,5),anchor="w")
        ttk.Label(dialog, text="Cuenta el efectivo que hay en caja ahora y capturalo:").pack(padx=15,pady=(8,3),anchor="w")
        entry = ttk.Entry(dialog); entry.pack(padx=15,fill="x"); entry.focus()
        ttk.Label(dialog, text="Notas (opcional):").pack(padx=15,pady=(12,3),anchor="w")
        entry_notes = ttk.Entry(dialog); entry_notes.pack(padx=15,fill="x")

        def confirm():
            try: actual = float(entry.get())
            except ValueError: messagebox.showwarning("Dato invalido","Captura un monto valido."); return
            if actual < 0:
                messagebox.showwarning("Dato invalido","El efectivo contado no puede ser negativo."); return
            expected, diff = db.close_cash_register(reg["id"], actual, self.app.user["id"], entry_notes.get().strip())
            dialog.destroy()
            try: pdf_path = report_pdf_generator.generate_cash_register_pdf(reg["id"])
            except: pdf_path = None

            if abs(diff) < 0.01:   resultado = "El corte coincide exactamente. ¡Bien hecho!"
            elif diff > 0:          resultado = f"Sobrante de {currency}{diff:.2f} (esperado {currency}{expected:.2f})."
            else:                   resultado = f"Faltante de {currency}{abs(diff):.2f} (esperado {currency}{expected:.2f})."

            self._refresh()
            if pdf_path and messagebox.askyesno("Turno cerrado", resultado+"\n\nSe genero el PDF del corte.\n¿Deseas abrirlo?"):
                _open_file(pdf_path)
            else:
                messagebox.showinfo("Turno cerrado", resultado)

        ttk.Button(dialog, text="Cerrar turno", style="Danger.TButton", command=confirm).pack(padx=15,pady=20,fill="x")
        dialog.bind("<Return>", lambda e: confirm())

    # ── Dialogo caja chica ────────────────────────────────────────────────
    def _open_petty_cash_dialog(self, reg):
        currency = db.get_setting("currency_symbol","$")
        dialog   = tk.Toplevel(self)
        dialog.title("Caja chica"); dialog.geometry("460x480")
        dialog.transient(self); dialog.grab_set()

        ttk.Label(dialog, text="Caja chica — movimientos del turno actual", style="Subtitle.TLabel").pack(padx=15,pady=(15,5),anchor="w")

        # Lista de movimientos
        cols = ("concepto","monto","quien","hora")
        tree = ttk.Treeview(dialog, columns=cols, show="headings", height=7)
        tree.heading("concepto",text="Concepto"); tree.column("concepto",width=190)
        tree.heading("monto",   text="Monto");    tree.column("monto",   width=90, anchor="e")
        tree.heading("quien",   text="Registrado por"); tree.column("quien",width=120)
        tree.heading("hora",    text="Hora");     tree.column("hora",    width=65)
        tree.pack(fill="x",padx=15)
        tree.tag_configure("gasto",  foreground=theme.COLOR_DANGER)
        tree.tag_configure("ingreso",foreground=theme.COLOR_SUCCESS)

        self._lbl_pc_summary = ttk.Label(dialog, text="", foreground=theme.COLOR_TEXT_LIGHT)
        self._lbl_pc_summary.pack(anchor="w", padx=15, pady=(4,0))
        self._pc_tree = tree
        self._pc_reg  = reg
        self._pc_currency = currency
        self._refresh_petty_cash_list()

        ttk.Separator(dialog).pack(fill="x", padx=15, pady=10)
        ttk.Label(dialog, text="Agregar movimiento:", font=theme.FONT_BOLD).pack(padx=15,anchor="w")

        form = ttk.Frame(dialog)
        form.pack(fill="x",padx=15,pady=8)
        ttk.Label(form, text="Concepto*:").grid(row=0,column=0,sticky="w",pady=4)
        entry_concept = ttk.Entry(form, width=28)
        entry_concept.grid(row=0,column=1,padx=(8,0),pady=4)

        ttk.Label(form, text="Monto ($)*:").grid(row=1,column=0,sticky="w",pady=4)
        entry_amount = ttk.Entry(form, width=14)
        entry_amount.grid(row=1,column=1,sticky="w",padx=(8,0),pady=4)

        tipo_var = tk.StringVar(value="gasto")
        r1 = ttk.Radiobutton(form, text="Gasto (sale de caja)", value="gasto", variable=tipo_var)
        r2 = ttk.Radiobutton(form, text="Ingreso (entra a caja)", value="ingreso", variable=tipo_var)
        r1.grid(row=2,column=0,columnspan=2,sticky="w",pady=2)
        r2.grid(row=3,column=0,columnspan=2,sticky="w",pady=2)
        add_tooltip(r1, "Un gasto reduce el efectivo esperado en caja (gasolina, materiales, etc.)")
        add_tooltip(r2, "Un ingreso adicional al que llego por ventas (deposito de fondo extra, etc.)")

        def add_movement():
            concept = entry_concept.get().strip()
            if not concept: messagebox.showwarning("Falta dato","El concepto es obligatorio."); return
            try: amount = abs(float(entry_amount.get()))
            except ValueError: messagebox.showwarning("Monto invalido","Captura un numero valido."); return
            if amount <= 0: messagebox.showwarning("Monto invalido","El monto debe ser mayor a cero."); return
            final_amount = -amount if tipo_var.get()=="gasto" else amount
            db.add_petty_cash_movement(reg["id"], self.app.user["id"], concept, final_amount)
            entry_concept.delete(0,tk.END); entry_amount.delete(0,tk.END)
            self._refresh_petty_cash_list()

        def delete_movement():
            sel = tree.selection()
            if not sel: return
            if messagebox.askyesno("Eliminar movimiento","¿Seguro que quieres eliminar este movimiento?"):
                db.delete_petty_cash_movement(int(sel[0]))
                self._refresh_petty_cash_list()

        btn_row = ttk.Frame(dialog)
        btn_row.pack(fill="x",padx=15,pady=(0,15))
        ba = ttk.Button(btn_row, text="➕ Agregar movimiento", style="Primary.TButton", command=add_movement)
        ba.pack(side="left")
        add_tooltip(ba,"Guarda el gasto o ingreso capturado en la caja chica de este turno")
        bd = ttk.Button(btn_row, text="🗑 Eliminar seleccionado", command=delete_movement)
        bd.pack(side="left", padx=(10,0))
        add_tooltip(bd,"Elimina el movimiento de caja chica seleccionado de la lista")

    def _refresh_petty_cash_list(self):
        tree     = self._pc_tree
        currency = self._pc_currency
        reg      = self._pc_reg
        tree.delete(*tree.get_children())
        for m in db.get_petty_cash_movements(reg["id"]):
            hora = datetime.fromisoformat(m["date"]).strftime("%H:%M")
            tag  = "gasto" if m["amount"] < 0 else "ingreso"
            tree.insert("","end", iid=str(m["id"]), tags=(tag,),
                        values=(m["concept"], f"{currency}{m['amount']:.2f}", m["user_name"] or "—", hora))
        pc = db.get_petty_cash_summary(reg["id"])
        self._lbl_pc_summary.config(
            text=f"Gastos: {currency}{abs(pc['total_expenses']):.2f}  |  Ingresos: {currency}{pc['total_income']:.2f}  |  {pc['num_movements']} movimiento(s)")

    # ── Abrir PDF ─────────────────────────────────────────────────────────
    def _open_history_pdf(self):
        sel = self.tree.selection()
        if not sel: messagebox.showinfo("Selecciona un turno","Selecciona un turno del historial."); return
        path = os.path.join(report_pdf_generator.REPORTS_DIR, f"corte_caja_{sel[0]}.pdf")
        if os.path.exists(path): _open_file(path)
        else: messagebox.showwarning("No encontrado","Este turno no tiene un PDF generado todavia.")

    def _clear_history(self):
        uid = None if self.app.user["role"]=="admin" else self.app.user["id"]
        if messagebox.askyesno("Limpiar historial",
                               "¿Borrar permanentemente el historial de turnos ya cerrados?"):
            db.clear_closed_cash_registers(uid)
            self._refresh()
