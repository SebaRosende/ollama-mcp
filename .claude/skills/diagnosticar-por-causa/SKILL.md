---
name: diagnosticar-por-causa
description: Usar ante un error, una trivia que no aparece, un lote trabado, límites de uso de un proveedor, un número raro en los reportes o un comportamiento extraño del panel de trivias, antes de proponer o aplicar un arreglo. Recorre las capas del sistema en orden y solo leyendo.
---

# Diagnosticar por causa

> **NO ARREGLO NADA SIN SABER EN QUÉ CAPA ESTÁ LA FALLA Y POR QUÉ.**

El diagnóstico es **solo lectura** y sin llamadas a un LLM. La base se abre así, porque `db.conectar()` crea tablas y migra:
`sqlite3.connect("file:datos/trivias.db?mode=ro", uri=True)`. No se lee `.env`.

## 1. «La trivia no aparece»

Recorrer en orden y parar donde el dato deja de estar:

1. **Wikipedia y MCP:** ¿está la copia en `datos/articulos/`?
2. **Agente:** `datos/logs/`. ¿Llamó a `registrar_trivia`, o el lote quedó pausado esperando aprobación?
3. **Validadores:** ¿está `rechazada`? Mirar `veredicto_codigo` y `motivo_rechazo`.
4. **Revisor:** ¿sigue `pendiente`? La cola principal muestra solo lo ya revisado y sin etiqueta humana.
5. **Base:** fila en `trivias` y en `etiquetas`. La decisión humana va aparte y no cambia `estado`.
6. **Servidor:** qué devuelve `/api/trivias` y si el proceso es anterior al último cambio de código.
7. **Navegador:** vista, filtros de estado y lote, y caché.

## 2. El lote falla o se traba

1. Leer el error completo en `datos/logs/`.
2. Separar **límite de uso** (429, cupo diario), **proveedor caído** (503, 504), **modelo inexistente** (404) y **error propio**.
3. Revisar `datos/PARAR`, `datos/PARAR_REVISION` y `datos/GENERANDO.lock`.
4. Confirmar qué proveedor respondió de verdad. En trivias anteriores al 2026-12-22, `proveedor_gen` no es confiable.

## 3. Un número raro en los reportes

1. ¿Qué filas entran? Origen, estado, rechazadas, mezcladas (`semilla`) y con etiqueta.
2. ¿El campo significa lo que parece? En datos viejos, `estado` pudo ser pisado por una decisión humana.
3. Recalcularlo desde la base con una consulta propia y comparar.

## Excusas que no valen

| Excusa | Lo que corresponde |
|---|---|
| «Pruebo esto a ver si anda» | Primero la hipótesis y la evidencia |
| «Agrego un reintento o más tiempo» | Tapa el síntoma: buscar por qué falla |
| «Es la cuota» | Mostrar el error que lo prueba |
| «Es culpa del modelo» | Ver el pedido y la respuesta de la tool |
| «Corrijo la base a mano» | Solo con OK del usuario y una copia previa |

## Al terminar

Informar la capa, la evidencia, la causa y el arreglo propuesto. Aplicarlo solo si el usuario pidió arreglar.
