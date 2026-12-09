# Catálogo de cartas de Detective Conan

Script para descargar datos del [catálogo oficial](https://www.takaratomy.co.jp/products/conan-cardgame/cardlist/) y traducirlos del japonés al inglés con DeepL. Requiere Python 3.8 o posterior y conexión a internet.

## Preparar los archivos

Pon un archivo `.txt` por mazo en `decks`, por ejemplo `decks/Mi mazo.txt`. Usa `partner: <ID>`, `case: <ID>` y `<ID> x<copias>` (el ID es texto, respeta los ceros iniciales):

```text
partner: P001
case: 0104
0091 x3
```

Cada mazo debe tener un partner, un case y exactamente 40 cartas, con un máximo de 3 copias por ID y sin IDs repetidos. El frontend muestra una copia por carta y, en la esquina izquierda, el número de copias (no aplica a partner ni case).

Añade las cartas que no pertenecen a un mazo en `Cartas sueltas.txt`, con un ID por línea. Las líneas vacías y las que comienzan con `#` se ignoran. Guarda los TXT en UTF-8.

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

Cada carta nueva se guarda en `docs/cartas.json` inmediatamente después de descargarla y se actualiza tras traducirla. Las cartas que ya están guardadas se omiten para no volver a consultarlas ni traducirlas; `docs/decks.json` se genera a partir de los TXT. Por eso, para traducir cartas ya guardadas con `--sin-traduccion` o con una traducción incompleta, usa `--actualizar-cartas` con una clave de DeepL; el comando normal las omite. Si falla la descarga o traducción, las cartas ya guardadas permanecen en el JSON: corrige el error y vuelve a ejecutar, usando `--actualizar-cartas` si alguna carta quedó sin traducir. Si no se encuentra algún ID se informa en pantalla y se devuelve un código de error; los IDs encontrados se guardan. Con `--directorio`, los TXT se leen de la carpeta indicada y los JSON se guardan en su subcarpeta `docs`.

Para regenerar solamente los mazos, sin descargar cartas ni usar DeepL, ejecuta `python .\conan_cartas.py --actualizar-mazos`. Si añadiste IDs nuevos, ejecuta también el comando normal o `--sin-traduccion` para incorporarlos al catálogo.

Para volver a consultar y actualizar las cartas incluidas en los TXT, ejecuta `python .\conan_cartas.py --actualizar-cartas`. Este modo puede consumir cuota de DeepL; agrega `--sin-traduccion` para actualizar solo los datos japoneses.

## Flujos para añadir o actualizar un mazo

Ejecuta los comandos desde la carpeta del proyecto. En ambos casos, crea o edita `decks\Nombre del mazo.txt` en UTF-8 con el formato y las reglas de [Preparar los archivos](#preparar-los-archivos). También puedes descargar el TXT desde **Deck builder** y guardarlo en `decks`. El nombre del archivo, sin `.txt`, será el nombre del mazo en el selector de la página.

### 1. Todas las cartas ya existen y están traducidas

1. Comprueba que todos los IDs del TXT, incluidos partner y case, estén en `docs\cartas.json` y tengan sus traducciones disponibles. Si falta alguna carta o traducción, sigue el segundo flujo. Si solo faltan imágenes locales, ejecuta `python .\descargar_imagenes.py`; la página también puede usar la imagen oficial si no hay copia local.
2. Regenera los mazos:

   ```powershell
   python .\conan_cartas.py --actualizar-mazos
   ```

   Esto valida los TXT y actualiza `docs\decks.json`, sin consultar el catálogo ni DeepL. No comprueba que los IDs existan en `cartas.json`.
3. Sirve la página como se indica en [Página web para jugar](#página-web-para-jugar), recárgala y selecciona el mazo para comprobar sus cartas y cantidades. Para una página publicada, publica el `docs\decks.json` actualizado junto con el catálogo y demás archivos de `docs`; después recarga la página publicada.

### 2. Hay cartas nuevas que requieren traducción e imagen

1. Instala la dependencia y configura la clave de DeepL como se indica en [Ejecutar](#ejecutar). La traducción puede consumir cuota o generar cargos; añade `--deepl-pro` al comando siguiente si usas API Pro.
2. Regenera los mazos y descarga y traduce las cartas que aún no estén guardadas:

   ```powershell
   python .\conan_cartas.py
   ```

   El comando actualiza `docs\decks.json`, guarda las cartas en `docs\cartas.json` y reutiliza la caché `docs\traducciones.json`. Si una carta ya estaba guardada sin traducir, usa `python .\conan_cartas.py --actualizar-cartas` para volver a consultar las cartas incluidas en los TXT y completar sus traducciones; añade también `--deepl-pro` si corresponde.
3. Descarga las imágenes locales:

   ```powershell
   python .\descargar_imagenes.py
   ```

   Las imágenes se guardan en `docs\imagenes` y sus rutas en `docs\cartas.json`. El comando reutiliza las imágenes válidas ya descargadas.
4. Revisa los errores o IDs no encontrados y corrígelos antes de continuar. Comprueba el mazo, las traducciones y las imágenes en la página local. Para una página publicada, publica `docs\decks.json`, `docs\cartas.json` y las imágenes nuevas junto con los demás archivos necesarios de `docs`; después recarga la página publicada. `docs\traducciones.json` es una caché para el script y no es necesario publicarla.

## Resultado

`docs/cartas.json` contiene solo información de las cartas, una por ID. `docs/decks.json` contiene un objeto por nombre de mazo (nombre del TXT sin `.txt`), con los IDs `partner` y `case` y un objeto `cards` que asigna a cada ID su número de copias. Los IDs conservan los ceros iniciales.

Se busca la coincidencia exacta del campo `card_id`, no los resultados parecidos de la búsqueda. Si hay varias versiones del mismo ID, se usa la primera del catálogo.

Cada objeto contiene `card_id` (ID), `name` (nombre del catálogo), `type` (tipo de carta), `color`, `category` (características), `feature` (habilidad principal) y las habilidades adicionales `hirameki`, `cut_in` y `henso`, además de los campos `_en` con sus traducciones. El nombre japonés se obtiene de `title` en el catálogo oficial y se traduce como `name_en`. Las tres características del catálogo se combinan en `category`. Los valores de texto ausentes quedan como cadenas vacías. Los IDs se guardan como texto, incluidos los ceros iniciales. Para añadir estos campos a un catálogo anterior, usa `--actualizar-cartas`; los textos nuevos se traducen con DeepL y pueden consumir cuota.

También se guardan `level` (nivel, obtenido del campo `cost` del catálogo), `ap` y `lp` como texto, sin traducción; cuando no corresponden o faltan, quedan vacíos. Para añadirlos a las cartas existentes incluidas en los TXT, usa `--actualizar-cartas`; puedes agregar `--sin-traduccion` para actualizarlas sin DeepL.

`image_url` enlaza a la imagen de la primera versión encontrada; `source_url` enlaza a la búsqueda oficial por ID, que puede mostrar también otras cartas o versiones. `local_image_url` es la ruta de la copia local cuando se ha descargado. El script de cartas no descarga imágenes.

Al ejecutar el script normalmente se regeneran los mazos antes de hacer descargas. El catálogo conserva las cartas existentes aunque se eliminen de los TXT; para quitarlas, edita el JSON. Si no hay ningún ID en los TXT, el script avisa sin actualizar el catálogo. Al actualizar una carta, se conservan sus traducciones anteriores cuando el texto japonés no cambió.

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

La carpeta `docs` contiene una página estática que necesita `cartas.json` y `decks.json`. Al abrirla no se muestran cartas ni se descargan imágenes: selecciona un mazo o **All cards** en el selector, busca por ID y toca una carta para ver su imagen, habilidad en inglés y texto original. **All cards** incluye todas las cartas, también las de los mazos; el número de copias sobre la imagen solo se muestra al seleccionar un mazo concreto. La página intenta cargar primero las imágenes locales; si faltan o fallan, utiliza el enlace al sitio oficial, que necesita conexión.

En **All cards** puedes filtrar por uno o varios colores y tipos: se acepta cualquiera de los colores seleccionados y cualquiera de los tipos seleccionados, pero la carta debe cumplir ambos filtros. Una carta multicolor coincide si tiene al menos uno de los colores elegidos. Sin selección en un grupo, ese grupo no restringe los resultados. Al cambiar a un mazo predefinido los filtros se ocultan y dejan de aplicarse; al volver a **All cards**, conservan sus selecciones.

Pulsa **Deck builder** para mostrar u ocultar el panel y los botones de construcción. En **Deck**, usa los botones de las cartas para seleccionar un partner, un case y hasta tres copias de cada personaje o evento. Los contadores bajo las cartas representan la selección actual, independientemente de las copias del mazo predefinido que aparecen sobre las imágenes. El panel muestra las advertencias de validación sin impedir copiar o descargar el texto `.txt`; **Clear deck** pide confirmación. La selección se guarda en el almacenamiento local del navegador y permanece al ocultar el panel o recargar la página, siempre que el navegador permita ese almacenamiento.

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
