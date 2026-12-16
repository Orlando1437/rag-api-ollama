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


def test_solape_repite_el_final_del_anterior():
    texto = "\n\n".join(f"Párrafo {i} con varias palabras para llenar el espacio disponible." for i in range(6))
    fragmentos = fragmentar(texto, 150, 40)
    for anterior, siguiente in zip(fragmentos, fragmentos[1:]):
        ultima_palabra = anterior.split()[-1]
        assert ultima_palabra in siguiente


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
