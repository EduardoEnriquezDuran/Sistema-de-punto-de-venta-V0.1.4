"""
proveedores_frame.py
Modulo de control de proveedores: alta, edicion, baja, y consulta de los
productos que se compran a cada proveedor.
"""
import tkinter as tk
from tkinter import ttk, messagebox
import database as db
import theme
from tooltip import add_tooltip

class ProveedoresFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.selected_id = None
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self, padding=(15,15,15,5))
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)

        self.entry_search = ttk.Entry(top)
        self.entry_search.grid(row=0, column=0, sticky="ew")
        self.entry_search.bind("<KeyRelease>", lambda e: self._refresh_table())
        add_tooltip(self.entry_search, "Busca proveedores por nombre, contacto o telefono")

        table_frame = ttk.Frame(self, padding=(15,5))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        cols = ("name","contact_name","phone","email","address")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="browse")
        headers = {"name":"Nombre","contact_name":"Contacto","phone":"Telefono","email":"Correo","address":"Direccion"}
        widths  = {"name":200,"contact_name":160,"phone":120,"email":180,"address":180}
        for col in cols:
            self.tree.heading(col, text=headers[col])
            self.tree.column(col, width=widths[col])
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda e: self._open_edit_dialog())

        sb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb.set)

        bottom = ttk.Frame(self, padding=15)
        bottom.grid(row=2, column=0, sticky="ew")

        b1 = ttk.Button(bottom, text="➕ Nuevo proveedor", style="Primary.TButton", command=self._open_new_dialog)
        b1.pack(side="left", padx=(0,8))
        add_tooltip(b1, "Registra un proveedor nuevo con sus datos de contacto")

        b2 = ttk.Button(bottom, text="✎ Editar", command=self._open_edit_dialog)
        b2.pack(side="left", padx=(0,8))
        add_tooltip(b2, "Modifica los datos del proveedor seleccionado")

        b3 = ttk.Button(bottom, text="📦 Ver productos", command=self._show_products)
        b3.pack(side="left", padx=(0,8))
        add_tooltip(b3, "Muestra todos los productos del catalogo que estan asignados a este proveedor")

        b4 = ttk.Button(bottom, text="🗑 Eliminar", style="Danger.TButton", command=self._delete)
        b4.pack(side="left")
        add_tooltip(b4, "Elimina el proveedor seleccionado (los productos quedan sin proveedor asignado)")

    def on_show(self):
        self._refresh_table()

    def _refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        text = self.entry_search.get().strip()
        suppliers = db.search_suppliers(text) if text else db.get_all_suppliers()
        for s in suppliers:
            self.tree.insert("","end", iid=str(s["id"]),
                             values=(s["name"],s["contact_name"] or "",s["phone"] or "",
                                     s["email"] or "",s["address"] or ""))

    def _on_select(self, event=None):
        sel = self.tree.selection()
        self.selected_id = int(sel[0]) if sel else None

    def _get_selected(self):
        if self.selected_id is None:
            messagebox.showinfo("Selecciona un proveedor","Primero selecciona un proveedor de la tabla.")
            return None
        return db.get_supplier(self.selected_id)

    def _open_new_dialog(self):  self._open_dialog(None)
    def _open_edit_dialog(self):
        s = self._get_selected()
        if s: self._open_dialog(s)

    def _open_dialog(self, supplier):
        dialog = tk.Toplevel(self)
        dialog.title("Editar proveedor" if supplier else "Nuevo proveedor")
        dialog.geometry("400x400")
        dialog.transient(self)
        dialog.grab_set()

        fields = {}
        for i,(label,key) in enumerate([
            ("Nombre*","name"),("Persona de contacto","contact_name"),
            ("Telefono","phone"),("Correo electronico","email"),
            ("Direccion","address"),("Notas","notes")
        ]):
            ttk.Label(dialog, text=label).grid(row=i, column=0, sticky="w", padx=15, pady=7)
            entry = ttk.Entry(dialog, width=26)
            entry.grid(row=i, column=1, padx=(0,15), pady=7)
            if supplier: entry.insert(0, supplier.get(key) or "")
            fields[key] = entry

        def save():
            name = fields["name"].get().strip()
            if not name:
                messagebox.showwarning("Falta informacion","El nombre del proveedor es obligatorio.")
                return
            vals = (name, fields["contact_name"].get().strip(), fields["phone"].get().strip(),
                    fields["email"].get().strip(), fields["address"].get().strip(), fields["notes"].get().strip())
            if supplier: db.update_supplier(supplier["id"], *vals)
            else:        db.create_supplier(*vals)
            dialog.destroy()
            self._refresh_table()

        ttk.Button(dialog, text="Guardar", style="Primary.TButton", command=save).grid(
            row=6, column=0, columnspan=2, sticky="ew", padx=15, pady=20)

    def _delete(self):
        s = self._get_selected()
        if not s: return
        if messagebox.askyesno("Eliminar proveedor",
                               f"¿Seguro que quieres eliminar a '{s['name']}'?\n"
                               "Los productos asignados a el quedaran sin proveedor."):
            db.delete_supplier(s["id"])
            self._refresh_table()

    def _show_products(self):
        s = self._get_selected()
        if not s: return
        products = db.get_supplier_products(s["id"])
        dialog = tk.Toplevel(self)
        dialog.title(f"Productos de {s['name']}")
        dialog.geometry("520x380")
        dialog.transient(self)

        currency = db.get_setting("currency_symbol","$")
        ttk.Label(dialog, text=f"Proveedor: {s['name']}", style="Subtitle.TLabel").pack(anchor="w",padx=15,pady=(15,5))
        if s.get("phone"):
            ttk.Label(dialog, text=f"Tel: {s['phone']}  |  Contacto: {s.get('contact_name') or '—'}",
                      foreground=theme.COLOR_TEXT_LIGHT).pack(anchor="w",padx=15,pady=(0,10))

        cols = ("barcode","name","category","price","stock")
        tree = ttk.Treeview(dialog, columns=cols, show="headings")
        tree.heading("barcode",text="Codigo"); tree.column("barcode",width=130)
        tree.heading("name",text="Producto");  tree.column("name",width=180)
        tree.heading("category",text="Cat.");  tree.column("category",width=90)
        tree.heading("price",text="Precio");   tree.column("price",width=80,anchor="e")
        tree.heading("stock",text="Stock");    tree.column("stock",width=60,anchor="center")
        tree.pack(fill="both",expand=True,padx=15)

        if not products:
            ttk.Label(dialog,text="Este proveedor no tiene productos asignados aun.").pack(pady=10)
        for p in products:
            tree.insert("","end",values=(p["barcode"],p["name"],p["category"],
                                         f"{currency}{p['sale_price']:.2f}",p["stock"]))

        if s.get("notes"):
            ttk.Label(dialog, text=f"Notas: {s['notes']}",
                      foreground=theme.COLOR_TEXT_LIGHT, wraplength=480).pack(anchor="w",padx=15,pady=(8,5))
