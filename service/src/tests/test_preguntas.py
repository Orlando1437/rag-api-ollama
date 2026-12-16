from app.services.prompts import SIN_INFORMACION
from tests.conftest import HORARIO, VACACIONES


def _preguntar(client, esperado=200, **cuerpo):
    r = client.post("/api/preguntas", json=cuerpo)
    assert r.status_code == esperado, r.text
    return r.json()


def test_responde_con_el_documento_correcto(client, cargar, ollama):
    vacaciones = cargar("vacaciones.txt", VACACIONES)
    cargar("horario.md", HORARIO)

    datos = _preguntar(client, pregunta="¿Cuántos días de vacaciones pagadas tengo por año?")["data"]
    assert datos["respuesta"] == "Respuesta simulada según el fragmento [1]."
    assert datos["modelo"] == "modelo-simulado"
    primera = datos["fuentes"][0]
    assert primera["numero"] == 1
    assert primera["id_documento"] == vacaciones["id"]
    assert primera["documento"] == "vacaciones.txt"
    assert 0 < primera["similitud"] <= 1
    assert "30 días" in primera["texto"]

    # El modelo recibió las reglas, los fragmentos numerados y la pregunta.
    sistema, usuario = ollama.mensajes_chat[-1]
    assert sistema["role"] == "system" and "SOLO" in sistema["content"]
    assert '<fragmento numero="1" documento="vacaciones.txt">' in usuario["content"]
    assert "¿Cuántos días de vacaciones pagadas tengo por año?" in usuario["content"]


def test_fuentes_ordenadas_por_similitud(client, cargar):
    cargar("vacaciones.txt", VACACIONES)
    cargar("horario.md", HORARIO)
    fuentes = _preguntar(client, pregunta="horario de la oficina los sábados")["data"]["fuentes"]
    assert fuentes[0]["documento"] == "horario.md"
    similitudes = [f["similitud"] for f in fuentes]
    assert similitudes == sorted(similitudes, reverse=True)


def test_sin_informacion_no_llama_al_modelo(client, cargar, ollama):
    cargar("vacaciones.txt", VACACIONES)
    datos = _preguntar(client, pregunta="receta de ceviche peruano con limón")["data"]
    assert datos["respuesta"] == SIN_INFORMACION
    assert datos["fuentes"] == []
    assert datos["modelo"] is None
    assert ollama.mensajes_chat == []


def test_documento_anulado_no_se_usa(client, cargar):
    doc = cargar("vacaciones.txt", VACACIONES)
    client.patch(f"/api/documentos/{doc['id']}/estado", json={"estado": "ANULADO"})
    datos = _preguntar(client, pregunta="¿Cuántos días de vacaciones tengo?")["data"]
    assert datos["fuentes"] == []


def test_filtrar_por_documentos(client, cargar):
    cargar("vacaciones.txt", VACACIONES)
    horario = cargar("horario.md", HORARIO)
    fuentes = _preguntar(
        client, pregunta="vacaciones y horario de oficina", documentos=[horario["id"]]
    )["data"]["fuentes"]
    assert fuentes
    assert {f["id_documento"] for f in fuentes} == {horario["id"]}


def test_max_fragmentos(client, cargar):
    texto = "\n\n".join(f"Regla {i}: el reglamento interno de la empresa indica algo sobre el reglamento." for i in range(10))
    cargar("reglamento.txt", texto)
    fuentes = _preguntar(client, pregunta="¿Qué dice el reglamento interno?", max_fragmentos=2)["data"]["fuentes"]
    assert len(fuentes) <= 2


def test_margen_descarta_fragmentos_lejanos_al_mejor(client, cargar, monkeypatch):
    from app.services import pregunta_service

    cargar("vacaciones.txt", VACACIONES)
    cargar("horario.md", HORARIO)
    pregunta = "días de vacaciones pagadas por año de trabajo"
    monkeypatch.setattr(pregunta_service, "BUSQUEDA_MIN_SIMILITUD", 0.0)  # sin mínimo: entran todos
    todas = _preguntar(client, pregunta=pregunta)["data"]["fuentes"]
    assert {f["documento"] for f in todas} == {"vacaciones.txt", "horario.md"}

    monkeypatch.setattr(pregunta_service, "BUSQUEDA_MARGEN_SIMILITUD", 0.1)
    fuentes = _preguntar(client, pregunta=pregunta)["data"]["fuentes"]
    mejor = fuentes[0]["similitud"]
    assert {f["documento"] for f in fuentes} == {"vacaciones.txt"}
    assert all(f["similitud"] >= mejor - 0.1 for f in fuentes)


def test_pregunta_muy_corta(client):
    r = client.post("/api/preguntas", json={"pregunta": "  a  "})
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["type"].endswith("#datos-invalidos")


def test_ollama_caido_al_preguntar(client, cargar, ollama):
    cargar("vacaciones.txt", VACACIONES)
    ollama.caido = True
    r = client.post("/api/preguntas", json={"pregunta": "¿Cuántos días de vacaciones tengo?"})
    assert r.status_code == 503
    assert r.json()["type"].endswith("#ollama-no-disponible")
