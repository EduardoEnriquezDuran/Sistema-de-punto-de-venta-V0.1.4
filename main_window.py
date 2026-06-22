"""
main_window.py
Sistema de Punto de Venta — desarrollado por Eduardo Software.

Ventana principal de la aplicacion. Contiene la barra lateral de navegacion
y el area de contenido donde se muestran los distintos modulos: Ventas,
Inventario, Clientes, Proveedores, Caja, Xbox, Resumen, Historial, Reportes,
Usuarios y Configuracion.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

import database as db
import theme
from tooltip import add_tooltip
from app_icon import apply_icon

from ventas_frame import VentasFrame
from inventario_frame import InventarioFrame
from clientes_frame import ClientesFrame
from proveedores_frame import ProveedoresFrame
from caja_frame import CajaFrame
from xbox_frame import XboxFrame
from resumen_frame import ResumenFrame
from historial_frame import HistorialFrame
from reportes_frame import ReportesFrame
from usuarios_frame import UsuariosFrame
from configuracion_frame import ConfiguracionFrame


class MainWindow(tk.Tk):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.title(f"{db.get_setting('business_name', 'Mi Negocio')} - Punto de Venta")
        apply_icon(self)
        self.geometry("1280x800")
        self.minsize(1024, 650)
        self.configure(bg=theme.COLOR_BG)
        theme.apply_theme(self)

        self.frames = {}
        self.sidebar_buttons = {}
        self.current_frame_name = None

        self._build_layout()
        self._build_sidebar()
        self._build_content_area()
        self._update_clock()
        self._refresh_caja_indicator()

        self.show_frame("Resumen" if user["role"] == "admin" else "Ventas")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # -----------------------------------------------------------------
    def _build_layout(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.sidebar = tk.Frame(self, bg=theme.COLOR_SIDEBAR, width=215)
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self.sidebar.grid_propagate(False)

        right_container = ttk.Frame(self)
        right_container.grid(row=0, column=1, sticky="nsew")
        right_container.grid_rowconfigure(1, weight=1)
        right_container.grid_columnconfigure(0, weight=1)

        self.topbar = tk.Frame(right_container, bg=theme.COLOR_WHITE, height=54)
        self.topbar.grid(row=0, column=0, sticky="ew")
        self.topbar.grid_propagate(False)

        self.content_area = ttk.Frame(right_container)
        self.content_area.grid(row=1, column=0, sticky="nsew")
        self.content_area.grid_rowconfigure(0, weight=1)
        self.content_area.grid_columnconfigure(0, weight=1)

        self._build_topbar()

    def _build_topbar(self):
        left = tk.Frame(self.topbar, bg=theme.COLOR_WHITE)
        left.pack(side="left", padx=20)
        self.lbl_title = tk.Label(left, text="", bg=theme.COLOR_WHITE,
                                   font=theme.FONT_SUBTITLE, fg=theme.COLOR_TEXT)
        self.lbl_title.pack(side="left", pady=12)

        right = tk.Frame(self.topbar, bg=theme.COLOR_WHITE)
        right.pack(side="right", padx=20)

        self.lbl_caja = tk.Label(right, text="", bg=theme.COLOR_WHITE, font=theme.FONT_BOLD)
        self.lbl_caja.pack(side="left", padx=(0, 20))

        self.lbl_clock = tk.Label(right, text="", bg=theme.COLOR_WHITE,
                                   font=theme.FONT_NORMAL, fg=theme.COLOR_TEXT_LIGHT)
        self.lbl_clock.pack(side="left", padx=(0, 20))

        user_text = f"👤 {self.user['full_name']}  ·  {self.user['role'].capitalize()}"
        tk.Label(right, text=user_text, bg=theme.COLOR_WHITE, font=theme.FONT_NORMAL).pack(
            side="left", padx=(0, 15))

        btn_logout = ttk.Button(right, text="Cerrar sesion", command=self._logout)
        btn_logout.pack(side="left")
        add_tooltip(btn_logout, "Cierra tu sesion actual y regresa a la pantalla de inicio de sesion")

    def _build_sidebar(self):
        logo_frame = tk.Frame(self.sidebar, bg=theme.COLOR_SIDEBAR, height=70)
        logo_frame.pack(fill="x")
        tk.Label(logo_frame, text="🛒  " + db.get_setting("business_name", "Mi Negocio"),
                 bg=theme.COLOR_SIDEBAR, fg=theme.COLOR_WHITE,
                 font=theme.FONT_BOLD, wraplength=195, justify="left").pack(
            padx=15, pady=20, anchor="w")

        items = []
        if self.user["role"] == "admin":
            items.append(("Resumen", "🏠 Resumen del día",
                          "Tablero con ventas de hoy, turnos activos y productos con stock bajo"))

        items += [
            ("Ventas", "🧾 Ventas", "Pantalla principal para escanear productos y cobrar al cliente"),
            ("Inventario", "📦 Inventario", "Agregar, editar y consultar el stock de tus productos"),
            ("Proveedores", "🚚 Proveedores", "Administra los datos de tus proveedores y que productos les compras"),
            ("Clientes", "👥 Clientes", "Administra los datos y el historial de compra de tus clientes"),
            ("Caja", "💰 Caja", "Abre y cierra tu turno de caja, y registra movimientos de caja chica"),
            ("Xbox", "🎮 Xbox", "Controla las sesiones de renta de Xbox por hora con tiempo automático"),
            ("Historial", "🕘 Historial", "Consulta tus ventas pasadas, productos mas vendidos e ingresos por periodo"),
            ("Reportes", "📊 Reportes", "Genera reportes en PDF o CSV de tus ventas para imprimir, guardar o enviar"),
        ]
        if self.user["role"] == "admin":
            items.append(("Usuarios", "🔑 Usuarios", "Crea y administra las cuentas de empleados"))
            items.append(("Configuracion", "⚙ Configuracion",
                           "Datos del negocio, impuestos, moneda, precio de Xbox y respaldo de informacion"))

        for name, label, tip in items:
            btn = tk.Button(
                self.sidebar, text=label, anchor="w", bg=theme.COLOR_SIDEBAR,
                fg=theme.COLOR_SIDEBAR_TEXT, font=theme.FONT_NORMAL, bd=0,
                activebackground=theme.COLOR_SIDEBAR_ACTIVE, activeforeground=theme.COLOR_WHITE,
                relief="flat", padx=18, pady=11, cursor="hand2",
                command=lambda n=name: self.show_frame(n)
            )
            btn.pack(fill="x")
            add_tooltip(btn, tip)
            self.sidebar_buttons[name] = btn

        # Firma del desarrollador, discreta al pie de la barra lateral
        footer = tk.Label(self.sidebar, text="Desarrollado por Eduardo Software",
                          bg=theme.COLOR_SIDEBAR, fg="#6b7280", font=("Segoe UI", 8))
        footer.pack(side="bottom", pady=10)

    def _build_content_area(self):
        if self.user["role"] == "admin":
            self.frames["Resumen"] = ResumenFrame(self.content_area, self)

        self.frames["Ventas"] = VentasFrame(self.content_area, self)
        self.frames["Inventario"] = InventarioFrame(self.content_area, self)
        self.frames["Proveedores"] = ProveedoresFrame(self.content_area, self)
        self.frames["Clientes"] = ClientesFrame(self.content_area, self)
        self.frames["Caja"] = CajaFrame(self.content_area, self)
        self.frames["Xbox"] = XboxFrame(self.content_area, self)
        self.frames["Historial"] = HistorialFrame(self.content_area, self)
        self.frames["Reportes"] = ReportesFrame(self.content_area, self)
        if self.user["role"] == "admin":
            self.frames["Usuarios"] = UsuariosFrame(self.content_area, self)
            self.frames["Configuracion"] = ConfiguracionFrame(self.content_area, self)

        for frame in self.frames.values():
            frame.grid(row=0, column=0, sticky="nsew")

    # -----------------------------------------------------------------
    def show_frame(self, name):
        if name not in self.frames:
            return
        for n, btn in self.sidebar_buttons.items():
            btn.configure(bg=theme.COLOR_PRIMARY if n == name else theme.COLOR_SIDEBAR,
                          fg=theme.COLOR_WHITE if n == name else theme.COLOR_SIDEBAR_TEXT)

        self.lbl_title.config(text=name)
        frame = self.frames[name]
        frame.tkraise()
        if hasattr(frame, "on_show"):
            frame.on_show()
        self.current_frame_name = name

    def _update_clock(self):
        self.lbl_clock.config(text=datetime.now().strftime("%d/%m/%Y  %H:%M"))
        self.after(1000 * 30, self._update_clock)

    def refresh_caja_indicator(self):
        self._refresh_caja_indicator()

    def _refresh_caja_indicator(self):
        reg = db.get_open_cash_register(self.user["id"])
        if reg:
            self.lbl_caja.config(text="● Mi caja: abierta", fg=theme.COLOR_SUCCESS)
        else:
            self.lbl_caja.config(text="● Mi caja: cerrada", fg=theme.COLOR_DANGER)

    def _logout(self):
        if messagebox.askyesno("Cerrar sesion", "¿Seguro que quieres cerrar tu sesion?"):
            self.destroy()
            import login_flow
            login_flow.start()

    def _on_close(self):
        if messagebox.askyesno("Salir", "¿Seguro que quieres cerrar el programa?"):
            self.destroy()
