# API de clases y eventos

`POST /classes` sigue aceptando el cuerpo anterior de Android. Los campos nuevos son opcionales. `PUT /classes/{id}` sigue siendo parcial y aplica la misma validación a los campos enviados. Cuando se cambia una hora, compara el rango resultante con la otra hora guardada. Los horarios admiten `HH:MM` o `HH:MM:SS`.

- `postType` admite `class` y `event`. Por defecto, se crea una clase. Un evento requiere `eventDate` en formato ISO 8601.
- `isFree` es booleano. Al marcarlo como verdadero, `price` queda en `null`. El precio admite valores no negativos con hasta dos decimales, o `null`. Cuando se guarda un precio sin moneda, se utiliza `MXN`. La respuesta envía el precio como número JSON.
- `eventDate` acepta ISO 8601. Una entrada sin zona se interpreta en `America/Mexico_City`. Una fecha sin hora corresponde a la medianoche en esa zona. Si la entrada tiene un desplazamiento explícito o `Z`, se usa esa zona para determinar el instante. Se guarda en UTC con precisión de segundos y se devuelve con `+00:00` explícito.
- `date` conserva el formato `YYYY-MM-DD` que usa Android. Es el día calendario en `America/Mexico_City` del evento o, si no hay evento, de la publicación. Por ejemplo, `2030-07-15T23:30:00` se devuelve como `eventDate: "2030-07-16T05:30:00+00:00"` y `date: "2030-07-15"`. `publishDate` conserva el día UTC de publicación y su formato anterior.
- `spotifyPlaylistUrl`, cuando se proporciona, requiere HTTPS y el host `open.spotify.com`.
- `instructorName` es opcional en `POST` y `PUT`. Se recortan los espacios de los extremos y se admiten hasta 120 caracteres. Un valor `null`, vacío o compuesto solo por espacios se guarda como `null` y la respuesta usa el nombre del publicador. Omitir el campo en un `PUT` conserva el nombre guardado.

## Listar publicaciones

`GET /classes` conserva una lista JSON. `GET /classes/{id}` y `GET /classes/me` usan la misma representación de publicación.

| Parámetro | Comportamiento |
|---|---|
| `type=class\|event` | Filtra por tipo. El orden compara cada `eventDate` con el instante actual en UTC, con precisión de hora, minuto y segundo. Primero aparecen los eventos por venir en orden ascendente, incluidos los que empiezan en ese instante. Después aparecen los pasados en orden descendente. Los registros heredados que carezcan de fecha quedan al final. Sin el filtro de eventos se ordena por `publishDate` descendente. Los empates se resuelven por ID. |
| `free=true` | Incluye publicaciones con `isFree` verdadero o precio cero. Omitirlo incluye gratuitas y de pago, o sin precio. |
| `limit` | Entero entre 1 y 50 cuando se envía. Sin `limit`, el servidor devuelve hasta **500** filas para conservar el listado de clientes anteriores dentro de ese límite. |
| `offset` | Entero no negativo. Omite filas después de aplicar los filtros y el orden. Su valor por defecto es 0. |

Un valor inválido o repetido para cualquiera de estos parámetros devuelve HTTP `400`.

## Publicaciones del perfil público

Cada elemento de `posts` en `GET /usuarios/{id}` usa la misma representación que `GET /classes/{id}`, incluidos los campos de eventos, `free` y `totalFavorites`. Por compatibilidad, cada elemento también devuelve `name` y `thumbnailUrl` con sus valores originales, que pueden ser `null`. Los campos `title` e `imageUrl` usan los mismos valores de respaldo que en `/classes`.

## Respuestas de autenticación y perfil

- `POST /auth/google-login` devuelve `502` con el campo `error` si falla la conexión con Google o se agota el tiempo de espera. Un token rechazado por Google sigue devolviendo `401` y una audiencia incorrecta, `403`.
- `PUT /usuarios/setup-initial` devuelve `400` con el campo `error` si `favoriteStyles` queda vacío al recortar y descartar los elementos en blanco. Por ejemplo, `[" Salsa ", "  "]` se acepta y se devuelve como `["Salsa"]`.
