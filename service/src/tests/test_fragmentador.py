import pytest

from app.services.fragmentador import fragmentar


def test_texto_corto_un_solo_fragmento():
    assert fragmentar("Hola mundo.", 100, 10) == ["Hola mundo."]


def test_texto_vacio():
    assert fragmentar("  \n\n  ", 100, 10) == []


def test_junta_parrafos_hasta_el_tamano():
    texto = "Uno.\n\nDos.\n\nTres."
    assert fragmentar(texto, 100, 10) == ["Uno.\n\nDos.\n\nTres."]


def test_ningun_fragmento_supera_el_tamano():
    texto = "\n\n".join(("Oración de prueba número %d. " % i) * 8 for i in range(20))
    fragmentos = fragmentar(texto, 200, 40)
    assert len(fragmentos) > 1
    assert all(len(f) <= 200 for f in fragmentos)


def test_solape_repite_oraciones_completas_del_anterior():
    texto = "\n\n".join(f"Párrafo {i} con varias palabras. Cierre corto {i}." for i in range(8))
    fragmentos = fragmentar(texto, 150, 40)
    assert len(fragmentos) > 1
    for anterior, siguiente in zip(fragmentos, fragmentos[1:]):
        ultima_oracion = anterior.split(". ")[-1].split("\n\n")[-1]
        assert siguiente.startswith(ultima_oracion)


def test_solape_nunca_corta_una_oracion():
    # Caso real que fallaba: el solape empezaba en "en un mismo mes se descuentan..."
    texto = ("Se considera tardanza llegar después de las 8:40. "
             "Tres tardanzas en un mismo mes se descuentan como medio día de trabajo.\n\n"
             + "Otro párrafo con información distinta que ocupa bastante espacio.")
    fragmentos = fragmentar(texto, 180, 80)
    assert fragmentos[1].startswith("Tres tardanzas en un mismo mes")


def test_sin_solape_si_la_ultima_oracion_no_entra():
    texto = "\n\n".join("Una oración bastante larga que no entra en el solape pedido." for _ in range(4))
    fragmentos = fragmentar(texto, 130, 20)
    assert all(f.startswith("Una oración") for f in fragmentos)


def test_cada_titulo_empieza_un_fragmento_con_su_titulo():
    texto = ("# Reglamento\n\n## Horario\n\nSe entra a las 8:30.\n\n"
             "## Vacaciones\n\nSon 30 días al año.")
    assert fragmentar(texto, 300, 40) == [
        "Horario\n\nSe entra a las 8:30.",
        "Vacaciones\n\nSon 30 días al año.",
    ]


def test_el_solape_no_cruza_secciones():
    texto = "## A\n\nPrimera oración de A.\n\n## B\n\nPrimera oración de B."
    fragmentos = fragmentar(texto, 300, 100)
    assert "de A" not in fragmentos[1]


def test_titulo_pegado_a_su_parrafo():
    assert fragmentar("## Horario\nSe entra a las 8:30.", 300, 40) == ["Horario\n\nSe entra a las 8:30."]


def test_usa_el_titulo_mas_cercano():
    texto = "# Doc\n\n## A\n\n### A1\n\nTexto uno.\n\n## B\n\nTexto dos."
    assert fragmentar(texto, 300, 0) == ["A1\n\nTexto uno.", "B\n\nTexto dos."]


def test_secciones_largas_respetan_el_tamano_con_la_ruta():
    texto = "# Título del documento\n\n## Sección\n\n" + "Una oración de relleno. " * 60
    fragmentos = fragmentar(texto, 200, 40)
    assert len(fragmentos) > 1
    assert all(len(f) <= 200 and f.startswith("Sección") for f in fragmentos)


def test_documento_solo_con_titulos():
    assert fragmentar("# Solo un título", 100, 10) == ["Solo un título"]


def test_saltos_de_linea_sueltos_se_unen():
    # Típico de un PDF: cada línea termina en salto aunque sea el mismo párrafo.
    assert fragmentar("Esta es una\nmisma oración\npartida.", 100, 10) == ["Esta es una misma oración partida."]


def test_palabra_gigante_se_corta():
    fragmentos = fragmentar("a" * 250, 100, 0)
    assert fragmentos == ["a" * 100, "a" * 100, "a" * 50]


def test_no_pierde_texto():
    texto = "\n\n".join(f"Dato único {i}." for i in range(50))
    unido = " ".join(fragmentar(texto, 80, 0))
    for i in range(50):
        assert f"Dato único {i}." in unido


@pytest.mark.parametrize("tamano,solape", [(10, 0), (100, 60), (100, -1)])
def test_parametros_invalidos(tamano, solape):
    with pytest.raises(ValueError):
        fragmentar("texto", tamano, solape)
