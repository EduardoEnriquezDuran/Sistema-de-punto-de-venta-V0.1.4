"""
login_window.py
Pantalla de inicio de sesion. Pide usuario y contraseña antes de entrar al
sistema, para que quede registrado que cajero hizo cada venta.
"""

import tkinter as tk
from tkinter import ttk, messagebox

import database as db
import theme
from tooltip import add_tooltip
from app_icon import apply_icon


class LoginWindow(tk.Tk):
    def __init__(self, on_success):
        super().__init__()
        self.on_success = on_success
        self.title("Iniciar sesion - Sistema de Punto de Venta")
        apply_icon(self)
        self.geometry("420x460")
        self.resizable(False, False)
        self.configure(bg=theme.COLOR_BG)
        theme.apply_theme(self)

        self.eval('tk::PlaceWindow . center')

        container = ttk.Frame(self, padding=40, style="TFrame")
        container.pack(expand=True, fill="both")

        business_name = db.get_setting("business_name", "Mi Negocio")
        ttk.Label(container, text="🛒", font=("Segoe UI", 36)).pack(pady=(0, 5))
        ttk.Label(container, text=business_name, style="Title.TLabel").pack()
        ttk.Label(container, text="Sistema de Punto de Venta",
                  foreground=theme.COLOR_TEXT_LIGHT).pack(pady=(0, 25))

        ttk.Label(container, text="Usuario").pack(anchor="w")
        self.entry_user = ttk.Entry(container, font=theme.FONT_NORMAL)
        self.entry_user.pack(fill="x", pady=(2, 15))
        self.entry_user.focus()

        ttk.Label(container, text="Contraseña").pack(anchor="w")
        self.entry_pass = ttk.Entry(container, font=theme.FONT_NORMAL, show="*")
        self.entry_pass.pack(fill="x", pady=(2, 5))

        self.show_pass_var = tk.BooleanVar(value=False)
        chk = ttk.Checkbutton(container, text="Mostrar contraseña", variable=self.show_pass_var,
                               command=self._toggle_password)
        chk.pack(anchor="w", pady=(0, 20))

        btn_login = ttk.Button(container, text="Iniciar sesion", style="Primary.TButton",
                                command=self._attempt_login)
        btn_login.pack(fill="x", pady=(0, 10))
        add_tooltip(btn_login, "Entra al sistema con el usuario y la contraseña capturados")

        ttk.Label(container, text="Usuario por defecto: admin / admin123",
                  foreground=theme.COLOR_TEXT_LIGHT, font=("Segoe UI", 8)).pack(pady=(10, 0))

        ttk.Label(container, text="Desarrollado por Eduardo Software",
                  foreground=theme.COLOR_TEXT_LIGHT, font=("Segoe UI", 8)).pack(pady=(4, 0))

        self.bind("<Return>", lambda e: self._attempt_login())

    def _toggle_password(self):
        self.entry_pass.config(show="" if self.show_pass_var.get() else "*")

    def _attempt_login(self):
        username = self.entry_user.get().strip()
        password = self.entry_pass.get()
        if not username or not password:
            messagebox.showwarning("Datos incompletos", "Captura el usuario y la contraseña.")
            return
        user = db.authenticate_user(username, password)
        if user:
            self.destroy()
            self.on_success(user)
        else:
            messagebox.showerror("Acceso denegado", "Usuario o contraseña incorrectos.")
            self.entry_pass.delete(0, tk.END)
