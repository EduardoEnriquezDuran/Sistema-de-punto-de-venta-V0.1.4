"""
ventas_frame.py
Pantalla principal del punto de venta. Aqui se escanean los productos con el
lector de codigo de barras, se arma el carrito de compra, se aplican
descuentos, se calcula el IVA y se cobra al cliente (efectivo, tarjeta o
transferencia). Al finalizar la venta se descuenta el inventario
automaticamente y se genera un recibo en PDF.

Nota sobre el lector de codigo de barras: la gran mayoria de lectores USB o
Bluetooth funcionan como un teclado (no necesitan drivers especiales). Leen
el codigo y lo "escriben" letra por letra terminando con un Enter. Por eso
basta con tener el cursor en el campo de texto de escaneo: el lector hace
el resto.
"""

import os
import platform
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox

import database as db
import theme
import receipt_generator
from tooltip import add_tooltip


def _open_file(path):
    try:
        system = platform.system()
        if system == "Windows":
            os.startfile(path)
        elif system == "Darwin":
            subprocess.call(["open", path])
        else:
            subprocess.call(["xdg-open", path])
    except Exception:
        pass


class VentasFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.cart = []          # lista de dicts: product_id, barcode, name, unit_price, quantity, stock
        self.selected_customer_id = None
        self.discount_type = tk.StringVar(value="%")

        self._build_ui()
        self._refresh_totals()

    # -----------------------------------------------------------------
    def _build_ui(self):
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

        # ---------------- Columna izquierda: escaneo + carrito ----------------
        left = ttk.Frame(self, padding=15)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(2, weight=1)
        left.columnconfigure(0, weight=1)

        scan_frame = ttk.Frame(left)
        scan_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        scan_frame.columnconfigure(0, weight=1)

        ttk.Label(scan_frame, text="Escanea o captura el codigo de barras",
                  style="Subtitle.TLabel").grid(row=0, column=0, sticky="w")

        entry_row = ttk.Frame(scan_frame)
        entry_row.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        entry_row.columnconfigure(0, weight=1)

        self.entry_barcode = ttk.Entry(entry_row, style="Big.TEntry", font=("Segoe UI", 14))
        self.entry_barcode.grid(row=0, column=0, sticky="ew")
        self.entry_barcode.bind("<Return>", self._on_scan)
        add_tooltip(self.entry_barcode,
                    "Aqui se reciben los datos del lector de codigo de barras. "
                    "Tambien puedes teclear el codigo manualmente y presionar Enter.")

        btn_search = ttk.Button(entry_row, text="🔍 Buscar producto", command=self._open_search_dialog)
        btn_search.grid(row=0, column=1, padx=(8, 0))
        add_tooltip(btn_search, "Busca un producto por nombre cuando no tengas a la mano el codigo de barras")

        self.entry_barcode.focus()

        # Carrito
        cart_frame = ttk.Frame(left)
        cart_frame.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        cart_frame.rowconfigure(0, weight=1)
        cart_frame.columnconfigure(0, weight=1)

        columns = ("nombre", "precio", "cantidad", "subtotal")
        self.tree_cart = ttk.Treeview(cart_frame, columns=columns, show="headings", selectmode="browse")
        self.tree_cart.heading("nombre", text="Producto")
        self.tree_cart.heading("precio", text="Precio")
        self.tree_cart.heading("cantidad", text="Cantidad")
        self.tree_cart.heading("subtotal", text="Subtotal")
        self.tree_cart.column("nombre", width=260)
        self.tree_cart.column("precio", width=90, anchor="e")
        self.tree_cart.column("cantidad", width=90, anchor="center")
        self.tree_cart.column("subtotal", width=110, anchor="e")
        self.tree_cart.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(cart_frame, orient="vertical", command=self.tree_cart.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree_cart.configure(yscrollcommand=scrollbar.set)

        # Botones de manejo del carrito
        cart_btns = ttk.Frame(left)
        cart_btns.grid(row=3, column=0, sticky="ew", pady=(8, 0))

        btn_plus = ttk.Button(cart_btns, text="➕ Aumentar", command=lambda: self._change_qty(1))
        btn_plus.pack(side="left", padx=(0, 6))
        add_tooltip(btn_plus, "Aumenta en 1 la cantidad del producto seleccionado en el carrito")

        btn_minus = ttk.Button(cart_btns, text="➖ Disminuir", command=lambda: self._change_qty(-1))
        btn_minus.pack(side="left", padx=(0, 6))
        add_tooltip(btn_minus, "Disminuye en 1 la cantidad del producto seleccionado en el carrito")

        btn_remove = ttk.Button(cart_btns, text="🗑 Quitar producto", command=self._remove_selected)
        btn_remove.pack(side="left", padx=(0, 6))
        add_tooltip(btn_remove, "Elimina por completo el producto seleccionado del carrito")

        btn_clear = ttk.Button(cart_btns, text="Vaciar carrito", style="Danger.TButton",
                                command=self._clear_cart)
        btn_clear.pack(side="right")
        add_tooltip(btn_clear, "Cancela la venta actual y vacia todo el carrito")

        # ---------------- Columna derecha: cliente, totales y cobro ----------------
        right = ttk.Frame(self, padding=15, style="Card.TFrame")
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)

        # Cliente
        ttk.Label(right, text="Cliente", style="Subtitle.TLabel", background=theme.COLOR_WHITE).grid(
            row=0, column=0, sticky="w", pady=(0, 4))
        cust_row = ttk.Frame(right, style="Card.TFrame")
        cust_row.grid(row=1, column=0, sticky="ew", pady=(0, 15))
        cust_row.columnconfigure(0, weight=1)

        self.combo_customer = ttk.Combobox(cust_row, state="readonly")
        self.combo_customer.grid(row=0, column=0, sticky="ew")
        self.combo_customer.bind("<<ComboboxSelected>>", self._on_customer_selected)
        add_tooltip(self.combo_customer, "Selecciona el cliente de esta venta (opcional)")

        btn_new_customer = ttk.Button(cust_row, text="+ Nuevo", command=self._quick_add_customer)
        btn_new_customer.grid(row=0, column=1, padx=(6, 0))
        add_tooltip(btn_new_customer, "Registra un cliente nuevo sin salir de la pantalla de ventas")

        ttk.Separator(right).grid(row=2, column=0, sticky="ew", pady=5)

        # Descuento
        ttk.Label(right, text="Descuento", style="Subtitle.TLabel", background=theme.COLOR_WHITE).grid(
            row=3, column=0, sticky="w", pady=(10, 4))
        disc_row = ttk.Frame(right, style="Card.TFrame")
        disc_row.grid(row=4, column=0, sticky="ew")

        self.entry_discount = ttk.Entry(disc_row, width=10)
        self.entry_discount.insert(0, "0")
        self.entry_discount.grid(row=0, column=0)
        self.entry_discount.bind("<KeyRelease>", lambda e: self._refresh_totals())
        add_tooltip(self.entry_discount, "Captura el valor del descuento a aplicar a toda la venta")

        combo_disc_type = ttk.Combobox(disc_row, textvariable=self.discount_type, state="readonly",
                                        values=["%", "$"], width=4)
        combo_disc_type.grid(row=0, column=1, padx=(6, 0))
        combo_disc_type.bind("<<ComboboxSelected>>", lambda e: self._refresh_totals())
        add_tooltip(combo_disc_type, "Elige si el descuento es un porcentaje (%) o un monto fijo ($)")

        ttk.Separator(right).grid(row=5, column=0, sticky="ew", pady=15)

        # Totales
        totals_frame = ttk.Frame(right, style="Card.TFrame")
        totals_frame.grid(row=6, column=0, sticky="ew")
        totals_frame.columnconfigure(1, weight=1)

        self.lbl_subtotal = self._build_total_row(totals_frame, 0, "Subtotal")
        self.lbl_discount = self._build_total_row(totals_frame, 1, "Descuento")
        self.lbl_tax = self._build_total_row(totals_frame, 2, "IVA")

        ttk.Separator(right).grid(row=7, column=0, sticky="ew", pady=10)

        total_row = ttk.Frame(right, style="Card.TFrame")
        total_row.grid(row=8, column=0, sticky="ew")
        total_row.columnconfigure(1, weight=1)
        ttk.Label(total_row, text="TOTAL", font=theme.FONT_TITLE,
                  background=theme.COLOR_WHITE).grid(row=0, column=0, sticky="w")
        self.lbl_total = ttk.Label(total_row, text="$0.00", font=theme.FONT_TITLE,
                                    background=theme.COLOR_WHITE, foreground=theme.COLOR_PRIMARY)
        self.lbl_total.grid(row=0, column=1, sticky="e")

        ttk.Separator(right).grid(row=9, column=0, sticky="ew", pady=15)

        # Forma de pago
        ttk.Label(right, text="Forma de pago", style="Subtitle.TLabel",
                  background=theme.COLOR_WHITE).grid(row=10, column=0, sticky="w", pady=(0, 6))

        self.payment_method = tk.StringVar(value="Efectivo")
        pay_row = ttk.Frame(right, style="Card.TFrame")
        pay_row.grid(row=11, column=0, sticky="ew")
        for method in ["Efectivo", "Tarjeta", "Transferencia"]:
            rb = ttk.Radiobutton(pay_row, text=method, value=method, variable=self.payment_method,
                                  command=self._on_payment_method_changed)
            rb.pack(side="left", padx=(0, 12))
            add_tooltip(rb, f"Selecciona '{method}' como forma de pago de esta venta")

        self.frame_cash = ttk.Frame(right, style="Card.TFrame")
        self.frame_cash.grid(row=12, column=0, sticky="ew", pady=(10, 0))
        ttk.Label(self.frame_cash, text="Efectivo recibido:",
                  background=theme.COLOR_WHITE).grid(row=0, column=0, sticky="w")
        self.entry_received = ttk.Entry(self.frame_cash, width=12)
        self.entry_received.grid(row=0, column=1, padx=(8, 0))
        self.entry_received.bind("<KeyRelease>", lambda e: self._update_change())
        add_tooltip(self.entry_received, "Captura el dinero en efectivo que te entrego el cliente")

        ttk.Label(self.frame_cash, text="Cambio:", background=theme.COLOR_WHITE).grid(
            row=1, column=0, sticky="w", pady=(8, 0))
        self.lbl_change = ttk.Label(self.frame_cash, text="$0.00", font=theme.FONT_BOLD,
                                     background=theme.COLOR_WHITE)
        self.lbl_change.grid(row=1, column=1, sticky="w", pady=(8, 0), padx=(8, 0))

        # Botones finales
        btn_charge = ttk.Button(right, text="✔ Cobrar venta", style="Success.TButton",
                                 command=self._finalize_sale)
        btn_charge.grid(row=13, column=0, sticky="ew", pady=(20, 6))
        add_tooltip(btn_charge,
                    "Registra la venta, descuenta el inventario y genera el recibo en PDF")

        btn_cancel = ttk.Button(right, text="Cancelar venta", command=self._clear_cart)
        btn_cancel.grid(row=14, column=0, sticky="ew")
        add_tooltip(btn_cancel, "Borra el carrito actual sin registrar ninguna venta")

        self._refresh_customers()

    def _build_total_row(self, parent, row, label_text):
        ttk.Label(parent, text=label_text, background=theme.COLOR_WHITE).grid(
            row=row, column=0, sticky="w", pady=2)
        lbl = ttk.Label(parent, text="$0.00", background=theme.COLOR_WHITE)
        lbl.grid(row=row, column=1, sticky="e", pady=2)
        return lbl

    # -----------------------------------------------------------------
    def on_show(self):
        self.entry_barcode.focus()
        self._refresh_customers()
        self.app.refresh_caja_indicator()

    def _refresh_customers(self):
        customers = db.get_all_customers()
        self._customers_map = {f"{c['name']} ({c['phone'] or 'sin telefono'})": c["id"] for c in customers}
        values = ["Publico en general"] + list(self._customers_map.keys())
        self.combo_customer["values"] = values
        self.combo_customer.set("Publico en general")
        self.selected_customer_id = None

    def _on_customer_selected(self, event=None):
        text = self.combo_customer.get()
        self.selected_customer_id = self._customers_map.get(text)

    def _quick_add_customer(self):
        dialog = tk.Toplevel(self)
        dialog.title("Nuevo cliente")
        dialog.geometry("340x300")
        dialog.transient(self)
        dialog.grab_set()

        fields = {}
        for i, (label, key) in enumerate([("Nombre*", "name"), ("Telefono", "phone"),
                                           ("Email", "email"), ("Direccion", "address")]):
            ttk.Label(dialog, text=label).grid(row=i, column=0, sticky="w", padx=15, pady=8)
            entry = ttk.Entry(dialog, width=25)
            entry.grid(row=i, column=1, padx=(0, 15), pady=8)
            fields[key] = entry

        def save():
            name = fields["name"].get().strip()
            if not name:
                messagebox.showwarning("Falta informacion", "El nombre del cliente es obligatorio.")
                return
            db.create_customer(name, fields["phone"].get().strip(), fields["email"].get().strip(),
                                fields["address"].get().strip())
            self._refresh_customers()
            self.combo_customer.set(f"{name} ({fields['phone'].get().strip() or 'sin telefono'})")
            self._on_customer_selected()
            dialog.destroy()

        ttk.Button(dialog, text="Guardar cliente", style="Primary.TButton", command=save).grid(
            row=6, column=0, columnspan=2, pady=15, padx=15, sticky="ew")

    # -----------------------------------------------------------------
    def _on_scan(self, event=None):
        code = self.entry_barcode.get().strip()
        self.entry_barcode.delete(0, tk.END)
        if not code:
            return
        product = db.get_product_by_barcode(code)
        if not product:
            messagebox.showwarning("Producto no encontrado",
                                    f"No existe ningun producto con el codigo de barras:\n{code}\n\n"
                                    "Puedes registrarlo desde el modulo de Inventario.")
            return
        self._add_to_cart(product)

    def _open_search_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Buscar producto")
        dialog.geometry("520x420")
        dialog.transient(self)
        dialog.grab_set()

        ttk.Label(dialog, text="Escribe el nombre o categoria del producto:").pack(
            anchor="w", padx=15, pady=(15, 5))
        entry = ttk.Entry(dialog)
        entry.pack(fill="x", padx=15)
        entry.focus()

        columns = ("nombre", "precio", "stock")
        tree = ttk.Treeview(dialog, columns=columns, show="headings", selectmode="browse")
        tree.heading("nombre", text="Producto")
        tree.heading("precio", text="Precio")
        tree.heading("stock", text="Stock")
        tree.column("nombre", width=280)
        tree.column("precio", width=90, anchor="e")
        tree.column("stock", width=80, anchor="center")
        tree.pack(fill="both", expand=True, padx=15, pady=10)

        results_map = {}

        def do_search(*args):
            tree.delete(*tree.get_children())
            text = entry.get().strip()
            products = db.search_products(text) if text else db.get_all_products()
            results_map.clear()
            for p in products:
                item_id = tree.insert("", "end", values=(p["name"], f"${p['sale_price']:.2f}", p["stock"]))
                results_map[item_id] = p

        def add_and_close(event=None):
            selection = tree.selection()
            if not selection:
                return
            product = results_map.get(selection[0])
            if product:
                self._add_to_cart(product)
            dialog.destroy()

        entry.bind("<KeyRelease>", do_search)
        tree.bind("<Double-1>", add_and_close)
        do_search()

        ttk.Button(dialog, text="Agregar al carrito", style="Primary.TButton",
                   command=add_and_close).pack(fill="x", padx=15, pady=(0, 15))

    def _add_to_cart(self, product):
        for item in self.cart:
            if item["product_id"] == product["id"]:
                if item["quantity"] + 1 > product["stock"]:
                    messagebox.showwarning("Stock insuficiente",
                                            f"Solo hay {product['stock']} unidades disponibles de "
                                            f"'{product['name']}'.")
                    return
                item["quantity"] += 1
                self._refresh_cart_view()
                return

        if product["stock"] <= 0:
            messagebox.showwarning("Sin stock", f"'{product['name']}' no tiene unidades disponibles.")
            return

        self.cart.append({
            "product_id": product["id"],
            "barcode": product["barcode"],
            "name": product["name"],
            "unit_price": product["sale_price"],
            "quantity": 1,
            "stock": product["stock"],
        })
        self._refresh_cart_view()

    def _refresh_cart_view(self):
        self.tree_cart.delete(*self.tree_cart.get_children())
        currency = db.get_setting("currency_symbol", "$")
        for idx, item in enumerate(self.cart):
            subtotal = item["unit_price"] * item["quantity"]
            self.tree_cart.insert("", "end", iid=str(idx), values=(
                item["name"], f"{currency}{item['unit_price']:.2f}",
                item["quantity"], f"{currency}{subtotal:.2f}"
            ))
        self._refresh_totals()

    def _get_selected_cart_index(self):
        selection = self.tree_cart.selection()
        if not selection:
            return None
        return int(selection[0])

    def _change_qty(self, delta):
        idx = self._get_selected_cart_index()
        if idx is None:
            return
        item = self.cart[idx]
        new_qty = item["quantity"] + delta
        if new_qty <= 0:
            del self.cart[idx]
        elif new_qty > item["stock"]:
            messagebox.showwarning("Stock insuficiente",
                                    f"Solo hay {item['stock']} unidades disponibles de '{item['name']}'.")
            return
        else:
            item["quantity"] = new_qty
        self._refresh_cart_view()

    def _remove_selected(self):
        idx = self._get_selected_cart_index()
        if idx is None:
            return
        del self.cart[idx]
        self._refresh_cart_view()

    def _clear_cart(self):
        if self.cart and not messagebox.askyesno("Cancelar venta", "¿Deseas vaciar el carrito actual?"):
            return
        self.cart = []
        self.entry_received.delete(0, tk.END)
        self.lbl_change.config(text="$0.00")
        self._refresh_cart_view()
        self.entry_barcode.focus()

    # -----------------------------------------------------------------
    def _get_discount_value(self, subtotal):
        try:
            value = float(self.entry_discount.get())
        except ValueError:
            value = 0
        if value < 0:
            value = 0
        if self.discount_type.get() == "%":
            value = min(value, 100)
            return subtotal * value / 100
        else:
            return min(value, subtotal)

    def _refresh_totals(self):
        currency = db.get_setting("currency_symbol", "$")
        tax_rate = float(db.get_setting("tax_rate", "16") or 0)
        tax_included = db.get_setting("tax_included_in_price", "0") == "1"

        gross = sum(item["unit_price"] * item["quantity"] for item in self.cart)
        discount = self._get_discount_value(gross)
        net = gross - discount

        if tax_included:
            total = net
            tax = total - (total / (1 + tax_rate / 100)) if tax_rate else 0
            subtotal_sin_iva = total - tax
        else:
            subtotal_sin_iva = net
            tax = net * tax_rate / 100
            total = net + tax

        self.lbl_subtotal.config(text=f"{currency}{subtotal_sin_iva:.2f}")
        self.lbl_discount.config(text=f"-{currency}{discount:.2f}")
        self.lbl_tax.config(text=f"{currency}{tax:.2f}")
        self.lbl_total.config(text=f"{currency}{total:.2f}")

        self._current_totals = {
            "subtotal": subtotal_sin_iva, "discount": discount, "tax": tax, "total": total
        }
        self._update_change()
        return self._current_totals

    def _on_payment_method_changed(self):
        if self.payment_method.get() == "Efectivo":
            self.frame_cash.grid()
        else:
            self.frame_cash.grid_remove()
        self._update_change()

    def _update_change(self):
        if self.payment_method.get() != "Efectivo":
            return
        totals = getattr(self, "_current_totals", None)
        if not totals:
            return
        try:
            received = float(self.entry_received.get())
        except ValueError:
            received = 0
        change = received - totals["total"]
        currency = db.get_setting("currency_symbol", "$")
        self.lbl_change.config(text=f"{currency}{max(change, 0):.2f}",
                                foreground=theme.COLOR_DANGER if change < 0 else theme.COLOR_TEXT)

    # -----------------------------------------------------------------
    def _finalize_sale(self):
        if not self.cart:
            messagebox.showwarning("Carrito vacio", "Agrega al menos un producto antes de cobrar.")
            return

        cash_reg = db.get_open_cash_register(self.app.user["id"])
        if not cash_reg:
            if messagebox.askyesno("Tu caja está cerrada",
                                    "Necesitas abrir tu turno de caja antes de poder vender.\n\n"
                                    "¿Quieres ir al módulo de Caja ahora?"):
                self.app.show_frame("Caja")
            return

        totals = self._refresh_totals()
        method = self.payment_method.get()

        amount_paid = totals["total"]
        change_given = 0
        if method == "Efectivo":
            try:
                amount_paid = float(self.entry_received.get())
            except ValueError:
                messagebox.showwarning("Dato invalido", "Captura el efectivo recibido del cliente.")
                return
            if amount_paid < totals["total"] - 0.0001:
                messagebox.showwarning("Efectivo insuficiente",
                                        "El efectivo recibido es menor al total de la venta.")
                return
            change_given = round(amount_paid - totals["total"], 2)

        items_payload = [{
            "product_id": item["product_id"],
            "product_name": item["name"],
            "quantity": item["quantity"],
            "unit_price": item["unit_price"],
            "subtotal": item["unit_price"] * item["quantity"],
        } for item in self.cart]

        sale_id = db.create_sale(
            user_id=self.app.user["id"],
            customer_id=self.selected_customer_id,
            items=items_payload,
            subtotal=totals["subtotal"],
            discount=totals["discount"],
            tax=totals["tax"],
            total=totals["total"],
            payment_method=method,
            amount_paid=amount_paid,
            change_given=change_given,
            cash_register_id=cash_reg["id"],
        )

        try:
            pdf_path = receipt_generator.generate_receipt_pdf(sale_id)
        except Exception:
            pdf_path = None

        currency = db.get_setting("currency_symbol", "$")
        msg = f"Venta #{sale_id} registrada correctamente.\nTotal: {currency}{totals['total']:.2f}"
        if method == "Efectivo":
            msg += f"\nCambio: {currency}{change_given:.2f}"

        if pdf_path and messagebox.askyesno("Venta completada", msg + "\n\n¿Deseas abrir el recibo en PDF?"):
            _open_file(pdf_path)
        else:
            messagebox.showinfo("Venta completada", msg)

        self.cart = []
        self.entry_received.delete(0, tk.END)
        self._refresh_cart_view()
        self._refresh_customers()
        self.entry_barcode.focus()
