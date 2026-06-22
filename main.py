"""
main.py
Sistema de Punto de Venta — desarrollado por Eduardo Software.

Punto de entrada del programa.
Ejecutar con:  python main.py
"""

import database as db
import login_flow

if __name__ == "__main__":
    db.init_db()
    login_flow.start()
