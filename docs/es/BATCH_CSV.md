# Referencia del CSV por lotes

La pantalla **Lotes** crea muchos certificados de servidor, de cliente y de usuario en una sola ejecución a partir de un archivo CSV. Esta página explica el formato del archivo, campo por campo, usando el archivo de ejemplo que viene con la aplicación: [`docs/batch_certificates_example.csv`](../batch_certificates_example.csv). **Guardar CSV de ejemplo...** en la pantalla Lotes escribe una copia; conviene editar esa copia en lugar de empezar de cero.

Los pasos dentro de la aplicación están en [Emitir certificados por lotes](USER_GUIDE.md#issuing-certificates-in-batch), en la guía de usuario. Esta es la traducción de la [referencia en inglés](../BATCH_CSV.md); los nombres de las columnas y los mensajes de error se mantienen en inglés porque son los que usan el archivo y la aplicación.

<a id="the-sample-file"></a>
## El archivo de ejemplo

```text
cert_name;Type;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size
Kepware_Server;server;AR;Buenos Aires;Coronel Suarez;MyCompany;kepware-server.local;URI:urn:kepware-server.local:Kepware.KEPServerEX.V6,DNS:kepware-server.local,IP:192.168.1.100;365;2048
Ignition_Server;server;AR;Buenos Aires;Coronel Suarez;MyCompany;ignition-gateway.local;URI:urn:ignition-gateway.local:ignition,DNS:ignition-gateway.local;730;4096
UaExpert_Client;client;AR;Buenos Aires;Coronel Suarez;MyCompany;uaexpert-client;URI:urn:engineering-pc:UnifiedAutomation:UaExpert,DNS:engineering-pc;365;2048
Ewon_Client;client;AR;Buenos Aires;Coronel Suarez;MyCompany;ewon-flexy;URI:urn:HMS:IOServer:Client:C0,IP:192.168.1.50;365;2048
```

Importado en un proyecto, este archivo crea dos certificados de servidor (un servidor Kepware KEPServerEX y un gateway Ignition) y dos certificados de cliente (UaExpert en una PC de ingeniería y un Ewon Flexy). Los tests importan exactamente este archivo en cada commit, así que siempre es válido.

<a id="file-rules"></a>
## Reglas del archivo

| Regla | Detalle |
|---|---|
| Separador | Punto y coma (`;`). Las comas separan las entradas dentro del campo `SAN`, por eso no pueden ser el separador de columnas. |
| Codificación | UTF-8. Se acepta la marca de orden de bytes (lo que escribe Excel con "CSV UTF-8"). |
| Encabezado | La primera línea debe tener los nombres de columna exactamente como se muestran, en cualquier orden. `Type` se puede omitir; todas las demás columnas son obligatorias. |
| Una fila por certificado | Las líneas vacías se ignoran. Se pueden usar comillas `"` pero no hacen falta. |
| Nombres únicos | Una fila que repite un `cert_name` anterior (sin distinguir mayúsculas) se rechaza, porque escribiría los mismos archivos. |
| Números de línea | Los mensajes de error cuentan el encabezado como línea 1, así que el primer certificado es la línea 2. |

<a id="fields"></a>
## Campos

| Columna | Obligatoria | Ejemplo (primera fila) | Significado y reglas |
|---|---|---|---|
| `cert_name` | Sí | `Kepware_Server` | Nombre de los archivos de salida: `Kepware_Server.pem` (o `.cer`, `.crt`, `.der`, según el formato de exportación) y `Kepware_Server_key.pem`. Letras, dígitos, `.`, `_` y `-` son seguros; los separadores de ruta (`/`, `\`) y `..` se rechazan. No aparece dentro del certificado. |
| `Type` | No | `server` | `server`, `client` o `user` (mayúsculas o minúsculas). Un certificado de servidor tiene los Extended Key Usages serverAuth y clientAuth; uno de cliente solo clientAuth. Un certificado de usuario identifica a una persona que inicia sesión en un servidor con él; no lleva ApplicationUri, su `CN` es el nombre de usuario y su `SAN` debe quedar vacío (ver [Emitir un certificado de usuario](USER_GUIDE.md#issuing-a-user-certificate)). Si la columna o el valor están vacíos, la fila usa el **Tipo por defecto** elegido en la pantalla Lotes. |
| `Country` | Sí | `AR` | Código de país ISO 3166 de dos letras, que va al sujeto como `C`. Se convierte a mayúsculas. |
| `State/Province` | Sí | `Buenos Aires` | Provincia o estado, que va al sujeto como `ST`. |
| `Locality` | Sí | `Coronel Suarez` | Ciudad o localidad, que va al sujeto como `L`. |
| `Organization` | Sí | `MyCompany` | Nombre de la empresa o planta, que va al sujeto como `O`. Conviene usar el mismo valor que en la CA para identificar fácilmente los certificados. |
| `CN` | Sí | `kepware-server.local` | Common Name, que va al sujeto como `CN`. La mayoría de los productos lo muestran como nombre del certificado. Usar el nombre de host del equipo, o el nombre de la aplicación para los clientes. |
| `SAN` | Sí (vacío en filas `user`) | `URI:urn:kepware-server.local:Kepware.KEPServerEX.V6,DNS:kepware-server.local,IP:192.168.1.100` | Subject Alternative Names, separados por comas. Ver [El campo SAN](#the-san-field). |
| `Validity days` | Sí | `365` | Cantidad de días de validez, un número entero mayor que 0. No puede pasar la fecha de vencimiento de la CA; esas filas fallan al generarse. |
| `key size` | Sí | `2048` | La clave del certificado: un tamaño RSA en bits (`2048`, `3072` o `4096`), o una curva ECC (`nistP256`, `nistP384`, `brainpoolP256r1`, `brainpoolP384r1`; también se aceptan `ECC nistP256` y `RSA 2048`, y las curvas pueden ir en mayúsculas o minúsculas). Las claves RSA más largas tardan más en generarse y algunos equipos antiguos no las aceptan. Usar el tipo de clave de la CA del proyecto: una fila ECC con una CA RSA, o al revés, se crea con un aviso en el registro de actividad porque la mayoría de los productos la rechaza. Ver [Elegir el tipo de clave](USER_GUIDE.md#choosing-a-key-type). |

<a id="the-san-field"></a>
## El campo SAN

El campo SAN identifica a la aplicación y a los equipos donde corre. Cada entrada empieza con un prefijo:

| Prefijo | Cuántos | Ejemplo | Para qué |
|---|---|---|---|
| `URI:` | Exactamente uno | `URI:urn:kepware-server.local:Kepware.KEPServerEX.V6` | El **ApplicationUri** OPC UA. Debe coincidir, carácter por carácter, con el ApplicationUri configurado en el producto; si no, el producto rechaza el certificado. |
| `DNS:` | Cero o más | `DNS:kepware-server.local` | Nombres de host que usan los clientes para llegar a un servidor. El cliente verifica que el host de la URL del endpoint esté en esta lista. |
| `IP:` | Cero o más | `IP:192.168.1.100` | Direcciones IPv4 o IPv6 que usan los clientes para llegar a un servidor. |

Las entradas sin un prefijo conocido, las IP mal escritas, y la falta de una entrada `URI:` o una segunda se informan como errores.

Cómo lo usan las filas del ejemplo:

| Fila | ApplicationUri | Por qué las demás entradas |
|---|---|---|
| `Kepware_Server` | `urn:kepware-server.local:Kepware.KEPServerEX.V6` (un ejemplo al estilo de KEPServerEX; copiar el valor real del servidor) | Los clientes se conectan por nombre o por IP, así que van los dos. |
| `Ignition_Server` | `urn:ignition-gateway.local:ignition` | Los clientes se conectan solo por nombre. Esta fila también muestra una clave de 4096 bits y una validez de dos años. |
| `UaExpert_Client` | `urn:engineering-pc:UnifiedAutomation:UaExpert` (el patrón de UaExpert, con el nombre de la PC; verificarlo en UaExpert) | Un cliente no necesita nombres de host, pero incluir la PC ayuda a identificarlo. |
| `Ewon_Client` | `urn:HMS:IOServer:Client:C0`: el valor fijo que exige el cliente OPC UA del Ewon Flexy (un Ewon usado como servidor necesita `urn:localhost:ewon:ewontags`) | La IP fija del equipo lo identifica. El Flexy funciona mejor con claves de 2048 bits. |

Verificar el ApplicationUri en cada producto antes de generar. [Instalar certificados en productos OPC UA](USER_GUIDE.md#installing-certificates-in-opc-ua-products) explica dónde encontrarlo en Ewon Flexy, KEPServerEX, Ignition y UaExpert.

<a id="where-the-files-go"></a>
## Dónde quedan los archivos

- Las filas cuyo tipo es el **Tipo por defecto** se escriben en la **Carpeta de salida** elegida en la pantalla Lotes.
- Las filas del otro tipo se escriben en la carpeta del proyecto para ese tipo: `certs\server` o `certs\client`.
- Cada fila escribe `<cert_name><extensión>` y `<cert_name>_key.pem`. El formato (PEM o DER) y la extensión salen de **Preferencias**.
- Un lote nunca sobrescribe archivos. Si los archivos de `<cert_name>` ya existen en la carpeta de destino, esa fila falla y las demás siguen.
- Cada certificado creado se agrega al registro de certificados del proyecto.

<a id="validation-and-errors"></a>
## Validación y errores

Todas las filas se revisan al importar el archivo. Las filas válidas aparecen en la vista previa; las inválidas se listan en un aviso y se saltean. Mensajes típicos:

| Mensaje | Solución |
|---|---|
| `The CSV header is missing column(s): ...` | Se rechaza el archivo completo. Copiar la línea de encabezado del archivo de ejemplo y verificar que el separador sea `;`. |
| `Missing required field: Locality` | Completar la columna; solo `Type` puede quedar vacía. |
| `Type must be 'server', 'client', or 'user' (or empty)` | Usar una de las tres palabras. |
| `User certificates have no SAN: leave SAN empty` | Vaciar el `SAN` de la fila de usuario. |
| `Country must be a two-letter code` | Usar `AR`, `ES`, `DE`, etc. |
| `key size must be 2048, 3072, or 4096 (RSA) or an ECC curve: ...` | Usar uno de los valores de la lista. |
| `Validity days must be greater than 0` | Usar un número entero de días. |
| `SAN must contain exactly one URI: entry...` | Agregar el ApplicationUri del producto con el prefijo `URI:`, o quitar el que sobra. Solo lo necesitan las filas de servidor y de cliente. |
| `Duplicate cert_name (already used in row N)` | Dar a cada fila un nombre distinto. Los nombres se comparan sin distinguir mayúsculas, porque en Windows los nombres de archivo no las distinguen. |

<a id="editing-the-file-in-excel"></a>
## Editar el archivo en Excel

1. Abrir Excel con un libro en blanco y usar **Datos → Desde el texto/CSV**. Elegir el archivo, poner el delimitador en **Punto y coma** y cargarlo. Abrir el archivo con doble clic lo separa bien solo si el separador de listas del sistema es `;` (lo habitual en la configuración regional en español y en muchas europeas).
2. Dar formato de número a las columnas `Validity days` y `key size`, y de texto a las demás, para que Excel no cambie direcciones IP ni códigos.
3. Guardar con **Archivo → Guardar como → CSV UTF-8 (delimitado por comas)** solo si el separador de listas es `;`; si no, exportar desde un editor de texto o desde LibreOffice Calc, donde se elige el delimitador al guardar.
4. Abrir el archivo guardado en un editor de texto y verificar que el encabezado y los separadores coincidan con el ejemplo.
