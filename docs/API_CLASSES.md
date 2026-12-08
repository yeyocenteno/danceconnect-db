# API de clases y eventos

`POST /classes` sigue aceptando el cuerpo anterior de Android. Los campos nuevos son opcionales. `PUT /classes/{id}` sigue siendo parcial y aplica la misma validación a los campos enviados. Cuando se cambia una hora, compara el rango resultante con la otra hora guardada. Los horarios admiten `HH:MM` o `HH:MM:SS`.

- `postType` admite `class` y `event`. Por defecto, se crea una clase. Un evento requiere `eventDate` en formato ISO 8601.
- `isFree` es booleano. Al marcarlo como verdadero, `price` queda en `null`. El precio admite valores no negativos con hasta dos decimales, o `null`. Cuando se guarda un precio sin moneda, se utiliza `MXN`. La respuesta envía el precio como número JSON.
- `eventDate` se guarda y ordena en UTC con precisión de segundos. Una fecha sin hora se interpreta como medianoche UTC. Una hora sin zona se interpreta en UTC. En la respuesta, `eventDate` lleva el instante completo y `date` conserva el formato `YYYY-MM-DD` que usa Android. `date` toma el día del evento si existe y, en su defecto, el día de publicación.
- `spotifyPlaylistUrl`, cuando se proporciona, requiere HTTPS y el host `open.spotify.com`.

## Listar publicaciones

`GET /classes` conserva una lista JSON. `GET /classes/{id}` y `GET /classes/me` usan la misma representación de publicación.

| Parámetro | Comportamiento |
|---|---|
| `type=class\|event` | Filtra por tipo. Los eventos por venir se ordenan por fecha ascendente desde el instante actual en UTC, seguidos por los pasados en orden descendente. Los registros heredados que carezcan de fecha quedan al final. Sin el filtro de eventos se ordena por `publishDate` descendente. Los empates se resuelven por ID. |
| `free=true` | Incluye publicaciones con `isFree` verdadero o precio cero. Omitirlo incluye gratuitas y de pago, o sin precio. |
| `limit` | Entero entre 1 y 50 cuando se envía. Sin `limit`, el servidor devuelve hasta **500** filas para conservar el listado de clientes anteriores dentro de ese límite. |
| `offset` | Entero no negativo. Omite filas después de aplicar los filtros y el orden. Su valor por defecto es 0. |

Un valor inválido o repetido para cualquiera de estos parámetros devuelve HTTP `400`.
