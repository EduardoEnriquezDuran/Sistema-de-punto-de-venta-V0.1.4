"""
inventario_frame.py
Modulo de inventario: alta, edicion y baja de productos, control de stock,
alertas de stock bajo, y exportacion/importacion de catalogo en CSV.
"""

import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import database as db
import theme
from tooltip import add_tooltip


class InventarioFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.selected_product = None
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self, padding=(15, 15, 15, 5))
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)

        search_row = ttk.Frame(top)
        search_row.grid(row=0, column=0, sticky="ew")
        search_row.columnconfigure(0, weight=1)

        self.entry_search = ttk.Entry(search_row)
        self.entry_search.grid(row=0, column=0, sticky="ew")
        self.entry_search.bind("<KeyRelease>", lambda e: self._refresh_table())
        add_tooltip(self.entry_search, "Busca productos por nombre, codigo de barras o categoria")

        btn_low_stock = ttk.Button(search_row, text="⚠ Ver stock bajo", command=self._show_low_stock_only)
        btn_low_stock.grid(row=0, column=1, padx=(8, 0))
        add_tooltip(btn_low_stock, "Muestra solo los productos que estan en su nivel minimo o por debajo")

        btn_all = ttk.Button(search_row, text="Ver todos", command=self._refresh_table)
        btn_all.grid(row=0, column=2, padx=(8, 0))
        add_tooltip(btn_all, "Quita los filtros y muestra todos los productos activos")

        btn_export = ttk.Button(search_row, text="⬇ Exportar CSV", command=self._export_csv)
        btn_export.grid(row=0, column=3, padx=(8, 0))
        add_tooltip(btn_export, "Genera un archivo CSV con todo tu catalogo de productos")

        btn_import = ttk.Button(search_row, text="⬆ Importar CSV", command=self._import_csv)
        btn_import.grid(row=0, column=4, padx=(8, 0))
        add_tooltip(btn_import,
                    "Carga varios productos de golpe desde un archivo CSV "
                    "(columnas: barcode, name, category, cost_price, sale_price, stock, min_stock)")

        # Tabla
        table_frame = ttk.Frame(self, padding=(15, 5))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        columns = ("barcode", "name", "category", "cost", "price", "stock", "min_stock")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        headers = {
            "barcode": "Codigo de barras", "name": "Producto", "category": "Categoria",
            "cost": "Costo", "price": "Precio venta", "stock": "Stock", "min_stock": "Stock minimo"
        }
        widths = {"barcode": 140, "name": 220, "category": 120, "cost": 90, "price": 100,
                  "stock": 80, "min_stock": 90}
        for col in columns:
            self.tree.heading(col, text=headers[col])
            self.tree.column(col, width=widths[col],
                              anchor="e" if col in ("cost", "price", "stock", "min_stock") else "w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.tag_configure("low_stock", background="#fef2f2", foreground=theme.COLOR_DANGER)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda e: self._open_edit_dialog())

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)

        # Botones inferiores
        bottom = ttk.Frame(self, padding=15)
        bottom.grid(row=2, column=0, sticky="ew")

        btn_new = ttk.Button(bottom, text="➕ Nuevo producto", style="Primary.TButton",
                              command=self._open_new_dialog)
        btn_new.pack(side="left", padx=(0, 8))
        add_tooltip(btn_new, "Registra un producto nuevo en el catalogo")

        btn_edit = ttk.Button(bottom, text="✎ Editar seleccionado", command=self._open_edit_dialog)
        btn_edit.pack(side="left", padx=(0, 8))
        add_tooltip(btn_edit, "Modifica los datos del producto seleccionado en la tabla")

        btn_stock = ttk.Button(bottom, text="📥 Entrada de stock", command=self._open_stock_dialog)
        btn_stock.pack(side="left", padx=(0, 8))
        add_tooltip(btn_stock,
                    "Suma unidades al inventario del producto seleccionado (por ejemplo, al recibir mercancia)")

        btn_delete = ttk.Button(bottom, text="🗑 Eliminar", style="Danger.TButton",
                                 command=self._delete_product)
        btn_delete.pack(side="left", padx=(0, 8))
        add_tooltip(btn_delete, "Da de baja el producto seleccionado (deja de aparecer en el catalogo)")

        self.lbl_count = ttk.Label(bottom, text="")
        self.lbl_count.pack(side="right")

    # -----------------------------------------------------------------
    def on_show(self):
        self._refresh_table()

    def _refresh_table(self, low_stock_only=False):
        self.tree.delete(*self.tree.get_children())
        text = self.entry_search.get().strip()
        if low_stock_only:
            products = db.get_low_stock_products()
        elif text:
            products = db.search_products(text)
        else:
            products = db.get_all_products()

        currency = db.get_setting("currency_symbol", "$")
        for p in products:
            tags = ("low_stock",) if p["stock"] <= p["min_stock"] else ()
            self.tree.insert("", "end", iid=str(p["id"]), values=(
                p["barcode"], p["name"], p["category"],
                f"{currency}{p['cost_price']:.2f}", f"{currency}{p['sale_price']:.2f}",
                p["stock"], p["min_stock"]
            ), tags=tags)
        self.lbl_count.config(text=f"{len(products)} producto(s)")

    def _show_low_stock_only(self):
        self._refresh_table(low_stock_only=True)

    def _on_select(self, event=None):
        selection = self.tree.selection()
        self.selected_product = int(selection[0]) if selection else None

    def _get_selected_product_dict(self):
        if self.selected_product is None:
            messagebox.showinfo("Selecciona un producto", "Primero selecciona un producto de la tabla.")
            return None
        products = db.get_all_products(include_inactive=True)
        for p in products:
            if p["id"] == self.selected_product:
                return p
        return None

    # -----------------------------------------------------------------
    def _open_new_dialog(self):
        self._open_product_dialog(product=None)

    def _open_edit_dialog(self):
        product = self._get_selected_product_dict()
        if product:
            self._open_product_dialog(product=product)

    def _open_product_dialog(self, product):
        dialog = tk.Toplevel(self)
        dialog.title("Editar producto" if product else "Nuevo producto")
        dialog.geometry("380x500")
        dialog.transient(self)
        dialog.grab_set()

        labels = [
            ("Codigo de barras*", "barcode"),
            ("Nombre*", "name"),
            ("Categoria", "category"),
            ("Costo", "cost_price"),
            ("Precio de venta*", "sale_price"),
            ("Stock inicial" if not product else "Stock actual", "stock"),
            ("Stock minimo (alerta)", "min_stock"),
        ]
        entries = {}
        for i, (label, key) in enumerate(labels):
            ttk.Label(dialog, text=label).grid(row=i, column=0, sticky="w", padx=15, pady=8)
            entry = ttk.Entry(dialog, width=22)
            entry.grid(row=i, column=1, padx=(0, 15), pady=8)
            if product:
                entry.insert(0, product[key])
            entries[key] = entry

        if product:
            entries["stock"].config(state="disabled")

        # Selector de proveedor (opcional)
        row_supplier = len(labels)
        ttk.Label(dialog, text="Proveedor").grid(row=row_supplier, column=0, sticky="w", padx=15, pady=8)
        suppliers = db.get_all_suppliers()
        supplier_names = ["Sin proveedor"] + [s["name"] for s in suppliers]
        supplier_id_by_name = {s["name"]: s["id"] for s in suppliers}
        combo_supplier = ttk.Combobox(dialog, values=supplier_names, state="readonly", width=20)
        combo_supplier.grid(row=row_supplier, column=1, padx=(0, 15), pady=8)
        if product and product.get("supplier_name"):
            combo_supplier.set(product["supplier_name"])
        else:
            combo_supplier.set("Sin proveedor")
        add_tooltip(combo_supplier, "A que proveedor le compras este producto (opcional)")

        def save():
            barcode = entries["barcode"].get().strip()
            name = entries["name"].get().strip()
            category = entries["category"].get().strip() or "General"
            try:
                cost_price = float(entries["cost_price"].get() or 0)
                sale_price = float(entries["sale_price"].get())
                min_stock = int(entries["min_stock"].get() or 5)
                stock = int(entries["stock"].get()) if not product else product["stock"]
            except ValueError:
                messagebox.showwarning("Datos invalidos", "Revisa que costo, precio y stock sean numeros.")
                return

            if cost_price < 0 or sale_price < 0 or min_stock < 0 or stock < 0:
                messagebox.showwarning("Datos invalidos",
                                        "Costo, precio, stock y stock minimo no pueden ser negativos.")
                return
            if sale_price == 0:
                messagebox.showwarning("Datos invalidos", "El precio de venta debe ser mayor a cero.")
                return

            if not barcode or not name:
                messagebox.showwarning("Falta informacion", "El codigo de barras y el nombre son obligatorios.")
                return

            supplier_name = combo_supplier.get()
            supplier_id = supplier_id_by_name.get(supplier_name) if supplier_name != "Sin proveedor" else None

            try:
                if product:
                    db.update_product(product["id"], barcode, name, category, cost_price,
                                       sale_price, stock, min_stock, supplier_id)
                else:
                    db.create_product(barcode, name, category, cost_price, sale_price, stock, min_stock, supplier_id)
            except Exception as e:
                if "UNIQUE" in str(e):
                    messagebox.showerror("Codigo duplicado",
                                          "Ya existe un producto con ese codigo de barras.")
                else:
                    messagebox.showerror("Error", str(e))
                return

            dialog.destroy()
            self._refresh_table()

        ttk.Button(dialog, text="Guardar", style="Primary.TButton", command=save).grid(
            row=len(labels), column=0, columnspan=2, sticky="ew", padx=15, pady=20)

    def _open_stock_dialog(self):
        product = self._get_selected_product_dict()
        if not product:
            return
        dialog = tk.Toplevel(self)
        dialog.title("Entrada de stock")
        dialog.geometry("320x180")
        dialog.transient(self)
        dialog.grab_set()

        ttk.Label(dialog, text=f"Producto: {product['name']}").pack(padx=15, pady=(15, 5), anchor="w")
        ttk.Label(dialog, text=f"Stock actual: {product['stock']}").pack(padx=15, anchor="w")
        ttk.Label(dialog, text="Unidades a agregar:").pack(padx=15, pady=(10, 0), anchor="w")
        entry_qty = ttk.Entry(dialog)
        entry_qty.pack(padx=15, fill="x")
        entry_qty.focus()

        def save():
            try:
                qty = int(entry_qty.get())
            except ValueError:
                messagebox.showwarning("Dato invalido", "Captura un numero entero de unidades.")
                return
            if qty <= 0:
                messagebox.showwarning("Dato invalido", "La cantidad a agregar debe ser mayor a cero.")
                return
            db.adjust_stock(product["id"], qty)
            dialog.destroy()
            self._refresh_table()

        ttk.Button(dialog, text="Agregar al inventario", style="Primary.TButton", command=save).pack(
            padx=15, pady=15, fill="x")

    def _delete_product(self):
        product = self._get_selected_product_dict()
        if not product:
            return
        if messagebox.askyesno("Eliminar producto",
                                f"¿Seguro que quieres eliminar '{product['name']}' del catalogo?\n"
                                "(El historial de ventas anteriores no se vera afectado)"):
            db.deactivate_product(product["id"])
            self._refresh_table()

    # -----------------------------------------------------------------
    def _export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                             filetypes=[("CSV", "*.csv")],
                                             initialfile="catalogo_productos.csv")
        if not path:
            return
        products = db.get_all_products()
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["barcode", "name", "category", "cost_price", "sale_price", "stock", "min_stock"])
            for p in products:
                writer.writerow([p["barcode"], p["name"], p["category"], p["cost_price"],
                                  p["sale_price"], p["stock"], p["min_stock"]])
        messagebox.showinfo("Exportado", f"Catalogo exportado correctamente a:\n{path}")

    def _import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path:
            return
        added, errors = 0, 0
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    db.create_product(
                        row["barcode"].strip(), row["name"].strip(), row.get("category", "General").strip() or "General",
                        float(row.get("cost_price", 0) or 0), float(row["sale_price"]),
                        int(row.get("stock", 0) or 0), int(row.get("min_stock", 5) or 5)
                    )
                    added += 1
                except Exception:
                    errors += 1
        self._refresh_table()
        msg = f"Se importaron {added} producto(s) correctamente."
        if errors:
            msg += f"\n{errors} fila(s) no se pudieron importar (revisa codigos duplicados o datos faltantes)."
        messagebox.showinfo("Importacion completada", msg)
