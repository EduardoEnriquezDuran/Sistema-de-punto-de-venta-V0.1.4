"""
configuracion_frame.py
Modulo de configuracion general del negocio: datos fiscales que aparecen en
el recibo, moneda, tasa de IVA, y respaldo de la base de datos.
"""

import os
import shutil
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime

import database as db
from tooltip import add_tooltip


class ConfiguracionFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)

        container = ttk.Frame(self, padding=25)
        container.grid(row=0, column=0, sticky="nw")

        ttk.Label(container, text="Datos del negocio", style="Subtitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        self.entries = {}
        fields = [
            ("Nombre del negocio", "business_name"),
            ("Direccion", "business_address"),
            ("Telefono", "business_phone"),
            ("RFC", "business_rfc"),
            ("Simbolo de moneda", "currency_symbol"),
            ("Tasa de IVA (%)", "tax_rate"),
            ("Mensaje al final del recibo", "receipt_footer"),
            ("Precio por hora — renta Xbox", "xbox_price_per_hour"),
        ]
        for i, (label, key) in enumerate(fields, start=1):
            ttk.Label(container, text=label).grid(row=i, column=0, sticky="w", pady=8, padx=(0, 15))
            entry = ttk.Entry(container, width=35)
            entry.insert(0, db.get_setting(key, ""))
            entry.grid(row=i, column=1, sticky="w", pady=8)
            self.entries[key] = entry

        row = len(fields) + 1
        ttk.Label(container, text="El precio de venta ya incluye el IVA").grid(
            row=row, column=0, sticky="w", pady=8)
        self.tax_included_var = tk.BooleanVar(value=db.get_setting("tax_included_in_price", "0") == "1")
        chk = ttk.Checkbutton(container, variable=self.tax_included_var)
        chk.grid(row=row, column=1, sticky="w", pady=8)
        add_tooltip(chk, "Si esta activo, el IVA se calcula como ya incluido en el precio de venta. "
                          "Si esta apagado, el IVA se suma aparte al cobrar.")

        row += 1
        btn_save = ttk.Button(container, text="💾 Guardar configuracion", style="Primary.TButton",
                               command=self._save)
        btn_save.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(20, 10))
        add_tooltip(btn_save, "Guarda los cambios de configuracion del negocio")

        row += 1
        ttk.Separator(container).grid(row=row, column=0, columnspan=2, sticky="ew", pady=15)

        row += 1
        ttk.Label(container, text="Respaldo de informacion", style="Subtitle.TLabel").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(0, 10))

        row += 1
        btn_backup = ttk.Button(container, text="📦 Respaldar base de datos ahora",
                                 command=self._backup_db)
        btn_backup.grid(row=row, column=0, columnspan=2, sticky="ew")
        add_tooltip(btn_backup,
                    "Crea una copia de seguridad de toda la informacion del negocio "
                    "(productos, ventas, clientes) en un archivo que puedes guardar donde quieras")

    def _save(self):
        tax_rate_raw = self.entries["tax_rate"].get().strip()
        price_raw = self.entries["xbox_price_per_hour"].get().strip()

        try:
            tax_rate = float(tax_rate_raw or 0)
        except ValueError:
            messagebox.showwarning("Dato invalido", "La tasa de IVA debe ser un numero."); return
        if tax_rate < 0:
            messagebox.showwarning("Dato invalido", "La tasa de IVA no puede ser negativa."); return

        try:
            xbox_price = float(price_raw or 0)
        except ValueError:
            messagebox.showwarning("Dato invalido", "El precio por hora de Xbox debe ser un numero."); return
        if xbox_price < 0:
            messagebox.showwarning("Dato invalido", "El precio por hora de Xbox no puede ser negativo."); return

        for key, entry in self.entries.items():
            db.set_setting(key, entry.get().strip())
        db.set_setting("tax_included_in_price", "1" if self.tax_included_var.get() else "0")
        self.app.title(f"{db.get_setting('business_name', 'Mi Negocio')} - Punto de Venta")
        messagebox.showinfo("Configuracion guardada", "Los cambios se guardaron correctamente.")

    def _backup_db(self):
        default_name = f"respaldo_pos_{datetime.now().strftime('%Y%m%d_%H%M')}.db"
        path = filedialog.asksaveasfilename(defaultextension=".db", initialfile=default_name,
                                             filetypes=[("Base de datos", "*.db")])
        if not path:
            return
        try:
            shutil.copy(db.DB_NAME, path)
            messagebox.showinfo("Respaldo creado", f"El respaldo se guardo correctamente en:\n{path}")
        except Exception as e:
            messagebox.showerror("Error al respaldar", str(e))
