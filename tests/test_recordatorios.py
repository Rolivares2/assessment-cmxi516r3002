from datetime import date

from app.recordatorios import recordatorios_para

FECHA = date(2026, 12, 1)


def de(apoderado, recordatorios):
    return [r for r in recordatorios if r["apoderado"] == apoderado]


def test_cuota_vencida_recibe_recordatorio(conn):
    recordatorios = de("Felipe Araya", recordatorios_para(conn, FECHA))

    assert len(recordatorios) == 1
    (colegio,) = recordatorios[0]["colegios"]
    assert [c["tipo"] for c in colegio["cuotas"]] == ["vencida"]
    assert colegio["link_pago"] == "https://pagos.toku.example/cordillera-azul-puente-alto"


def test_cuota_pagada_no_recibe_recordatorio(conn):
    assert de("Sofía Herrera", recordatorios_para(conn, FECHA)) == []


def test_cobro_automatico_en_proceso_no_recibe_recordatorio(conn):
    # Cuota 29 (Paula Muñoz): cobrada el viernes 27/11; el lunes 30/11 el banco aún no confirma.
    assert de("Paula Muñoz", recordatorios_para(conn, date(2026, 11, 30))) == []


def test_en_proceso_sin_confirmar_pasada_la_ventana_vuelve_a_recordarse(conn):
    # 27/11 + 3 días hábiles = 2/12; el 3/12 ya pasó la ventana.
    assert de("Paula Muñoz", recordatorios_para(conn, date(2026, 12, 2))) == []
    assert len(de("Paula Muñoz", recordatorios_para(conn, date(2026, 12, 3)))) == 1


def test_cuota_anulada_no_recibe_recordatorio(conn):
    assert de("Andrea Lagos", recordatorios_para(conn, FECHA)) == []


def test_apoderado_con_hijos_en_dos_colegios_recibe_un_solo_correo(conn):
    recordatorios = de("Rodrigo Soto", recordatorios_para(conn, FECHA))

    assert len(recordatorios) == 1
    assert recordatorios[0]["total_clp"] == 580000
    colegios = {c["colegio"]: c for c in recordatorios[0]["colegios"]}
    assert colegios["Cordillera Azul La Florida"]["subtotal_clp"] == 370000
    assert [c["alumno"] for c in colegios["Cordillera Azul La Florida"]["cuotas"]] == [
        "Lucas Soto", "Martina Soto"]
    assert colegios["Cordillera Azul Ñuñoa"]["subtotal_clp"] == 210000
    assert colegios["Cordillera Azul La Florida"]["link_pago"] != colegios["Cordillera Azul Ñuñoa"]["link_pago"]


def test_hijos_del_mismo_colegio_van_en_una_sola_seccion(conn):
    recordatorios = de("Jorge Pino", recordatorios_para(conn, FECHA))

    assert len(recordatorios) == 1
    (colegio,) = recordatorios[0]["colegios"]
    assert len(colegio["cuotas"]) == 2
    assert recordatorios[0]["total_clp"] == 336000
