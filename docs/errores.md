# Errores de la API (RFC 9457)

Los errores se devuelven como **Problem Details** ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)) con el tipo de contenido `application/problem+json`:

```json
{
  "type": "https://github.com/Orlando1437/rag-api-ollama/blob/main/docs/errores.md#documento-no-encontrado",
  "title": "Documento no encontrado",
  "status": 404,
  "detail": "El documento 15 no existe.",
  "instance": "/api/documentos/15",
  "success": false,
  "message": "El documento 15 no existe.",
  "data": null
}
```

| Campo | Qué es |
|---|---|
| `type` | Identifica el tipo de error: apunta a la sección de este documento. |
| `title` | Nombre corto del tipo de error (siempre igual para el mismo `type`). |
| `status` | Código HTTP. |
| `detail` | Explicación de este caso concreto, para mostrar al usuario. |
| `instance` | Ruta que produjo el error. |
| `success`, `message`, `data` | Extensiones: mantienen el formato `{success, message, data}` de las respuestas exitosas. `message` es igual a `detail`. |

Los errores propios del framework (ruta inexistente, método no permitido, error interno) usan `"type": "about:blank"` y el nombre del estado HTTP como `title`, tal como indica el RFC.

---

## datos-invalidos

**422.** Algún dato de la petición no cumple las reglas (campo faltante, texto muy corto, estado no permitido…). `detail` indica el primer campo con problema; `data.errores` trae la lista completa.

## documento-no-encontrado

**404.** No existe un documento con ese `id`.

## tipo-de-archivo-no-permitido

**415.** Solo se aceptan archivos `.txt`, `.md` y `.pdf`.

## archivo-muy-grande

**413.** El archivo supera `DOCUMENTOS_MAX_MB` (5 MB por defecto).

## documento-sin-texto

**422.** El archivo está vacío o no es de texto (un binario renombrado), el PDF está dañado, protegido o no se puede procesar, o es un PDF escaneado (solo imágenes). Para un escaneado hay que pasarlo antes por un OCR.

## documento-duplicado

**409.** Ya se cargó un archivo con exactamente el mismo contenido (se compara su huella SHA-256). `data.id_documento` indica cuál es. Si ese documento está anulado, se puede reactivar con `PATCH /api/documentos/{id}/estado`.

## conflicto

**409.** Los datos chocan con una restricción de la base de datos. `data.restriccion` indica cuál.

## ollama-no-disponible

**503.** No se pudo conectar con Ollama, respondió con error o tardó más de `OLLAMA_TIMEOUT_SEGUNDOS`. Revisa que el contenedor `rag-ollama` esté encendido.

## modelo-no-disponible

**503.** El modelo configurado no está descargado en Ollama. `detail` indica el comando para descargarlo (`ollama pull <modelo>`).

## respuesta-llm-invalida

**502.** Ollama respondió algo que no se pudo interpretar, o el modelo de embeddings devuelve vectores de otro tamaño (la tabla espera 768 dimensiones, las de `nomic-embed-text`).
