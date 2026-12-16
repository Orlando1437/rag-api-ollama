def test_raiz(client):
    assert client.get("/").json() == {"message": "rag-api-ollama funcionando"}


def test_health_ok(client):
    datos = client.get("/health").json()
    assert datos["status"] == "ok"
    assert datos["database"] == "ok"


def test_health_degradado_si_ollama_no_responde(client, ollama):
    ollama.caido = True
    datos = client.get("/health").json()
    assert datos["status"] == "degradado"
    assert datos["ollama"]["status"] == "no disponible"


def test_ruta_inexistente_es_problema_rfc9457(client):
    r = client.get("/api/no-existe")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("application/problem+json")
    cuerpo = r.json()
    assert cuerpo["type"] == "about:blank"
    assert cuerpo["title"] == "Not Found"  # con about:blank, el título es el del estado HTTP
    assert cuerpo["detail"] == "La ruta solicitada no existe."
    assert cuerpo["instance"] == "/api/no-existe"


def test_metodo_no_permitido(client):
    r = client.delete("/api/documentos")
    assert r.status_code == 405
    assert r.json()["title"] == "Method Not Allowed"
