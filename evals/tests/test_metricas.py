import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import metricas as m  # noqa: E402

FUENTES = [{"numero": 1, "documento": "a.md"}, {"numero": 2, "documento": "b.md"}]


def test_normalizar_quita_tildes_y_espacios():
    assert m.normalizar("  Días   ÚTILES ") == "dias utiles"


def test_contiene_claves_exige_una_opcion_de_cada_grupo():
    grupos = [["7 días", "siete días"], ["empaque"]]
    assert m.contiene_claves("Dentro de 7 dias, con su EMPAQUE original.", grupos)
    assert not m.contiene_claves("Dentro de 7 días.", grupos)


def test_es_abstencion_reconoce_ambas_frases():
    assert m.es_abstencion("No encontré información relacionada con tu pregunta en los documentos cargados.")
    assert m.es_abstencion("No encontré esa información en los documentos.")
    assert m.es_abstencion("El horario no está especificado en los documentos proporcionados [1].")
    assert not m.es_abstencion("La garantía no cubre golpes ni humedad [1].")
    # Responde en la primera oración; lo que "no se menciona" después es un detalle.
    assert not m.es_abstencion("No se reembolsa porque no hay comprobante [1]. Además, no se menciona X [2].")


def test_citas_validas():
    assert m.citas_validas("Son 12 meses [1].", FUENTES) is True
    assert m.citas_validas("Son 12 meses [3].", FUENTES) is False  # cita inventada
    assert m.citas_validas("Son 12 meses.", FUENTES) is False      # sin citas
    assert m.citas_validas("Lo que sea.", []) is None


def test_calificar_respondible_correcto():
    caso = {"tipo": "respondible", "documento": "a.md", "claves": [["12 meses"]]}
    r = m.calificar(caso, {"respuesta": "Tienen 12 meses de garantía [1].", "fuentes": FUENTES})
    assert r == {"correcto": True, "abstuvo": False, "formato": True, "recuperacion": True, "citas": True}


def test_formato_valido_rechaza_razonamiento_filtrado():
    assert m.formato_valido("Tienen 12 meses de garantía [1].")
    assert not m.formato_valido("Okay, let's see. The user is asking... 12 meses [1].")
    assert not m.formato_valido("12 meses [1]. " * 100)


def test_dato_correcto_dentro_del_razonamiento_no_cuenta():
    caso = {"tipo": "respondible", "documento": "a.md", "claves": [["12 meses"]]}
    r = m.calificar(caso, {"respuesta": "Okay, the context says 12 meses [1].", "fuentes": FUENTES})
    assert r["correcto"] is False and r["formato"] is False


def test_calificar_respondible_con_abstencion_es_incorrecto():
    caso = {"tipo": "respondible", "documento": "c.md", "claves": [["12 meses"]]}
    r = m.calificar(caso, {"respuesta": "No encontré esa información en los documentos.", "fuentes": FUENTES})
    assert r["correcto"] is False and r["abstuvo"] is True and r["recuperacion"] is False and r["citas"] is None


def test_calificar_sin_respuesta():
    caso = {"tipo": "sin_respuesta"}
    assert m.calificar(caso, {"respuesta": "No encontré esa información en los documentos.", "fuentes": []})["correcto"]
    assert not m.calificar(caso, {"respuesta": "París es la capital [1].", "fuentes": FUENTES})["correcto"]


def test_percentil():
    assert m.percentil([1, 2, 3, 4], 50) == 2.5
    assert m.percentil([5], 95) == 5
    assert m.percentil([], 50) is None


def test_resumir():
    filas = [
        {"tipo": "respondible", "correcto": True, "abstuvo": False, "recuperacion": True, "citas": True, "segundos": 1.0},
        {"tipo": "respondible", "correcto": False, "abstuvo": True, "recuperacion": False, "citas": None, "segundos": 3.0},
        {"tipo": "sin_respuesta", "correcto": True, "abstuvo": True, "recuperacion": None, "citas": None, "segundos": 0.2},
    ]
    r = m.resumir(filas)
    assert r["exactitud"] == 0.667
    assert r["exactitud_respondibles"] == 0.5
    assert r["recuperacion"] == 0.5
    assert r["citas_validas"] == 1.0          # solo cuenta donde aplica
    assert r["abstencion_correcta"] == 1.0
    assert r["abstencion_indebida"] == 0.5
    assert r["juez_fiel"] is None
