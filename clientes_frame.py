"""
clientes_frame.py
Modulo de administracion de clientes: alta, edicion, baja y consulta del
historial de compras de cada cliente.
"""

import tkinter as tk
from tkinter import ttk, messagebox

import database as db
from tooltip import add_tooltip


class ClientesFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.selected_customer = None
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self, padding=(15, 15, 15, 5))
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)

        self.entry_search = ttk.Entry(top)
        self.entry_search.grid(row=0, column=0, sticky="ew")
        self.entry_search.bind("<KeyRelease>", lambda e: self._refresh_table())
        add_tooltip(self.entry_search, "Busca clientes por nombre, telefono o correo electronico")

        table_frame = ttk.Frame(self, padding=(15, 5))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        columns = ("name", "phone", "email")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        headers = {"name": "Nombre", "phone": "Telefono", "email": "Correo"}
        for col in columns:
            self.tree.heading(col, text=headers[col])
            self.tree.column(col, width=200)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda e: self._open_edit_dialog())

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)

        bottom = ttk.Frame(self, padding=15)
        bottom.grid(row=2, column=0, sticky="ew")

        btn_new = ttk.Button(bottom, text="➕ Nuevo cliente", style="Primary.TButton",
                              command=self._open_new_dialog)
        btn_new.pack(side="left", padx=(0, 8))
        add_tooltip(btn_new, "Registra un nuevo cliente en el sistema")

        btn_edit = ttk.Button(bottom, text="✎ Editar", command=self._open_edit_dialog)
        btn_edit.pack(side="left", padx=(0, 8))
        add_tooltip(btn_edit, "Modifica los datos del cliente seleccionado")

        btn_history = ttk.Button(bottom, text="🧾 Ver historial de compras", command=self._show_history)
        btn_history.pack(side="left", padx=(0, 8))
        add_tooltip(btn_history, "Muestra todas las compras anteriores del cliente seleccionado")

        btn_delete = ttk.Button(bottom, text="🗑 Eliminar", style="Danger.TButton",
                                 command=self._delete_customer)
        btn_delete.pack(side="left", padx=(0, 8))
        add_tooltip(btn_delete, "Elimina al cliente seleccionado del sistema")

    def on_show(self):
        self._refresh_table()

    def _refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        text = self.entry_search.get().strip()
        customers = db.search_customers(text) if text else db.get_all_customers()
        for c in customers:
            self.tree.insert("", "end", iid=str(c["id"]),
                              values=(c["name"], c["phone"], c["email"]))

    def _on_select(self, event=None):
        selection = self.tree.selection()
        self.selected_customer = int(selection[0]) if selection else None

    def _get_selected(self):
        if self.selected_customer is None:
            messagebox.showinfo("Selecciona un cliente", "Primero selecciona un cliente de la tabla.")
            return None
        for c in db.get_all_customers():
            if c["id"] == self.selected_customer:
                return c
        return None

    def _open_new_dialog(self):
        self._open_dialog(None)

    def _open_edit_dialog(self):
        customer = self._get_selected()
        if customer:
            self._open_dialog(customer)

    def _open_dialog(self, customer):
        dialog = tk.Toplevel(self)
        dialog.title("Editar cliente" if customer else "Nuevo cliente")
        dialog.geometry("360x320")
        dialog.transient(self)
        dialog.grab_set()

        fields = {}
        for i, (label, key) in enumerate([("Nombre*", "name"), ("Telefono", "phone"), ("Email", "email"),
                                           ("Direccion", "address")]):
            ttk.Label(dialog, text=label).grid(row=i, column=0, sticky="w", padx=15, pady=8)
            entry = ttk.Entry(dialog, width=24)
            entry.grid(row=i, column=1, padx=(0, 15), pady=8)
            if customer:
                entry.insert(0, customer.get(key) or "")
            fields[key] = entry

        def save():
            name = fields["name"].get().strip()
            if not name:
                messagebox.showwarning("Falta informacion", "El nombre es obligatorio.")
                return
            values = (name, fields["phone"].get().strip(), fields["email"].get().strip(),
                      fields["address"].get().strip())
            if customer:
                db.update_customer(customer["id"], *values)
            else:
                db.create_customer(*values)
            dialog.destroy()
            self._refresh_table()

        ttk.Button(dialog, text="Guardar", style="Primary.TButton", command=save).grid(
            row=5, column=0, columnspan=2, sticky="ew", padx=15, pady=20)

    def _delete_customer(self):
        customer = self._get_selected()
        if not customer:
            return
        if messagebox.askyesno("Eliminar cliente", f"¿Seguro que quieres eliminar a '{customer['name']}'?"):
            db.delete_customer(customer["id"])
            self._refresh_table()

    def _show_history(self):
        customer = self._get_selected()
        if not customer:
            return
        history = db.get_customer_purchase_history(customer["id"])

        dialog = tk.Toplevel(self)
        dialog.title(f"Historial de {customer['name']}")
        dialog.geometry("520x420")
        dialog.transient(self)

        currency = db.get_setting("currency_symbol", "$")
        columns = ("fecha", "total", "metodo", "estado")
        tree = ttk.Treeview(dialog, columns=columns, show="headings")
        tree.heading("fecha", text="Fecha")
        tree.heading("total", text="Total")
        tree.heading("metodo", text="Forma de pago")
        tree.heading("estado", text="Estado")
        tree.pack(fill="both", expand=True, padx=15, pady=15)

        if not history:
            ttk.Label(dialog, text="Este cliente aun no tiene compras registradas.").pack(pady=10)

        for sale in history:
            from datetime import datetime
            fecha = datetime.fromisoformat(sale["date"]).strftime("%d/%m/%Y %H:%M")
            tree.insert("", "end", values=(fecha, f"{currency}{sale['total']:.2f}",
                                            sale["payment_method"], sale["status"]))
