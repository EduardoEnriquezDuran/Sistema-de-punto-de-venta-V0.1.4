"""
app_icon.py
Aplica el icono del sistema (carrito azul) a las ventanas de la app, en vez
del icono de pluma por defecto de Tkinter. Funciona tanto para la ventana
principal como para los Toplevel (dialogos), y sirve para .exe en Windows
(barra de tareas) y para la ventana normal en cualquier sistema.
"""
import os
import sys
import tkinter as tk


def _resource_dir():
    """
    Devuelve la carpeta donde buscar los recursos (assets). Si el programa
    esta corriendo como .exe generado con PyInstaller (--onefile), los
    archivos agregados con --add-data se extraen a una carpeta temporal
    indicada en sys._MEIPASS; si no, se usa la carpeta del proyecto.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, "assets")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


_ASSETS_DIR = _resource_dir()
_ICO_PATH = os.path.join(_ASSETS_DIR, "icon.ico")
_PNG_PATH = os.path.join(_ASSETS_DIR, "icon.png")

_photo_cache = None  # se mantiene una referencia viva para que Tk no la libere


def apply_icon(window):
    """
    Aplica el icono a una ventana (tk.Tk o tk.Toplevel).
    En Windows usa el .ico (necesario para que se vea bien en la barra de
    tareas); como respaldo (y en Mac/Linux) usa iconphoto con el PNG.
    """
    global _photo_cache
    try:
        if os.name == "nt" and os.path.exists(_ICO_PATH):
            window.iconbitmap(default=_ICO_PATH)
            return
    except tk.TclError:
        pass

    try:
        if os.path.exists(_PNG_PATH):
            if _photo_cache is None:
                _photo_cache = tk.PhotoImage(file=_PNG_PATH)
            window.iconphoto(True, _photo_cache)
    except tk.TclError:
        pass
