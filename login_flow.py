"""
login_flow.py
Controla el ciclo: mostrar login -> al autenticarse, abrir la ventana
principal. Se separa en su propio modulo para poder reiniciar el flujo
facilmente cuando el usuario cierra sesion.
"""

from login_window import LoginWindow
from main_window import MainWindow


def start():
    def on_login_success(user):
        app = MainWindow(user)
        app.mainloop()

    login = LoginWindow(on_login_success)
    login.mainloop()
