"""
resumen_frame.py
Dashboard del dia para el administrador: ventas de hoy, cajas abiertas por
usuario, productos con stock bajo y las ultimas ventas registradas.
Solo visible para el rol administrador.
"""
import tkinter as tk
from tkinter import ttk
from datetime import datetime
import database as db
import theme
from tooltip import add_tooltip

class ResumenFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # ── Cabecera ──────────────────────────────────────────────────
        header = ttk.Frame(self, padding=(20,15,20,0))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        self.lbl_date = ttk.Label(header, text="", style="Title.TLabel")
        self.lbl_date.grid(row=0, column=0, sticky="w")

        btn_refresh = ttk.Button(header, text="🔄 Actualizar", command=self.on_show)
        btn_refresh.grid(row=0, column=1, sticky="e")
        add_tooltip(btn_refresh, "Recarga todos los datos del resumen del dia actual")

        # ── Tarjetas resumen ──────────────────────────────────────────
        cards_frame = ttk.Frame(self, padding=(20,12,20,0))
        cards_frame.grid(row=1, column=0, sticky="ew")
        for i in range(4): cards_frame.columnconfigure(i, weight=1)

        self.card_revenue   = self._card(cards_frame, 0, "💰 Ingresos hoy")
        self.card_sales     = self._card(cards_frame, 1, "🧾 Ventas realizadas")
        self.card_open_regs = self._card(cards_frame, 2, "💵 Cajas abiertas")
        self.card_low_stock = self._card(cards_frame, 3, "⚠ Productos con stock bajo")

        # ── Contenido detallado ───────────────────────────────────────
        content = ttk.Frame(self, padding=(20,12,20,20))
        content.grid(row=2, column=0, sticky="nsew")
        content.columnconfigure(0, weight=3)
        content.columnconfigure(1, weight=2)
        content.rowconfigure(0, weight=1)
        content.rowconfigure(1, weight=1)

        # Ultimas ventas
        left_top = ttk.Frame(content)
        left_top.grid(row=0, column=0, sticky="nsew", padx=(0,10))
        left_top.rowconfigure(1, weight=1)
        left_top.columnconfigure(0, weight=1)
        ttk.Label(left_top, text="Ultimas ventas del dia", style="Subtitle.TLabel").grid(row=0, column=0, sticky="w", pady=(0,6))

        cols = ("id","hora","cajero","total","metodo")
        self.tree_sales = ttk.Treeview(left_top, columns=cols, show="headings", height=8)
        self.tree_sales.heading("id",    text="#");      self.tree_sales.column("id",    width=40)
        self.tree_sales.heading("hora",  text="Hora");   self.tree_sales.column("hora",  width=70)
        self.tree_sales.heading("cajero",text="Cajero"); self.tree_sales.column("cajero",width=130)
        self.tree_sales.heading("total", text="Total");  self.tree_sales.column("total", width=90, anchor="e")
        self.tree_sales.heading("metodo",text="Pago");   self.tree_sales.column("metodo",width=90)
        self.tree_sales.grid(row=1, column=0, sticky="nsew")
        sb1 = ttk.Scrollbar(left_top, orient="vertical", command=self.tree_sales.yview)
        sb1.grid(row=1, column=1, sticky="ns")
        self.tree_sales.configure(yscrollcommand=sb1.set)

        # Cajas abiertas por usuario
        right_top = ttk.Frame(content)
        right_top.grid(row=0, column=1, sticky="nsew")
        right_top.rowconfigure(1, weight=1)
        right_top.columnconfigure(0, weight=1)
        ttk.Label(right_top, text="Turnos activos", style="Subtitle.TLabel").grid(row=0, column=0, sticky="w", pady=(0,6))

        cols2 = ("usuario","apertura","fondo")
        self.tree_regs = ttk.Treeview(right_top, columns=cols2, show="headings", height=8)
        self.tree_regs.heading("usuario",  text="Usuario");     self.tree_regs.column("usuario",  width=130)
        self.tree_regs.heading("apertura", text="Hora apertura");self.tree_regs.column("apertura",width=110)
        self.tree_regs.heading("fondo",    text="Fondo");       self.tree_regs.column("fondo",    width=80, anchor="e")
        self.tree_regs.grid(row=1, column=0, sticky="nsew")

        # Stock bajo
        left_bot = ttk.Frame(content)
        left_bot.grid(row=1, column=0, sticky="nsew", padx=(0,10), pady=(12,0))
        left_bot.rowconfigure(1, weight=1)
        left_bot.columnconfigure(0, weight=1)
        ttk.Label(left_bot, text="Productos con stock bajo", style="Subtitle.TLabel").grid(row=0, column=0, sticky="w", pady=(0,6))

        cols3 = ("nombre","stock","minimo","proveedor")
        self.tree_stock = ttk.Treeview(left_bot, columns=cols3, show="headings", height=7)
        self.tree_stock.heading("nombre",    text="Producto");    self.tree_stock.column("nombre",   width=200)
        self.tree_stock.heading("stock",     text="Stock actual");self.tree_stock.column("stock",    width=90, anchor="center")
        self.tree_stock.heading("minimo",    text="Minimo");      self.tree_stock.column("minimo",   width=80, anchor="center")
        self.tree_stock.heading("proveedor", text="Proveedor");   self.tree_stock.column("proveedor",width=140)
        self.tree_stock.grid(row=1, column=0, sticky="nsew")
        self.tree_stock.tag_configure("sin_stock", foreground=theme.COLOR_DANGER)
        sb2 = ttk.Scrollbar(left_bot, orient="vertical", command=self.tree_stock.yview)
        sb2.grid(row=1, column=1, sticky="ns")
        self.tree_stock.configure(yscrollcommand=sb2.set)

    def _card(self, parent, col, title):
        card = ttk.Frame(parent, style="Card.TFrame", padding=15)
        card.grid(row=0, column=col, sticky="ew", padx=5)
        ttk.Label(card, text=title, background=theme.COLOR_WHITE,
                  foreground=theme.COLOR_TEXT_LIGHT, font=("Segoe UI",9)).pack(anchor="w")
        lbl = ttk.Label(card, text="—", style="BigNumber.TLabel")
        lbl.pack(anchor="w", pady=(4,0))
        return lbl

    def on_show(self):
        currency = db.get_setting("currency_symbol","$")
        today    = datetime.now().strftime("%d/%m/%Y")
        self.lbl_date.config(text=f"Resumen del dia  —  {today}")

        # Ventas hoy
        summary, last_sales = db.get_today_summary()
        self.card_revenue.config(text=f"{currency}{summary['total_revenue']:.2f}")
        self.card_sales.config(text=str(summary["num_sales"]))

        self.tree_sales.delete(*self.tree_sales.get_children())
        for s in last_sales:
            hora = datetime.fromisoformat(s["date"]).strftime("%H:%M")
            self.tree_sales.insert("","end", values=(s["id"], hora, s["cashier_name"] or "—",
                                                      f"{currency}{s['total']:.2f}", s["payment_method"]))

        # Cajas abiertas
        open_regs = db.get_all_open_cash_registers()
        self.card_open_regs.config(text=str(len(open_regs)))
        self.tree_regs.delete(*self.tree_regs.get_children())
        for r in open_regs:
            apertura = datetime.fromisoformat(r["open_datetime"]).strftime("%H:%M")
            self.tree_regs.insert("","end", values=(r["user_name"] or "—", apertura,
                                                     f"{currency}{r['opening_amount']:.2f}"))

        # Stock bajo
        low = db.get_low_stock_products()
        self.card_low_stock.config(text=str(len(low)),
                                    foreground=theme.COLOR_DANGER if low else theme.COLOR_SUCCESS)
        self.tree_stock.delete(*self.tree_stock.get_children())
        for p in low:
            tag = ("sin_stock",) if p["stock"] <= 0 else ()
            self.tree_stock.insert("","end", tags=tag,
                                    values=(p["name"], p["stock"], p["min_stock"],
                                            p.get("supplier_name") or "Sin proveedor"))
