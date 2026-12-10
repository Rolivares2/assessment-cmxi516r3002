"""Recordatorios de pago que reciben los apoderados por correo."""

import sqlite3
from datetime import date, timedelta

from app.calendario import dias_habiles_entre

AVISO_PREVIO = timedelta(days=3)
ATRASO_MAXIMO = timedelta(days=30)

# El banco tarda entre 2 y 3 días hábiles en confirmar un cobro automático.
# Mientras tanto la cuota está "en_proceso" y no se le recuerda al apoderado.
DIAS_HABILES_CONFIRMACION_BANCO = 3

CONSULTA = """
    SELECT c.id AS cuota_id,
           ap.nombre AS apoderado,
           ap.email,
           al.nombre AS alumno,
           co.id AS colegio_id,
           co.nombre AS colegio,
           co.remitente,
           co.link_pago,
           c.periodo,
           c.monto_clp,
           c.vencimiento,
           c.estado,
           c.en_proceso_desde
      FROM cuotas c
      JOIN alumnos al ON al.id = c.alumno_id
      JOIN apoderados ap ON ap.id = al.apoderado_id
      JOIN colegios co ON co.id = al.colegio_id
     WHERE c.estado IN ('pendiente', 'en_proceso')
       AND c.vencimiento BETWEEN ? AND ?
     ORDER BY ap.nombre, c.vencimiento, al.nombre
"""


def _esperando_al_banco(fila, fecha: date) -> bool:
    """Cobro automático ya hecho, a la espera de que el banco lo confirme."""
    desde = fila["en_proceso_desde"]
    return (
        fila["estado"] == "en_proceso"
        and desde is not None
        and dias_habiles_entre(desde, fecha) <= DIAS_HABILES_CONFIRMACION_BANCO
    )


def recordatorios_para(conn: sqlite3.Connection, fecha: date) -> list[dict]:
    """Recordatorios que salen en `fecha`: cuotas que vencen en los próximos
    tres días o que llevan entre 1 y 30 días vencidas.

    Hay un solo recordatorio por apoderado. Sus cuotas van agrupadas por
    colegio en `colegios`, porque cada colegio tiene su propio link de pago
    (cuenta de Toku distinta). `remitente` es el del colegio de la cuota con
    el vencimiento más antiguo.
    """
    filas = conn.execute(CONSULTA, (fecha - ATRASO_MAXIMO, fecha + AVISO_PREVIO))
    por_apoderado: dict[str, dict] = {}
    for fila in filas:
        if _esperando_al_banco(fila, fecha):
            continue
        recordatorio = por_apoderado.setdefault(
            fila["email"],
            {
                "apoderado": fila["apoderado"],
                "email": fila["email"],
                "remitente": fila["remitente"],
                "total_clp": 0,
                "colegios": {},
            },
        )
        colegio = recordatorio["colegios"].setdefault(
            fila["colegio_id"],
            {
                "colegio": fila["colegio"],
                "link_pago": fila["link_pago"],
                "subtotal_clp": 0,
                "cuotas": [],
            },
        )
        colegio["cuotas"].append({
            "cuota_id": fila["cuota_id"],
            "alumno": fila["alumno"],
            "periodo": fila["periodo"],
            "monto_clp": fila["monto_clp"],
            "vencimiento": fila["vencimiento"],
            "tipo": "por_vencer" if fila["vencimiento"] >= fecha else "vencida",
        })
        colegio["subtotal_clp"] += fila["monto_clp"]
        recordatorio["total_clp"] += fila["monto_clp"]
    return [
        {**r, "colegios": list(r["colegios"].values())}
        for r in por_apoderado.values()
    ]
