"""
tooltip.py
Clase reutilizable para mostrar un mensaje flotante (tooltip) cuando el usuario
pone el puntero del mouse sobre cualquier widget (botones, campos, etc).
Esto se usa en todo el programa para explicar que hace cada boton.
"""

import tkinter as tk


class ToolTip:
    """
    Uso:
        boton = ttk.Button(parent, text="Vender")
        ToolTip(boton, "Registra la venta actual y descuenta el inventario")
    """

    def __init__(self, widget, text, delay=400, wraplength=260):
        self.widget = widget
        self.text = text
        self.delay = delay
        self.wraplength = wraplength
        self.tip_window = None
        self.after_id = None

        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, event=None):
        self._unschedule()
        self.after_id = self.widget.after(self.delay, self._show)

    def _unschedule(self):
        if self.after_id:
            self.widget.after_cancel(self.after_id)
            self.after_id = None

    def _show(self):
        if self.tip_window or not self.text:
            return
        x = self.widget.winfo_rootx() + 15
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 8

        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tw.attributes("-topmost", True)

        frame = tk.Frame(tw, background="#1f2937", borderwidth=0)
        frame.pack()
        label = tk.Label(
            frame, text=self.text, justify="left", background="#1f2937",
            foreground="#f9fafb", relief="flat", borderwidth=0,
            wraplength=self.wraplength, font=("Segoe UI", 9), padx=10, pady=6
        )
        label.pack()

    def _hide(self, event=None):
        self._unschedule()
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None

    def update_text(self, new_text):
        self.text = new_text


def add_tooltip(widget, text):
    """Funcion corta de ayuda para agregar un tooltip a cualquier widget."""
    return ToolTip(widget, text)
