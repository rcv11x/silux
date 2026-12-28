"""Conduce el actualizador de verdad, dentro del Python del AppImage, sin clics.

Se ejecuta con el entorno de su AppRun, `APPIMAGE` apuntando a la copia que se
va a sustituir, y la red por el GitHub falso (mitmproxy).
"""
import os
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox

from silux import desktop, updates
from silux.ui import app as appmod
from silux.ui import dialogs as own_dialogs

dialogos = []


def responder(tipo, valor):
    def falso(parent, titulo, texto, *args, **kwargs):
        dialogos.append((tipo, titulo, texto))
        print(f"DIÁLOGO {tipo}: {titulo} | {texto}", flush=True)
        return valor
    return staticmethod(falso)


QMessageBox.question = responder("pregunta", QMessageBox.StandardButton.Yes)
QMessageBox.warning = responder("aviso", QMessageBox.StandardButton.Ok)
QMessageBox.information = responder("información", QMessageBox.StandardButton.Ok)

# Once updated, newer copies open a dialog of their own instead of a question:
# its «Reiniciar» is pressed as soon as it is open.
if updated := getattr(own_dialogs, "UpdatedDialog", None):
    def restart_now(dialog):
        print("DIÁLOGO actualizado:", dialog.text(), flush=True)
        QTimer.singleShot(0, dialog.restart.click)
        return QMessageBox.exec(dialog)

    updated.exec = restart_now

app, ventana, _args = appmod.build_app([])
ventana.show()
desktop.install()
print("estado de la entrada antes:", desktop.status().state, desktop.status().target, flush=True)


def esperar(segundos=60):
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        app.processEvents()
        tarea = getattr(ventana, "_tarea_de_red", None)
        # isRunning, not isFinished: since the 2026.11.28 the network task is
        # a Python thread with QThread's isRunning and wait only.
        if tarea is None or not tarea.isRunning():
            for _vez in range(5):
                app.processEvents()
            return
        time.sleep(0.05)
    print("SE ACABÓ EL TIEMPO", flush=True)


ventana.settings_page.update_now.click()
esperar()
print("Ajustes dice:", ventana.settings_page.update_status.text(), flush=True)
# In the report's words, which no language changes: «newer», «elsewhere»…
print("encuentra:", ventana.update_check().found, flush=True)
print("botón:", "visible" if not ventana.update_button.isHidden() else "escondido",
      ventana.update_button.text(), flush=True)
print("sustituible:", updates.replaceable_path(), flush=True)
# Since the 2026.11.28 the sidebar's button only opens Settings, and
# Settings' own downloads; before, the sidebar's did.
instalar = getattr(ventana.settings_page, "update_install", None) or ventana.update_button
instalar.click()
esperar(120)
print("estado de la entrada después:", desktop.status().state, desktop.status().target, flush=True)
print("FIN SIN REINICIAR", flush=True)
os._exit(0)
