"""
xbox_frame.py
Modulo para el negocio de renta de Xbox por hora. Muestra una tarjeta por
cada estacion (consola). Al iniciar una sesion solo se captura cuanto pago
el cliente: el tiempo que le toca jugar se calcula automaticamente con el
precio por hora configurado (Configuracion -> Precio por hora Xbox). Si el
precio cambia despues, las sesiones que ya estan corriendo conservan el
precio con el que se cobraron; solo las sesiones nuevas usan el precio
actualizado.

Cuando a una sesion le quedan pocos minutos se pone en amarillo, y cuando
se le acaba el tiempo se pone en rojo y se muestra una alerta.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta
import database as db
import theme
from tooltip import add_tooltip

WARNING_MINUTES = 5  # cuando falten estos minutos o menos, la tarjeta se pone en alerta amarilla


class XboxFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.station_cards = {}     # station_id -> dict con widgets de la tarjeta
        self.alerted_sessions = set()  # sesiones a las que ya se les aviso que se acabo el tiempo
        self._build_ui()
        self._tick()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self, padding=(20,15,20,5))
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)

        ttk.Label(top, text="🎮 Renta de Xbox por hora", style="Title.TLabel").grid(row=0, column=0, sticky="w")

        price = db.get_xbox_price_per_hour()
        currency = db.get_setting("currency_symbol","$")
        self.lbl_price = ttk.Label(top, text=f"Precio actual: {currency}{price:.2f} por hora",
                                    foreground=theme.COLOR_TEXT_LIGHT)
        self.lbl_price.grid(row=1, column=0, sticky="w", pady=(2,0))

        btn_add = ttk.Button(top, text="➕ Agregar estación", command=self._add_station)
        btn_add.grid(row=0, column=1, rowspan=2, sticky="e")
        add_tooltip(btn_add, "Agrega una consola nueva al sistema (por ejemplo si compras una quinta Xbox)")

        # Contenedor de tarjetas, con scroll por si hay muchas estaciones
        self.cards_canvas = tk.Canvas(self, bg=theme.COLOR_BG, highlightthickness=0)
        self.cards_canvas.grid(row=1, column=0, sticky="nsew", padx=20, pady=10)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.cards_canvas.yview)
        scrollbar.grid(row=1, column=1, sticky="ns", pady=10)
        self.cards_canvas.configure(yscrollcommand=scrollbar.set)

        self.cards_container = ttk.Frame(self.cards_canvas)
        self.cards_window = self.cards_canvas.create_window((0,0), window=self.cards_container, anchor="nw")
        self.cards_container.bind("<Configure>",
            lambda e: self.cards_canvas.configure(scrollregion=self.cards_canvas.bbox("all")))
        self.cards_canvas.bind("<Configure>",
            lambda e: self.cards_canvas.itemconfig(self.cards_window, width=e.width))

    def on_show(self):
        price = db.get_xbox_price_per_hour()
        currency = db.get_setting("currency_symbol","$")
        self.lbl_price.config(text=f"Precio actual: {currency}{price:.2f} por hora")
        self._rebuild_cards()

    # ── Construccion de tarjetas ─────────────────────────────────────────
    def _rebuild_cards(self):
        for w in self.cards_container.winfo_children(): w.destroy()
        self.station_cards = {}

        stations = db.get_all_xbox_stations()
        cols_per_row = 4
        for i in range(cols_per_row):
            self.cards_container.columnconfigure(i, weight=1)

        for idx, station in enumerate(stations):
            row, col = divmod(idx, cols_per_row)
            self._build_station_card(station, row, col)

        self._refresh_all_cards()

    def _build_station_card(self, station, row, col):
        card = tk.Frame(self.cards_container, bg=theme.COLOR_WHITE, bd=0, relief="flat")
        card.grid(row=row, column=col, sticky="nsew", padx=8, pady=8)
        card.columnconfigure(0, weight=1)

        lbl_name = tk.Label(card, text=station["name"], font=theme.FONT_SUBTITLE,
                            bg=theme.COLOR_WHITE, fg=theme.COLOR_TEXT)
        lbl_name.grid(row=0, column=0, sticky="w", padx=14, pady=(14,2))

        lbl_status = tk.Label(card, text="LIBRE", font=("Segoe UI", 11, "bold"),
                              bg=theme.COLOR_WHITE, fg=theme.COLOR_SUCCESS)
        lbl_status.grid(row=1, column=0, sticky="w", padx=14)

        lbl_timer = tk.Label(card, text="—", font=("Segoe UI", 24, "bold"),
                             bg=theme.COLOR_WHITE, fg=theme.COLOR_TEXT)
        lbl_timer.grid(row=2, column=0, sticky="w", padx=14, pady=(6,2))

        lbl_info = tk.Label(card, text="", font=("Segoe UI", 9), bg=theme.COLOR_WHITE,
                            fg=theme.COLOR_TEXT_LIGHT, justify="left")
        lbl_info.grid(row=3, column=0, sticky="w", padx=14, pady=(0,8))

        # Fila 1: boton principal, ocupa todo el ancho de la tarjeta
        row1 = tk.Frame(card, bg=theme.COLOR_WHITE)
        row1.grid(row=4, column=0, sticky="ew", padx=14, pady=(0,6))
        row1.columnconfigure(0, weight=1)

        btn_start = ttk.Button(row1, text="▶ Iniciar sesión", style="Success.TButton",
                                command=lambda: self._open_start_dialog(station))
        btn_start.grid(row=0, column=0, sticky="ew")
        add_tooltip(btn_start, f"Inicia una sesion en {station['name']}: captura cuanto pago el "
                                f"cliente y el tiempo se calcula automaticamente")

        btn_stop = ttk.Button(row1, text="⏹ Terminar", style="Danger.TButton",
                               command=lambda: self._stop_session(station))
        btn_stop.grid(row=0, column=0, sticky="ew")
        add_tooltip(btn_stop, "Termina la sesion de esta consola manualmente (queda libre)")

        # Fila 2: botones secundarios, mas pequeños, uno al lado del otro
        row2 = tk.Frame(card, bg=theme.COLOR_WHITE)
        row2.grid(row=5, column=0, sticky="ew", padx=14, pady=(0,14))
        row2.columnconfigure(0, weight=1)
        row2.columnconfigure(1, weight=0)

        btn_add_time = ttk.Button(row2, text="+ Tiempo",
                                   command=lambda: self._open_add_time_dialog(station))
        btn_add_time.grid(row=0, column=0, sticky="ew", padx=(0,4))
        add_tooltip(btn_add_time, "El cliente paga mas y se le suma tiempo a la sesion actual")

        btn_rename = ttk.Button(row2, text="✎ Renombrar", width=10,
                                 command=lambda: self._rename_station(station))
        btn_rename.grid(row=0, column=1, sticky="ew")
        add_tooltip(btn_rename, "Cambia el nombre de esta consola")

        self.station_cards[station["id"]] = {
            "card": card, "lbl_status": lbl_status, "lbl_timer": lbl_timer, "lbl_info": lbl_info,
            "btn_start": btn_start, "btn_add_time": btn_add_time, "btn_stop": btn_stop,
            "btn_rename": btn_rename, "station": station,
        }

    # ── Refresco periodico (cronometro en vivo) ─────────────────────────
    def _tick(self):
        self._refresh_all_cards()
        self.after(1000, self._tick)

    def _refresh_all_cards(self):
        if not self.station_cards:
            return
        currency = db.get_setting("currency_symbol","$")
        for station_id, widgets in self.station_cards.items():
            session = db.get_active_xbox_session(station_id)
            card, lbl_status, lbl_timer, lbl_info = (
                widgets["card"], widgets["lbl_status"], widgets["lbl_timer"], widgets["lbl_info"]
            )
            btn_start, btn_add_time, btn_stop = widgets["btn_start"], widgets["btn_add_time"], widgets["btn_stop"]

            if session:
                start = datetime.fromisoformat(session["start_time"])
                end = start + timedelta(minutes=session["minutes_allowed"])
                remaining = end - datetime.now()
                remaining_minutes = remaining.total_seconds() / 60

                if remaining.total_seconds() <= 0:
                    # Tiempo agotado
                    lbl_status.config(text="TIEMPO AGOTADO", fg=theme.COLOR_DANGER)
                    lbl_timer.config(text="00:00", fg=theme.COLOR_DANGER)
                    self._set_card_bg(card, "#fef2f2")
                    if session["id"] not in self.alerted_sessions:
                        self.alerted_sessions.add(session["id"])
                        messagebox.showwarning(
                            "Tiempo agotado",
                            f"⏰ Se acabó el tiempo en {widgets['station']['name']}.\n\n"
                            f"El cliente debe pagar mas tiempo o se debe liberar la consola."
                        )
                elif remaining_minutes <= WARNING_MINUTES:
                    mins, secs = divmod(max(int(remaining.total_seconds()),0), 60)
                    lbl_status.config(text="POR TERMINAR", fg=theme.COLOR_WARNING)
                    lbl_timer.config(text=f"{mins:02d}:{secs:02d}", fg=theme.COLOR_WARNING)
                    self._set_card_bg(card, "#fffbeb")
                else:
                    mins, secs = divmod(int(remaining.total_seconds()), 60)
                    h, m = divmod(mins, 60)
                    timer_text = f"{h:02d}:{m:02d}:{secs:02d}" if h > 0 else f"{m:02d}:{secs:02d}"
                    lbl_status.config(text="EN USO", fg=theme.COLOR_PRIMARY)
                    lbl_timer.config(text=timer_text, fg=theme.COLOR_TEXT)
                    self._set_card_bg(card, theme.COLOR_WHITE)

                lbl_info.config(text=f"Pagó: {currency}{session['amount_paid']:.2f}   "
                                     f"·   Inicio: {start.strftime('%H:%M')}")
                btn_start.grid_remove()
                btn_stop.grid()
                btn_add_time.configure(state="normal")
            else:
                lbl_status.config(text="LIBRE", fg=theme.COLOR_SUCCESS)
                lbl_timer.config(text="—", fg=theme.COLOR_TEXT)
                lbl_info.config(text="")
                self._set_card_bg(card, theme.COLOR_WHITE)
                btn_stop.grid_remove()
                btn_start.grid()
                btn_add_time.configure(state="disabled")

    def _set_card_bg(self, card, color):
        card.configure(bg=color)
        for child in card.winfo_children():
            try:
                child.configure(bg=color)
            except tk.TclError:
                pass
            for sub in child.winfo_children():
                try: sub.configure(bg=color)
                except tk.TclError: pass

    # ── Dialogos ──────────────────────────────────────────────────────────
    def _open_start_dialog(self, station):
        price = db.get_xbox_price_per_hour()
        currency = db.get_setting("currency_symbol","$")

        dialog = tk.Toplevel(self)
        dialog.title(f"Iniciar sesión - {station['name']}")
        dialog.geometry("340x290")
        dialog.transient(self); dialog.grab_set()

        ttk.Label(dialog, text=station["name"], style="Subtitle.TLabel").pack(padx=15,pady=(15,2),anchor="w")
        ttk.Label(dialog, text=f"Precio: {currency}{price:.2f} por hora",
                  foreground=theme.COLOR_TEXT_LIGHT).pack(padx=15,pady=(0,10),anchor="w")

        ttk.Label(dialog, text="¿Cuánto pagó el cliente?").pack(padx=15,anchor="w")
        entry_amount = ttk.Entry(dialog, font=("Segoe UI",14))
        entry_amount.pack(padx=15, fill="x", pady=(4,8))
        entry_amount.focus()
        add_tooltip(entry_amount, "Captura el dinero que te dio el cliente; el tiempo se calcula solo")

        pay_row = ttk.Frame(dialog)
        pay_row.pack(padx=15, anchor="w", pady=(0,4))
        payment_method = tk.StringVar(value="Efectivo")
        for method in ["Efectivo", "Tarjeta", "Transferencia"]:
            ttk.Radiobutton(pay_row, text=method, value=method, variable=payment_method).pack(side="left", padx=(0,8))

        lbl_preview = ttk.Label(dialog, text="", foreground=theme.COLOR_PRIMARY, font=theme.FONT_BOLD)
        lbl_preview.pack(padx=15, anchor="w")

        def update_preview(*a):
            try:
                amount = float(entry_amount.get())
                minutes = (amount / price) * 60 if price > 0 else 0
                h, m = divmod(int(minutes), 60)
                lbl_preview.config(text=f"Tiempo a otorgar: {h}h {m}min" if h else f"Tiempo a otorgar: {m} min")
            except ValueError:
                lbl_preview.config(text="")

        entry_amount.bind("<KeyRelease>", update_preview)

        def confirm():
            try:
                amount = float(entry_amount.get())
            except ValueError:
                messagebox.showwarning("Dato inválido","Captura un monto válido."); return
            if amount <= 0:
                messagebox.showwarning("Dato inválido","El monto debe ser mayor a cero."); return

            cash_reg = db.get_open_cash_register(self.app.user["id"])
            if not cash_reg:
                if messagebox.askyesno("Tu caja está cerrada",
                                        "Necesitas abrir tu turno de caja antes de cobrar una sesión de Xbox.\n\n"
                                        "¿Quieres ir al módulo de Caja ahora?"):
                    dialog.destroy()
                    self.app.show_frame("Caja")
                return

            sid, minutes = db.start_xbox_session(station["id"], self.app.user["id"], amount)
            method = payment_method.get()
            db.create_sale(
                user_id=self.app.user["id"],
                customer_id=None,
                items=[{
                    "product_id": None,
                    "product_name": f"Renta Xbox - {station['name']}",
                    "quantity": 1,
                    "unit_price": amount,
                    "subtotal": amount,
                }],
                subtotal=amount, discount=0, tax=0, total=amount,
                payment_method=method, amount_paid=amount, change_given=0,
                cash_register_id=cash_reg["id"],
            )
            dialog.destroy()
            self._refresh_all_cards()

        ttk.Button(dialog, text="Iniciar sesión", style="Success.TButton", command=confirm).pack(
            padx=15, pady=15, fill="x")
        dialog.bind("<Return>", lambda e: confirm())

    def _open_add_time_dialog(self, station):
        session = db.get_active_xbox_session(station["id"])
        if not session:
            return
        currency = db.get_setting("currency_symbol","$")
        price = session["price_per_hour_used"] or db.get_xbox_price_per_hour()

        dialog = tk.Toplevel(self)
        dialog.title(f"Agregar tiempo - {station['name']}")
        dialog.geometry("320x230")
        dialog.transient(self); dialog.grab_set()

        ttk.Label(dialog, text=f"¿Cuánto más pagó el cliente?\n(Precio de esta sesión: {currency}{price:.2f}/hora)",
                  justify="left").pack(padx=15,pady=(15,8),anchor="w")
        entry = ttk.Entry(dialog, font=("Segoe UI",14))
        entry.pack(padx=15, fill="x"); entry.focus()

        pay_row = ttk.Frame(dialog)
        pay_row.pack(padx=15, anchor="w", pady=(8,0))
        payment_method = tk.StringVar(value="Efectivo")
        for method in ["Efectivo", "Tarjeta", "Transferencia"]:
            ttk.Radiobutton(pay_row, text=method, value=method, variable=payment_method).pack(side="left", padx=(0,8))

        def confirm():
            try: amount = float(entry.get())
            except ValueError: messagebox.showwarning("Dato inválido","Captura un monto válido."); return
            if amount <= 0: messagebox.showwarning("Dato inválido","El monto debe ser mayor a cero."); return

            cash_reg = db.get_open_cash_register(self.app.user["id"])
            if not cash_reg:
                if messagebox.askyesno("Tu caja está cerrada",
                                        "Necesitas abrir tu turno de caja antes de cobrar tiempo adicional.\n\n"
                                        "¿Quieres ir al módulo de Caja ahora?"):
                    dialog.destroy()
                    self.app.show_frame("Caja")
                return

            added_minutes = db.add_time_to_session(session["id"], amount)
            method = payment_method.get()
            db.create_sale(
                user_id=self.app.user["id"],
                customer_id=None,
                items=[{
                    "product_id": None,
                    "product_name": f"Tiempo adicional Xbox - {station['name']}",
                    "quantity": 1,
                    "unit_price": amount,
                    "subtotal": amount,
                }],
                subtotal=amount, discount=0, tax=0, total=amount,
                payment_method=method, amount_paid=amount, change_given=0,
                cash_register_id=cash_reg["id"],
            )
            self.alerted_sessions.discard(session["id"])  # vuelve a avisar cuando se acabe el tiempo nuevo
            dialog.destroy()
            self._refresh_all_cards()
            h, m = divmod(int(added_minutes), 60)
            messagebox.showinfo("Tiempo agregado",
                                f"Se agregaron {h}h {m}min" if h else f"Se agregaron {m} minutos")

        ttk.Button(dialog, text="Agregar tiempo", style="Primary.TButton", command=confirm).pack(
            padx=15,pady=15,fill="x")
        dialog.bind("<Return>", lambda e: confirm())

    def _stop_session(self, station):
        session = db.get_active_xbox_session(station["id"])
        if not session: return
        if messagebox.askyesno("Terminar sesión",
                               f"¿Terminar la sesión actual de {station['name']}?\nLa consola quedará libre."):
            db.end_xbox_session(session["id"])
            self.alerted_sessions.discard(session["id"])
            self._refresh_all_cards()

    def _add_station(self):
        dialog = tk.Toplevel(self)
        dialog.title("Agregar estación")
        dialog.geometry("300x160")
        dialog.transient(self); dialog.grab_set()

        existing = db.get_all_xbox_stations(include_inactive=True)
        suggested = f"Xbox {len(existing)+1}"

        ttk.Label(dialog, text="Nombre de la nueva consola:").pack(padx=15,pady=(15,5),anchor="w")
        entry = ttk.Entry(dialog)
        entry.insert(0, suggested)
        entry.pack(padx=15, fill="x")
        entry.focus()
        entry.select_range(0, tk.END)

        def confirm():
            name = entry.get().strip()
            if not name:
                messagebox.showwarning("Falta dato","El nombre no puede quedar vacío."); return
            db.add_xbox_station(name)
            dialog.destroy()
            self._rebuild_cards()

        ttk.Button(dialog, text="Agregar", style="Primary.TButton", command=confirm).pack(
            padx=15,pady=15,fill="x")
        dialog.bind("<Return>", lambda e: confirm())

    def _rename_station(self, station):
        dialog = tk.Toplevel(self)
        dialog.title("Renombrar estación")
        dialog.geometry("300x150")
        dialog.transient(self); dialog.grab_set()

        ttk.Label(dialog, text="Nuevo nombre:").pack(padx=15,pady=(15,5),anchor="w")
        entry = ttk.Entry(dialog)
        entry.insert(0, station["name"])
        entry.pack(padx=15, fill="x")
        entry.focus(); entry.select_range(0, tk.END)

        def confirm():
            name = entry.get().strip()
            if not name:
                messagebox.showwarning("Falta dato","El nombre no puede quedar vacío."); return
            db.rename_xbox_station(station["id"], name)
            dialog.destroy()
            self._rebuild_cards()

        ttk.Button(dialog, text="Guardar", style="Primary.TButton", command=confirm).pack(
            padx=15,pady=15,fill="x")
        dialog.bind("<Return>", lambda e: confirm())
