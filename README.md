# Catálogo de cartas de Detective Conan

Script para descargar datos del [catálogo oficial](https://www.takaratomy.co.jp/products/conan-cardgame/cardlist/) y traducirlos del japonés al inglés con DeepL. Requiere Python 3.8 o posterior y conexión a internet.

## Preparar los archivos

Pon un archivo `.txt` por mazo en `Mazos`, por ejemplo `Mazos/Mi mazo.txt`. Escribe un **ID exacto** por línea, respetando los ceros iniciales:

```text
0903
```

Añade las cartas que no pertenecen a un mazo en `Cartas sueltas.txt` con el mismo formato. Las líneas vacías y las que comienzan con `#` se ignoran. Guarda los TXT en UTF-8.

## Ejecutar

Instala la dependencia desde PowerShell, en esta carpeta:

```powershell
python -m pip install -r requirements.txt
```

Edita el archivo `.env` junto al script y agrega tu clave:

```text
DEEPL_API_KEY=tu-clave-de-api
```

Después ejecuta:

```powershell
python .\conan_cartas.py
```

Necesitas una clave de **DeepL API**, no una contraseña de DeepL. Consulta [cómo obtenerla](https://developers.deepl.com/docs/getting-started/quickstart). No compartas el archivo `.env` ni tu clave: `.gitignore` excluye `.env` de Git. Si también tienes definida `DEEPL_API_KEY` como variable de entorno, esta tiene prioridad sobre el archivo. El script busca `.env` junto a sí mismo incluso cuando se usa `--directorio`.

La traducción envía los textos de las cartas a DeepL y puede consumir cuota o generar cargos según tu plan. Por defecto se usa DeepL API Free; para API Pro ejecuta:

```powershell
python .\conan_cartas.py --deepl-pro
```

Las claves de API Free terminan en `:fx`: no uses `--deepl-pro` con ellas. Si DeepL devuelve HTTP 403, comprueba que la clave corresponda al plan y que tenga permiso para traducir.

Para descargar sin traducir ni usar una clave:

```powershell
python .\conan_cartas.py --sin-traduccion
```

Después puedes ejecutar el comando normal para descargar y traducir. Cada carta nueva se guarda en `docs/cartas.json` inmediatamente después de descargarla y se actualiza tras traducirla. Las cartas que ya están guardadas se omiten para no volver a consultarlas ni traducirlas; sus mazos se siguen sincronizando con los TXT. Si falla la descarga o traducción, las cartas ya guardadas permanecen en el JSON; corrige el error y vuelve a ejecutar. Si no se encuentra algún ID se informa en pantalla y se devuelve un código de error; los IDs encontrados se guardan. Con `--directorio`, los TXT se leen de la carpeta indicada y los JSON se guardan en su subcarpeta `docs`.

Para volver a consultar y actualizar las cartas incluidas en los TXT, ejecuta `python .\conan_cartas.py --actualizar-cartas`. Este modo puede consumir cuota de DeepL; agrega `--sin-traduccion` para actualizar solo los datos japoneses.

## Resultado

`docs/cartas.json` contiene una lista de objetos, uno por ID, aunque aparezca varias veces o en distintos TXT. El campo `mazos` es una lista con los nombres de los archivos de mazo sin `.txt`, por ejemplo `["Mazo A", "Mazo B"]`. Una carta que solo está en `Cartas sueltas.txt` tiene `"mazos": []`. Las repeticiones de un ID dentro del mismo mazo no se registran en el JSON.

Se busca la coincidencia exacta del campo `card_id`, no los resultados parecidos de la búsqueda. Si hay varias versiones del mismo ID, se usa la primera del catálogo.

Cada objeto contiene `card_id` (ID), `name` (nombre del catálogo), `mazos`, `type` (tipo de carta), `color`, `category` (características), `feature` (habilidad principal) y las habilidades adicionales `hirameki`, `cut_in` y `henso`, además de los campos `_en` con sus traducciones. El nombre japonés se obtiene de `title` en el catálogo oficial y se traduce como `name_en`. Las tres características del catálogo se combinan en `category`. Los valores de texto ausentes quedan como cadenas vacías. Los IDs se guardan como texto, incluidos los ceros iniciales. Para añadir estos campos a un catálogo anterior, usa `--actualizar-cartas`; los textos nuevos se traducen con DeepL y pueden consumir cuota.

También se guardan `level` (nivel, obtenido del campo `cost` del catálogo), `ap` y `lp` como texto, sin traducción; cuando no corresponden o faltan, quedan vacíos. Para añadirlos a las cartas existentes incluidas en los TXT, usa `--actualizar-cartas`; puedes agregar `--sin-traduccion` para actualizarlas sin DeepL.

`image_url` enlaza a la imagen de la primera versión encontrada; `source_url` enlaza a la búsqueda oficial por ID, que puede mostrar también otras cartas o versiones. `local_image_url` es la ruta de la copia local cuando se ha descargado. El script de cartas no descarga imágenes.

Al ejecutar el script se sincronizan los mazos de todas las cartas ya guardadas con los TXT, antes de hacer descargas. El JSON conserva las cartas existentes aunque se eliminen de los TXT, pero sus mazos se actualizan a `[]`; para quitarlas del catálogo, edita el JSON. Si no hay ningún ID en los TXT, el script avisa sin actualizar el archivo. Al actualizar una carta, se conservan sus traducciones anteriores cuando el texto japonés no cambió.

Las traducciones automáticas pueden contener errores, especialmente nombres y terminología del juego. `docs/traducciones.json` guarda una caché para no volver a consumir cuota por textos ya traducidos. `--sin-traduccion` no usa la caché ni solicita traducciones, pero conserva las traducciones ya presentes en el JSON para textos que no hayan cambiado.

### Términos y traducciones reutilizables

`terminos.json`, junto al script y fuera de `docs`, contiene un diccionario editable de expresiones japonesas exactas y sus traducciones al inglés, incluidos sus corchetes o paréntesis. Por ejemplo:

```json
"【ヒラメキ】": "[Inspiration]"
```

Al traducir un texto nuevo, el script reconoce las expresiones del diccionario, da prioridad a la coincidencia más larga y protege su traducción mientras DeepL traduce el resto en contexto. Las expresiones no reconocidas también se envían a DeepL. Si todo el texto japonés está en el diccionario, no se hace ninguna solicitud. Después se guarda la traducción completa en `docs/traducciones.json` y en la carta; la página no necesita el diccionario. Las solicitudes a DeepL pueden consumir cuota, incluso cuando incluyen términos protegidos.

Las etiquetas japonesas entre `【】`, `〚〛` o `［］` que no estén en el diccionario se traducen por separado una sola vez, se guardan en la misma caché y se protegen al traducir el resto de cada texto. Así, una misma etiqueta reutiliza su traducción en distintas cartas. Los términos de `terminos.json` tienen prioridad sobre la caché; puedes añadir allí correcciones para esas etiquetas. Las etiquetas guardadas en la caché no se vuelven a traducir automáticamente.

Editar `terminos.json` no modifica automáticamente las traducciones completas ya guardadas. Para volver a traducir todas las entradas de la caché y las cartas guardadas con el diccionario actual:

```powershell
python .\conan_cartas.py --actualizar-traducciones
```

Este comando puede consumir cuota y **reemplaza las traducciones completas existentes**, incluidas correcciones manuales. Es necesario ejecutarlo para aplicar las etiquetas consistentes a traducciones completas ya guardadas; reutiliza las traducciones de etiquetas de la caché salvo que se indiquen en `terminos.json`. Guarda cada texto y actualiza las cartas correspondientes progresivamente. Si se interrumpe, puedes volver a ejecutarlo, aunque volverá a procesar también los textos ya actualizados. Con `--directorio` se usa el catálogo de esa carpeta, pero el diccionario sigue siendo el que está junto al script.

Si el JSON se creó antes de incluir enlaces de imagen, actualízalos sin traducir ni usar DeepL:

```powershell
python .\conan_cartas.py --actualizar-enlaces
```

Consulta el catálogo para cada ID del JSON y guarda cada actualización inmediatamente. Conserva los demás datos y avisa si no encuentra la carta o su imagen. En caso de error puedes volver a ejecutar el comando.

### Descargar imágenes

Después de descargar las cartas, ejecuta:

```powershell
python .\descargar_imagenes.py
```

Descarga las imágenes JPG desde `image_url` a `docs/imagenes` y añade `local_image_url` a cada carta. Cada imagen y su ruta se guardan antes de continuar con la siguiente; si alguna falla, informa el error, continúa con las demás y devuelve un código de error. Al repetir el comando reutiliza los JPG ya guardados y vuelve a intentar los faltantes o incompletos. No necesita DeepL. Con `--directorio` utiliza la carpeta `docs` de la ruta indicada.

Si cambia el enlace oficial al actualizar una carta, se descarta su ruta local anterior; ejecuta de nuevo el descargador para obtener la nueva imagen. Para forzar una descarga cuando el enlace no haya cambiado, elimina el JPG correspondiente y ejecuta el comando otra vez. Publica también `docs/imagenes` junto con el catálogo.

## Página web para jugar

La carpeta `docs` contiene una página estática. Al abrirla no se muestran cartas ni se descargan imágenes: selecciona un mazo o **Cartas sueltas**, busca por ID y toca una carta para ver su imagen, habilidad en inglés y texto original. **Cartas sueltas** incluye todas las cartas, también las de los mazos. La página intenta cargar primero las imágenes locales; si faltan o fallan, utiliza el enlace al sitio oficial, que necesita conexión.

El descargador usa directamente `docs/cartas.json`; no hace falta copiarlo. Si quedan JSON de versiones anteriores en la carpeta principal o en `web`, compara su contenido con los de `docs` y muévelos o elimina los duplicados antes de ejecutar el script.

Para probarla en el computador, ejecuta desde la carpeta del proyecto:

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Abre `http://localhost:8000` en el navegador. No abras el HTML directamente: el navegador puede bloquear la lectura del JSON.

Para verla en un celular conectado a la misma red Wi-Fi, en lugar del comando anterior usa:

```powershell
python -m http.server 8000 --bind 0.0.0.0 --directory docs
```

Consulta la dirección IPv4 local del computador con `ipconfig` y abre `http://DIRECCION-IP:8000` en el celular. El firewall podría pedir autorización. Usa esta opción solo en una red de confianza: cualquiera en esa red que pueda conectarse podrá ver los archivos de `docs`, incluida la caché de traducciones. Detén el servidor con `Ctrl+C`.

También puedes publicar `docs` en un alojamiento estático para abrirlo desde cualquier lugar. La web no necesita `traducciones.json`, así que puedes excluirlo de la publicación. No publiques `.env` ni la carpeta completa del proyecto. Cada vez que actualices las cartas, vuelve a publicar el catálogo. No hay traducción ni descarga de datos desde la página.
