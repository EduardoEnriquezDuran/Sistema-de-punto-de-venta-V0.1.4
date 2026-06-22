"""
theme.py
Define colores, fuentes y estilos ttk usados en todo el programa para que
la interfaz se vea consistente, moderna y facil de usar.
"""

import tkinter as tk
from tkinter import ttk

# Paleta de colores
COLOR_BG = "#f3f4f6"          # fondo general
COLOR_SIDEBAR = "#1f2937"     # barra lateral oscura
COLOR_SIDEBAR_TEXT = "#e5e7eb"
COLOR_SIDEBAR_ACTIVE = "#374151"
COLOR_PRIMARY = "#2563eb"     # azul - acciones principales
COLOR_PRIMARY_DARK = "#1d4ed8"
COLOR_SUCCESS = "#16a34a"     # verde - confirmar / cobrar
COLOR_SUCCESS_DARK = "#15803d"
COLOR_DANGER = "#dc2626"      # rojo - cancelar / eliminar
COLOR_DANGER_DARK = "#b91c1c"
COLOR_WARNING = "#d97706"     # naranja - alertas de stock bajo
COLOR_WHITE = "#ffffff"
COLOR_TEXT = "#111827"
COLOR_TEXT_LIGHT = "#6b7280"
COLOR_BORDER = "#d1d5db"
COLOR_ROW_ALT = "#f9fafb"

FONT_NORMAL = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 16, "bold")
FONT_SUBTITLE = ("Segoe UI", 12, "bold")
FONT_BIG_NUMBER = ("Segoe UI", 22, "bold")
FONT_MONO = ("Consolas", 10)


def apply_theme(root):
    """Configura ttk.Style globalmente. Llamar una sola vez al iniciar la app."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(bg=COLOR_BG)

    style.configure(".", font=FONT_NORMAL, background=COLOR_BG)
    style.configure("TFrame", background=COLOR_BG)
    style.configure("TLabel", background=COLOR_BG, foreground=COLOR_TEXT, font=FONT_NORMAL)
    style.configure("Title.TLabel", font=FONT_TITLE, background=COLOR_BG)
    style.configure("Subtitle.TLabel", font=FONT_SUBTITLE, background=COLOR_BG)
    style.configure("BigNumber.TLabel", font=FONT_BIG_NUMBER, background=COLOR_WHITE)
    style.configure("Card.TFrame", background=COLOR_WHITE, relief="flat")

    # Botones
    style.configure("TButton", font=FONT_NORMAL, padding=8)

    style.configure("Primary.TButton", font=FONT_BOLD, padding=10,
                     background=COLOR_PRIMARY, foreground=COLOR_WHITE)
    style.map("Primary.TButton",
              background=[("active", COLOR_PRIMARY_DARK), ("pressed", COLOR_PRIMARY_DARK)],
              foreground=[("disabled", "#cbd5e1")])

    style.configure("Success.TButton", font=FONT_BOLD, padding=10,
                     background=COLOR_SUCCESS, foreground=COLOR_WHITE)
    style.map("Success.TButton",
              background=[("active", COLOR_SUCCESS_DARK), ("pressed", COLOR_SUCCESS_DARK)])

    style.configure("Danger.TButton", font=FONT_BOLD, padding=10,
                     background=COLOR_DANGER, foreground=COLOR_WHITE)
    style.map("Danger.TButton",
              background=[("active", COLOR_DANGER_DARK), ("pressed", COLOR_DANGER_DARK)])

    style.configure("Sidebar.TButton", font=FONT_NORMAL, padding=(14, 12),
                     background=COLOR_SIDEBAR, foreground=COLOR_SIDEBAR_TEXT,
                     borderwidth=0, anchor="w")
    style.map("Sidebar.TButton",
              background=[("active", COLOR_SIDEBAR_ACTIVE)],
              foreground=[("active", COLOR_WHITE)])

    style.configure("SidebarActive.TButton", font=FONT_BOLD, padding=(14, 12),
                     background=COLOR_PRIMARY, foreground=COLOR_WHITE,
                     borderwidth=0, anchor="w")

    # Entradas
    style.configure("TEntry", padding=6, fieldbackground=COLOR_WHITE)
    style.configure("Big.TEntry", padding=12, font=("Segoe UI", 14))

    # Tablas (Treeview)
    style.configure("Treeview", font=FONT_NORMAL, rowheight=28,
                     background=COLOR_WHITE, fieldbackground=COLOR_WHITE)
    style.configure("Treeview.Heading", font=FONT_BOLD, background=COLOR_SIDEBAR,
                     foreground=COLOR_WHITE, padding=8)
    style.map("Treeview", background=[("selected", COLOR_PRIMARY)],
              foreground=[("selected", COLOR_WHITE)])

    # Notebook (pestañas)
    style.configure("TNotebook", background=COLOR_BG, borderwidth=0)
    style.configure("TNotebook.Tab", font=FONT_BOLD, padding=(16, 8))

    return style
