"""
usuarios_frame.py
Modulo de administracion de usuarios/empleados (solo visible para el rol
administrador). Permite crear cuentas de cajero, asignar roles, desactivar
cuentas y restablecer contraseñas.
"""

import tkinter as tk
from tkinter import ttk, messagebox

import database as db
from tooltip import add_tooltip


class UsuariosFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.selected_user = None
        self._build_ui()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self, padding=15)
        top.grid(row=0, column=0, sticky="ew")
        ttk.Label(top, text="Cuentas de usuario del sistema", style="Subtitle.TLabel").pack(side="left")

        table_frame = ttk.Frame(self, padding=(15, 0, 15, 15))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        columns = ("username", "full_name", "role", "active")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        headers = {"username": "Usuario", "full_name": "Nombre completo", "role": "Rol", "active": "Activo"}
        for col in columns:
            self.tree.heading(col, text=headers[col])
            self.tree.column(col, width=180)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)

        bottom = ttk.Frame(self, padding=15)
        bottom.grid(row=2, column=0, sticky="ew")

        btn_new = ttk.Button(bottom, text="➕ Nuevo usuario", style="Primary.TButton",
                              command=self._open_new_dialog)
        btn_new.pack(side="left", padx=(0, 8))
        add_tooltip(btn_new, "Crea una cuenta nueva para un empleado (cajero o administrador)")

        btn_edit = ttk.Button(bottom, text="✎ Editar", command=self._open_edit_dialog)
        btn_edit.pack(side="left", padx=(0, 8))
        add_tooltip(btn_edit, "Modifica el nombre, rol, estado o contraseña del usuario seleccionado")

        btn_delete = ttk.Button(bottom, text="🗑 Eliminar", style="Danger.TButton",
                                 command=self._delete_user)
        btn_delete.pack(side="left")
        add_tooltip(btn_delete, "Elimina permanentemente la cuenta de usuario seleccionada")

    def on_show(self):
        self._refresh()

    def _refresh(self):
        self.tree.delete(*self.tree.get_children())
        for u in db.get_all_users():
            self.tree.insert("", "end", iid=str(u["id"]), values=(
                u["username"], u["full_name"], u["role"], "Si" if u["active"] else "No"
            ))

    def _on_select(self, event=None):
        selection = self.tree.selection()
        self.selected_user = int(selection[0]) if selection else None

    def _get_selected(self):
        if self.selected_user is None:
            messagebox.showinfo("Selecciona un usuario", "Primero selecciona un usuario de la tabla.")
            return None
        for u in db.get_all_users():
            if u["id"] == self.selected_user:
                return u
        return None

    def _open_new_dialog(self):
        self._open_dialog(None)

    def _open_edit_dialog(self):
        user = self._get_selected()
        if user:
            self._open_dialog(user)

    def _open_dialog(self, user):
        dialog = tk.Toplevel(self)
        dialog.title("Editar usuario" if user else "Nuevo usuario")
        dialog.geometry("360x380")
        dialog.transient(self)
        dialog.grab_set()

        row = 0
        ttk.Label(dialog, text="Usuario*").grid(row=row, column=0, sticky="w", padx=15, pady=8)
        entry_username = ttk.Entry(dialog, width=22)
        entry_username.grid(row=row, column=1, padx=(0, 15), pady=8)
        if user:
            entry_username.insert(0, user["username"])
            entry_username.config(state="disabled")
        row += 1

        ttk.Label(dialog, text="Nombre completo*").grid(row=row, column=0, sticky="w", padx=15, pady=8)
        entry_name = ttk.Entry(dialog, width=22)
        entry_name.grid(row=row, column=1, padx=(0, 15), pady=8)
        if user:
            entry_name.insert(0, user["full_name"])
        row += 1

        ttk.Label(dialog, text="Rol*").grid(row=row, column=0, sticky="w", padx=15, pady=8)
        combo_role = ttk.Combobox(dialog, values=["cajero", "admin"], state="readonly", width=19)
        combo_role.grid(row=row, column=1, padx=(0, 15), pady=8)
        combo_role.set(user["role"] if user else "cajero")
        row += 1

        ttk.Label(dialog, text="Activo").grid(row=row, column=0, sticky="w", padx=15, pady=8)
        active_var = tk.BooleanVar(value=bool(user["active"]) if user else True)
        ttk.Checkbutton(dialog, variable=active_var).grid(row=row, column=1, sticky="w", padx=(0, 15), pady=8)
        row += 1

        label_pass = "Nueva contraseña" if user else "Contraseña*"
        ttk.Label(dialog, text=label_pass).grid(row=row, column=0, sticky="w", padx=15, pady=8)
        entry_pass = ttk.Entry(dialog, width=22, show="*")
        entry_pass.grid(row=row, column=1, padx=(0, 15), pady=8)
        row += 1
        if user:
            ttk.Label(dialog, text="(dejar en blanco para no cambiarla)",
                      foreground="#6b7280", font=("Segoe UI", 8)).grid(
                row=row, column=0, columnspan=2, padx=15, sticky="w")
            row += 1

        def save():
            full_name = entry_name.get().strip()
            role = combo_role.get()
            password = entry_pass.get()

            if not full_name:
                messagebox.showwarning("Falta informacion", "El nombre completo es obligatorio.")
                return

            if user:
                db.update_user(user["id"], full_name, role, int(active_var.get()),
                                new_password=password if password else None)
            else:
                username = entry_username.get().strip()
                if not username or not password:
                    messagebox.showwarning("Falta informacion",
                                            "El usuario y la contraseña son obligatorios.")
                    return
                try:
                    db.create_user(username, password, full_name, role)
                except Exception as e:
                    if "UNIQUE" in str(e):
                        messagebox.showerror("Usuario duplicado", "Ese nombre de usuario ya existe.")
                    else:
                        messagebox.showerror("Error", str(e))
                    return

            dialog.destroy()
            self._refresh()

        ttk.Button(dialog, text="Guardar", style="Primary.TButton", command=save).grid(
            row=row, column=0, columnspan=2, sticky="ew", padx=15, pady=20)

    def _delete_user(self):
        user = self._get_selected()
        if not user:
            return
        if user["username"] == self.app.user["username"]:
            messagebox.showwarning("Accion no permitida", "No puedes eliminar tu propia cuenta.")
            return
        if messagebox.askyesno("Eliminar usuario", f"¿Seguro que quieres eliminar a '{user['username']}'?"):
            db.delete_user(user["id"])
            self._refresh()
