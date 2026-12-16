from app.services import documento_service
from tests.conftest import HORARIO, VACACIONES, pdf_con_texto


def test_cargar_txt_lo_fragmenta(cargar):
    doc = cargar("vacaciones.txt", VACACIONES)
    assert doc["nombre"] == "vacaciones.txt"
    assert doc["tipo"] == "txt"
    assert doc["estado"] == "ACTIVO"
    assert doc["total_fragmentos"] >= 1
    assert doc["tamano_bytes"] == len(VACACIONES.encode())


def test_cargar_markdown_y_pdf(cargar):
    assert cargar("horario.md", HORARIO)["tipo"] == "md"
    pdf = cargar("manual.pdf", pdf_con_texto("Manual de uso del sistema de inventario"))
    assert pdf["tipo"] == "pdf"
    assert pdf["total_fragmentos"] == 1


def test_ver_fragmentos_en_orden(client, cargar):
    texto = "\n\n".join(f"Párrafo número {i}. " + "Texto de relleno para el párrafo. " * 6 for i in range(6))
    doc = cargar("largo.txt", texto)
    assert doc["total_fragmentos"] > 1

    r = client.get(f"/api/documentos/{doc['id']}/fragmentos")
    datos = r.json()["data"]
    assert datos["total"] == doc["total_fragmentos"]
    assert [f["orden"] for f in datos["items"]] == list(range(doc["total_fragmentos"]))
    assert all(len(f["texto"]) <= 300 for f in datos["items"])


def test_listar_paginado_y_buscar(client, cargar):
    cargar("vacaciones.txt", VACACIONES)
    cargar("horario.md", HORARIO)

    r = client.get("/api/documentos", params={"limit": 1})
    datos = r.json()["data"]
    assert datos["total"] == 2
    assert len(datos["items"]) == 1
    assert datos["items"][0]["nombre"] == "horario.md"  # el más reciente primero

    r = client.get("/api/documentos", params={"buscar": "VACA"})
    assert [d["nombre"] for d in r.json()["data"]["items"]] == ["vacaciones.txt"]


def test_anular_y_reactivar(client, cargar):
    doc = cargar("vacaciones.txt", VACACIONES)
    r = client.patch(f"/api/documentos/{doc['id']}/estado", json={"estado": "ANULADO"})
    assert r.status_code == 200
    assert r.json()["message"] == "Documento anulado correctamente"
    assert client.get(f"/api/documentos/{doc['id']}").json()["data"]["estado"] == "ANULADO"

    r = client.get("/api/documentos", params={"estado": "ACTIVO"})
    assert r.json()["data"]["total"] == 0

    r = client.patch(f"/api/documentos/{doc['id']}/estado", json={"estado": "ACTIVO"})
    assert r.json()["data"]["estado"] == "ACTIVO"


def test_nombre_con_ruta_se_limpia(cargar):
    doc = cargar("../../carpeta/secreto.txt", VACACIONES)
    assert doc["nombre"] == "secreto.txt"


# --- Errores (RFC 9457) --------------------------------------------------------------------

def _es_problema(r, status: int, codigo: str):
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith("application/problem+json")
    cuerpo = r.json()
    assert cuerpo["status"] == status
    assert cuerpo["type"].endswith(f"#{codigo}")
    assert cuerpo["success"] is False
    assert cuerpo["detail"] == cuerpo["message"]
    return cuerpo


def test_tipo_no_permitido(cargar):
    r = cargar("contrato.docx", b"PK\x03\x04 contenido", esperado=415)
    cuerpo = _es_problema(r, 415, "tipo-de-archivo-no-permitido")
    assert cuerpo["title"] == "Tipo de archivo no permitido"
    assert cuerpo["instance"] == "/api/documentos"


def test_archivo_vacio(cargar):
    _es_problema(cargar("vacio.txt", "   \n ", esperado=422), 422, "documento-sin-texto")


def test_pdf_sin_texto(cargar):
    _es_problema(cargar("escaneado.pdf", pdf_con_texto(""), esperado=422), 422, "documento-sin-texto")


def test_pdf_danado(cargar):
    _es_problema(cargar("roto.pdf", b"%PDF-1.4 esto no es un pdf", esperado=422), 422, "documento-sin-texto")


def test_archivo_muy_grande(cargar, monkeypatch):
    monkeypatch.setattr(documento_service, "MAX_BYTES", 100)
    _es_problema(cargar("grande.txt", "x" * 101, esperado=413), 413, "archivo-muy-grande")


def test_duplicado(cargar, client):
    doc = cargar("vacaciones.txt", VACACIONES)
    cuerpo = _es_problema(cargar("copia.txt", VACACIONES, esperado=409), 409, "documento-duplicado")
    assert cuerpo["data"]["id_documento"] == doc["id"]

    client.patch(f"/api/documentos/{doc['id']}/estado", json={"estado": "ANULADO"})
    cuerpo = _es_problema(cargar("copia.txt", VACACIONES, esperado=409), 409, "documento-duplicado")
    assert "reactivarlo" in cuerpo["detail"]


def test_documento_inexistente(client):
    r = client.get("/api/documentos/999999")
    cuerpo = _es_problema(r, 404, "documento-no-encontrado")
    assert cuerpo["instance"] == "/api/documentos/999999"
    assert "999999" in cuerpo["detail"]


def test_estado_invalido(client, cargar):
    doc = cargar("vacaciones.txt", VACACIONES)
    r = client.patch(f"/api/documentos/{doc['id']}/estado", json={"estado": "BORRADO"})
    cuerpo = _es_problema(r, 422, "datos-invalidos")
    assert cuerpo["detail"].startswith("estado:")
    assert cuerpo["data"]["errores"]


def test_ollama_caido(cargar, ollama, client):
    ollama.caido = True
    _es_problema(cargar("vacaciones.txt", VACACIONES, esperado=503), 503, "ollama-no-disponible")
    assert client.get("/api/documentos").json()["data"]["total"] == 0  # no quedó nada a medias
