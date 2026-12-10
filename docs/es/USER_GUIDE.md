# Guía de usuario

Cómo usar OPC UA Certificate Manager para crear la Autoridad Certificante (CA) de un proyecto y emitir, exportar y revocar certificados de servidores y clientes OPC UA. Para la instalación, ver el [README](../../README.md). Para archivos de lote, ver la [referencia del CSV por lotes](BATCH_CSV.md).

Esta es la traducción al español de la [guía en inglés](../USER_GUIDE.md). La interfaz todavía muestra la mayoría de los botones en inglés, por eso esta guía los nombra con su texto en inglés, en **negrita**.

<a id="contents"></a>
## Contenido

1. [Conceptos](#concepts)
2. [Iniciar la aplicación](#starting-the-application)
3. [Obtener ayuda](#getting-help)
4. [Crear un proyecto y su CA](#creating-a-project-and-its-ca)
5. [La ventana principal](#the-main-window)
6. [Emitir un certificado de servidor o de cliente](#issuing-a-server-or-client-certificate)
7. [Emitir certificados por lotes](#issuing-certificates-in-batch)
8. [Registro de certificados y revocación](#certificate-log-and-revocation)
9. [Menús y configuración](#menus-and-settings)
10. [Instalar certificados en productos OPC UA](#installing-certificates-in-opc-ua-products)
11. [Archivos que escribe la aplicación](#files-the-application-writes)
12. [Solución de problemas](#troubleshooting)
13. [Recomendaciones de seguridad](#security-recommendations)

<a id="concepts"></a>
## Conceptos

| Término | Significado |
|---|---|
| Proyecto | Una carpeta con una CA, los certificados que emitió, la configuración del proyecto y el registro de certificados. |
| CA (Autoridad Certificante) | El certificado raíz autofirmado del proyecto. Firma todos los certificados del proyecto. Se crea una sola vez y no se puede reemplazar. |
| Certificado de servidor | Identifica a un servidor OPC UA. También sirve cuando ese servidor se conecta a otros servidores (Extended Key Usage serverAuth y clientAuth). |
| Certificado de cliente | Identifica a un cliente OPC UA, como un HMI, un SCADA o UaExpert (Extended Key Usage clientAuth). |
| ApplicationUri | El URI único de una aplicación OPC UA, por ejemplo `urn:kepware-server.local:Kepware.KEPServerEX.V6`. Debe ser idéntico en el certificado y en la configuración de la aplicación. |
| SAN (Subject Alternative Name) | Las identidades de un certificado: exactamente un ApplicationUri (`URI:`), más nombres de host (`DNS:`) y direcciones IP (`IP:`). |
| CRL (lista de revocación) | Un archivo firmado por la CA con los certificados revocados. Las aplicaciones que confían en la CA lo leen para rechazar certificados revocados. |
| PEM / DER | Dos codificaciones del mismo certificado. PEM es texto que empieza con `-----BEGIN CERTIFICATE-----`; DER es binario. |
| PFX / PKCS#12 | Un archivo protegido con contraseña que contiene un certificado, su clave privada y el certificado de la CA. Común en Windows. |

<a id="starting-the-application"></a>
## Iniciar la aplicación

Desde la carpeta del repositorio, ejecutar `python -m opcuacertmanager`. La pantalla de inicio ofrece:

- **Create New Project**: pide un nombre y una carpeta, crea el proyecto y después pide crear la CA.
- **Open Existing Project**: abre una carpeta que contiene un proyecto.
- **User Manual (F1)**: abre este manual dentro de la aplicación.
- **Recent Projects**: los últimos 10 proyectos abiertos, cada uno con un botón **Open**. Los proyectos que ya no existen se quitan de la lista. **Refresh** vuelve a cargar la lista.

<a id="getting-help"></a>
## Obtener ayuda

Este manual está incluido en la aplicación. Se abre con **F1**, con **Help → User Manual** o con **User Manual (F1)** en la pantalla de inicio. En la ventana principal, F1 abre el tema de la pestaña en la que estás.

| Parte de la ventana de ayuda | Uso |
|---|---|
| Contenido (izquierda) | Los temas de la guía de usuario y de la [referencia del CSV por lotes](BATCH_CSV.md). Un clic en un tema o en uno de sus subtemas lo abre. |
| Buscar | Escribir una o más palabras, por ejemplo `pfx contraseña`. La lista muestra solo los temas que contienen todas las palabras, con el mejor resultado primero, y las palabras quedan resaltadas. **Limpiar** (o borrar el texto) vuelve a mostrar todos los temas. Ctrl+F lleva al cuadro de búsqueda. |
| Enlaces | El texto subrayado abre otro tema. Los enlaces a sitios web se abren en el navegador. |
| Atrás y Adelante | Vuelven a los temas abiertos antes (también Alt+Izquierda y Alt+Derecha). |
| Esc | Cierra la ventana de ayuda. |

El manual se muestra en el idioma elegido en **Options → Settings**: inglés o español (`docs/es/`). Los demás idiomas muestran el manual en inglés.

El botón **CSV Format Help** de la pestaña Batch Certificates abre directamente la referencia del archivo de lote.

<a id="creating-a-project-and-its-ca"></a>
## Crear un proyecto y su CA

1. Hacer clic en **Create New Project**, escribir el **Project Name** (sin `\ / : * ? " < > |`) y elegir la **Parent Folder**. La carpeta del proyecto es `<carpeta padre>\<nombre del proyecto>`.
2. Se abre el diálogo de la CA:

| Campo | Obligatorio | Notas |
|---|---|---|
| Common Name (CN) | Sí | Un nombre descriptivo, por ejemplo `Planta 1 OPC UA CA`. |
| Organization | Sí | El nombre de tu empresa. |
| Country | Sí | Código de dos letras, por ejemplo `AR` o `ES`. |
| State/Province, Locality | No | Si quedan vacíos, no se incluyen en el certificado. |
| Validity (days) | No | 3650 por defecto (10 años). Todos los certificados deben vencer antes que la CA. |
| Key Size | No | 2048 o 4096 bits. |
| Protect the CA private key with a password | Recomendado (activado por defecto) | Después de **Create CA** se elige una contraseña de al menos 8 caracteres. La aplicación la pide una vez por sesión, la primera vez que firma. No se puede recuperar. |

3. Hacer clic en **Create CA**. El certificado de la CA, su clave y una lista de revocación vacía se escriben en `certs\ca`, y se abre la ventana principal.

Si se cancela el diálogo de la CA, el proyecto se crea igual, pero sin CA. Al abrirlo más tarde, las pestañas Server, Client y Batch quedan deshabilitadas hasta crear la CA en la pestaña **CA Certificate**.

<a id="the-main-window"></a>
## La ventana principal

La ventana tiene cinco pestañas y, abajo, el panel **Activity Log**, que muestra lo que pasó en esta sesión. **Clear Log** vacía el panel; no cambia el registro de certificados del proyecto.

| Pestaña | Para qué sirve |
|---|---|
| CA Certificate | Datos de la CA y estado de la CRL; el formulario de la CA cuando el proyecto no tiene CA. |
| Server Certificate | Emitir un certificado de servidor. |
| Client Certificate | Emitir un certificado de cliente. |
| Batch Certificates | Emitir muchos certificados desde un archivo CSV. |
| Certificate Log | Todos los certificados emitidos o revocados en el proyecto. |

<a id="ca-certificate-tab"></a>
### Pestaña CA Certificate

Si el proyecto todavía no tiene CA, la pestaña muestra los mismos campos que el diálogo de la CA (ver [Crear un proyecto y su CA](#creating-a-project-and-its-ca)) y un botón **Create CA Certificate**. Una vez creada la CA, el formulario ya no se puede usar.

Con una CA, la pestaña muestra su sujeto, las fechas de validez, el tamaño de clave, si la clave está protegida con contraseña, la lista de revocación con la cantidad de certificados revocados y la carpeta de la CA.

- **Open CA Folder** abre la carpeta en el explorador de archivos.
- **Re-sign CRL** vuelve a firmar la lista de revocación con las mismas entradas. Los proyectos creados con la versión 0.2.x muestran **Create CRL**, que publica su primera lista.

<a id="issuing-a-server-or-client-certificate"></a>
## Emitir un certificado de servidor o de cliente

Las pestañas Server Certificate y Client Certificate tienen el mismo formulario.

| Campo | Obligatorio | Qué escribir |
|---|---|---|
| Folder | Sí | Dónde se escriben los archivos. **Browse...** la cambia; la elección se guarda en el proyecto. |
| Country (2 letras), State / Province, Locality, Organization | Country y Organization | Se completan con los valores del proyecto. |
| Common Name (CN) | Sí | Normalmente el nombre de host del equipo, por ejemplo `kepware-server.local`. También es el nombre del archivo. |
| ApplicationUri (required) | Sí | Copiarlo de la configuración OPC UA del producto. **Suggest from CN** escribe `urn:<CN>:opcua` como punto de partida. |
| Host names and IPs | Recomendado | Uno por línea: `DNS:kepware-server.local`, `IP:192.168.1.100`. Incluir todos los nombres y direcciones que los clientes usan en la URL del endpoint (`opc.tcp://<aquí>:4840`). |
| Validity (days) | Sí | Debe terminar antes de que venza la CA. Uno o dos años es lo habitual. |
| Key size | Sí | 2048 (el más compatible) o 4096. |
| Export format, file extension | Sí | PEM o DER, y `.pem`, `.cer`, `.crt` o `.der`. La extensión no cambia la codificación; revisar qué espera el producto. |
| Protect the private key with a password | No | La contraseña se elige después de hacer clic en Create. Algunos productos no leen claves cifradas; para ellos usar un `.pfx`. |
| Also create a .pfx file | No | Escribe `<nombre>.pfx` con el certificado, la clave y el certificado de la CA. Usa la contraseña de la clave si se eligió una; si no, se elige una contraseña para el PFX. |

Hacer clic en **Create Server Certificate** o **Create Client Certificate**. Si la clave de la CA está protegida, la primera vez se pide su contraseña.

El nombre del archivo sale del Common Name: los espacios pasan a guiones bajos y se quitan los caracteres que no sean letras, dígitos, `.`, `_` y `-`. Para el CN `kepware-server.local` los archivos son `kepware-server.local.pem` y `kepware-server.local_key.pem`. Si ya existen, la aplicación pregunta antes de reemplazarlos.

Después de escribirlos, la aplicación vuelve a leer los archivos y verifica la firma, el par de claves y las fechas de validez; si hay problemas, aparece una advertencia. **Open Folder** abre la carpeta de salida.

<a id="issuing-certificates-in-batch"></a>
## Emitir certificados por lotes

El modo por lotes crea muchos certificados de servidor y de cliente en una sola ejecución a partir de un archivo CSV, todos firmados por la CA del proyecto. Sirve para poner en marcha una planta o una flota de equipos, o para tener la definición de todos los certificados en un archivo que se puede revisar y guardar con control de versiones.

<a id="before-you-start"></a>
### Antes de empezar

- El proyecto debe tener una CA. Si la clave de la CA está protegida con contraseña, tenerla a mano.
- Preparar el archivo CSV. Conviene partir del ejemplo [`batch_certificates_example.csv`](../batch_certificates_example.csv), que crea dos servidores y dos clientes. Cada columna se explica en la [referencia del CSV por lotes](BATCH_CSV.md); el botón **CSV Format Help** de la pestaña la abre.
- Revisar el formato de exportación en **Options → Settings**. Un lote escribe todos los certificados en ese formato (PEM `.pem` o DER `.cer`).
- Obtener el ApplicationUri de cada aplicación desde su configuración. Un ApplicationUri incorrecto es la causa más común de que un producto rechace un certificado.

<a id="step-by-step"></a>
### Paso a paso

1. Abrir la pestaña **Batch Certificates**.
2. Elegir el **Default Type** (`server` o `client`). Se aplica a las filas con la columna `Type` vacía, y a todas las filas de un archivo sin columna `Type`.
3. Revisar la **Output Folder** (**Browse...** la cambia). Las filas del tipo por defecto se escriben ahí. Las filas del otro tipo se escriben en la carpeta del proyecto para ese tipo (`certs\server` o `certs\client`), así un mismo archivo puede mezclar servidores y clientes.
4. Hacer clic en **Browse CSV...** y elegir el archivo, o escribir su ruta.
5. Hacer clic en **Import CSV**. Se validan todas las filas antes de crear nada:
   - las filas válidas aparecen en **Certificate List Preview** con su nombre, tipo, CN, validez en días, tamaño de clave y estado `Valid`;
   - las filas inválidas se listan en el aviso **Invalid CSV Rows** con su número de línea (el encabezado es la línea 1) y todos los problemas encontrados, y quedan fuera de la ejecución;
   - si el encabezado está mal, se rechaza el archivo completo y no se lista nada.
6. Corregir el archivo e importarlo de nuevo hasta que la vista previa muestre todas las filas esperadas. Importar otra vez reemplaza la vista previa.
7. Hacer clic en **Start Batch Generation**. Si la clave de la CA está protegida, escribir su contraseña (se recuerda hasta cerrar la ventana). La barra de progreso y la línea de estado muestran cada certificado a medida que se crea. La ventana se puede seguir usando mientras corre el lote.
8. Al terminar, la línea de estado muestra `Completed: N success(es), M failure(s)` y el mensaje **Batch Completed** lista cada fila fallida con su motivo. Las filas fallidas también se escriben en el Activity Log.
9. Revisar el resultado en la pestaña **Certificate Log**: cada certificado creado tiene una fila `created` con la ruta de su archivo.

<a id="what-each-row-creates"></a>
### Qué crea cada fila

Para una fila con `cert_name` `Ewon_Client`:

| Archivo | Contenido |
|---|---|
| `Ewon_Client.pem` (o `.cer`) | El certificado, en el formato de exportación de Settings. |
| `Ewon_Client_key.pem` | La clave privada, PEM, **sin** contraseña. |

El certificado tiene el mismo perfil que uno emitido desde las pestañas Server o Client: el sujeto de la fila, el SAN con el ApplicationUri, nombres de host y direcciones IP, y los usos de clave de servidor o de cliente.

<a id="differences-from-issuing-one-certificate"></a>
### Diferencias con emitir un solo certificado

| Función | Pestañas Server y Client | Lote |
|---|---|---|
| Archivos existentes | Pregunta antes de reemplazarlos | Nunca se reemplazan: la fila falla con "Output file already exists" |
| Contraseña de la clave privada | Opcional | No disponible: las claves se escriben sin contraseña |
| Archivo PFX | Opcional | No disponible |
| Formato y extensión | Se eligen en el formulario | Los de Settings (PEM `.pem` o DER `.cer`) |
| Nombre del archivo | El Common Name | `cert_name` |

Para proteger la clave de un certificado del lote, o para obtener su PFX, emitirlo de nuevo desde la pestaña Server o Client con los mismos valores; la pestaña pregunta antes de reemplazar los archivos.

<a id="running-a-batch-again"></a>
### Ejecutar un lote de nuevo

Un lote nunca sobrescribe archivos, así que el mismo archivo se puede ejecutar otra vez sin riesgo:

- las filas cuyos archivos ya existen fallan con "Output file already exists" y los archivos no se tocan;
- las filas cuyos archivos faltan se crean.

Para agregar equipos más adelante, agregar filas al archivo y ejecutarlo de nuevo (las filas existentes aparecen como fallidas y se pueden ignorar), o usar un archivo aparte solo con las filas nuevas. Para reemplazar un certificado, primero borrar o mover sus dos archivos, o emitirlo desde la pestaña Server o Client.

<a id="common-problems"></a>
### Problemas comunes

| Problema | Solución |
|---|---|
| "The CSV header is missing column(s)" | Copiar la línea de encabezado del archivo de ejemplo y verificar que el separador sea `;`. Ver [Reglas del archivo](BATCH_CSV.md#file-rules). |
| Falta una fila en la vista previa | Es inválida: leer el mensaje **Invalid CSV Rows**. El número de línea cuenta el encabezado como línea 1. |
| "SAN must contain exactly one URI: entry" | Agregar el ApplicationUri con el prefijo `URI:`, o quitar el segundo. Ver [El campo SAN](BATCH_CSV.md#the-san-field). |
| "The certificate would outlive the CA" | Bajar `Validity days` para que el certificado venza antes que la CA. |
| Excel modificó el archivo | Ver [Editar el archivo en Excel](BATCH_CSV.md#editing-the-file-in-excel). |

<a id="certificate-log-and-revocation"></a>
## Registro de certificados y revocación

La aplicación lleva dos registros:

| Registro | Dónde | Contenido | Se conserva |
|---|---|---|---|
| Activity Log | Panel inferior de la ventana principal | Mensajes de esta sesión: proyecto cargado, certificados creados, advertencias y errores (incluidas las filas de lote fallidas). | Hasta cerrar la ventana o hacer clic en **Clear Log**. |
| Certificate Log | Pestaña **Certificate Log**, archivo `certificate_log.csv` en la carpeta del proyecto | Una fila por cada certificado creado o revocado en el proyecto. | Siempre. Es el historial del proyecto. |

<a id="the-certificate-log-tab"></a>
### La pestaña Certificate Log

La lista muestra el historial del más antiguo al más nuevo. **Help → View Logs** también abre esta pestaña.

| Columna | Contenido |
|---|---|
| Timestamp | Fecha y hora del evento, en UTC. |
| Certificate Name | El nombre del archivo sin extensión: el CN para certificados individuales, `cert_name` para filas de lote, `ca_cert` para la CA. |
| Type | `ca`, `server` o `client`. |
| Status | `created` o `revoked` (los proyectos antiguos pueden tener también `deleted`). |
| Expiration Date | El último día de validez del certificado. |
| Subject | El sujeto del certificado, por ejemplo `CN=ewon-flexy, O=MyCompany, C=AR`. |
| File | La ruta completa del archivo del certificado. |

El registro solo crece: cada evento agrega una fila y nunca cambia las anteriores. Si se emite otra vez un certificado con el mismo nombre, se agrega una segunda fila `created`; la fila más nueva describe los archivos en disco. Después de una revocación, el certificado tiene una fila `created` y una fila `revoked` posterior. Las operaciones fallidas y las filas de lote fallidas no se escriben en este registro; aparecen en el Activity Log.

| Botón | Acción |
|---|---|
| Refresh | Vuelve a cargar la lista desde el archivo (por ejemplo, después de un lote). |
| Export to CSV... | Guarda una copia completa del registro en un CSV elegido, por ejemplo para una auditoría o un informe de mantenimiento. |
| Revoke Selected... | Revoca el certificado de la fila seleccionada (ver abajo). |
| Open Folder | Abre la carpeta que contiene el certificado seleccionado. |

<a id="revoking-a-certificate"></a>
### Revocar un certificado

Revocar un certificado cuando su clave privada pudo quedar expuesta (se perdió un equipo, se envió una clave por correo) o cuando un equipo se da de baja y ya no debe conectarse.

1. En la pestaña **Certificate Log**, seleccionar la fila `created` del certificado.
2. Hacer clic en **Revoke Selected...** y confirmar. La revocación no se puede deshacer.
3. Escribir la contraseña de la CA si se pide.
4. La aplicación agrega el número de serie del certificado a la lista de revocación, aumenta el número de CRL, vuelve a firmar la lista, escribe `ca_crl.pem` y `ca_crl.crl` en la carpeta de la CA y agrega una fila `revoked` al registro. La pestaña CA muestra la nueva cantidad de certificados revocados.
5. Copiar el nuevo `ca_crl.pem` o `ca_crl.crl` a la carpeta de CRL de **todas** las aplicaciones que confían en la CA. Mientras una aplicación no tenga la lista nueva, sigue aceptando el certificado revocado.
6. Emitir un certificado nuevo para el equipo si sigue en servicio.

La CA no se puede revocar a sí misma; para reemplazar una CA, crear un proyecto nuevo y emitir certificados nuevos. Para revocar hace falta el archivo del certificado: si se movió o se borró, la aplicación muestra "File Not Found".

<a id="the-log-file"></a>
### El archivo de registro

`certificate_log.csv`, en la carpeta del proyecto, es un archivo separado por comas con las columnas `timestamp, certificate_name, certificate_type, file_path, expires_at, subject, issuer, status`. Los proyectos creados con la versión 0.3.x o anterior tenían nombres de archivo y de columna en español (`config_proyecto.json`, `registro_certificados.csv`); se renombran solos la primera vez que se abre el proyecto, sin cambiar ninguna fila. Se puede abrir, o abrir la copia exportada, en Excel o cualquier planilla. No editarlo a mano con la aplicación abierta; para dejar constancia de un cambio, hacerlo con la aplicación.

<a id="menus-and-settings"></a>
## Menús y configuración

| Menú | Opción | Atajo | Acción |
|---|---|---|---|
| Files | New Project | Ctrl+N | Volver a la pantalla de inicio. |
| Files | Open Project... | Ctrl+O | Abrir otra carpeta de proyecto. |
| Files | Recent Projects | | Abrir uno de los últimos 10 proyectos. |
| Files | Exit | Alt+F4 | Cerrar la aplicación. |
| Options | Settings... | | Tema, idioma y formato de exportación por defecto. |
| Help | User Manual | F1 | Abrir este manual en la ventana de ayuda, en el tema de la pestaña actual. |
| Help | View Logs | | Ir a la pestaña Certificate Log. |
| Help | About... | | Versión y licencia. |

**Settings** se guarda en `config.json` en la carpeta de datos del usuario (`%APPDATA%\OPCUACertManager` en Windows).

| Opción | Valores | Notas |
|---|---|---|
| Tema | Igual que Windows, Modo Claro, Modo Oscuro | Por defecto: igual que Windows. Se aplica al guardar. |
| Idioma | English, Español | En el primer inicio sigue al sistema operativo. Se aplica al reiniciar. |
| Formato predeterminado | PEM (`.pem`), DER (`.cer`) | Lo usa la generación por lotes y es el valor por defecto de los formularios. |

<a id="installing-certificates-in-opc-ua-products"></a>
## Instalar certificados en productos OPC UA

Los pasos son los mismos en todos los productos; solo cambian los nombres de los menús y los formatos de archivo. Las rutas de menú de abajo salen de la documentación de cada producto y pueden variar entre versiones: ante la duda, seguir el manual del producto.

<a id="general-procedure"></a>
### Procedimiento general

Para cada aplicación OPC UA (servidor o cliente):

1. **Buscar su ApplicationUri** en la configuración OPC UA del producto, y los nombres de host y direcciones IP que se usan en las URL de endpoint (`opc.tcp://<host>:<puerto>`).
2. **Emitir su certificado** en la pestaña Server o Client (o en un lote) con ese ApplicationUri, y elegir el formato que espera el producto (ver la tabla de abajo).
3. **Instalar el certificado de instancia de la aplicación**: el certificado y su clave privada (`<nombre>.pem` + `<nombre>_key.pem`, o `<nombre>.pfx`), normalmente en el almacén "own" del producto. El producto puede necesitar un reinicio para usarlo.
4. **Confiar en la CA**: agregar `ca_cert.pem` (o una copia DER) a los certificados de confianza o emisores de confianza del producto, para que acepte todos los certificados firmados por tu CA.
5. **Instalar la CRL**: agregar `ca_crl.pem` o `ca_crl.crl` a la carpeta de CRL del producto. Muchas pilas OPC UA rechazan certificados firmados por una CA si falta la CRL del emisor ("revocation status unknown").
6. **Conectar** con modo de seguridad Sign o SignAndEncrypt y política Basic256Sha256 (o más nueva). Si el otro extremo sigue rechazando la conexión, mirar su lista de certificados rechazados: el certificado que aparece ahí muestra lo que recibió.
7. Después de cada revocación, volver a copiar la nueva CRL a todas las aplicaciones.

Almacenes típicos de los productos (carpetas PKI):

| Almacén | Contiene | Nombres de carpeta típicos |
|---|---|---|
| Own | El certificado y la clave privada de la aplicación | `own/certs`, `own/private` |
| Trusted | Pares y CA de confianza, y sus CRL | `trusted/certs`, `trusted/crl` |
| Issuers | Certificados de CA usados solo para armar cadenas, y sus CRL | `issuers/certs`, `issuers/crl` |
| Rejected | Certificados rechazados; mover uno a Trusted para aceptarlo | `rejected` |

Formatos de archivo: las pilas OPC UA suelen guardar los certificados en DER (`.der`) y las claves en PEM. Para ellas elegir DER con extensión `.der`; PEM para los productos que piden PEM; y `.pfx` para productos de Windows que importan PKCS#12. La extensión no cambia el contenido, así que conviene nombrar el archivo como lo espera el producto. Para tener la CA en DER, abrir `ca_cert.pem` en Windows (doble clic → **Detalles** → **Copiar en archivo...** → DER) o usar `openssl x509 -in ca_cert.pem -outform DER -out ca_cert.der`.

<a id="ewon-flexy-hms"></a>
### Ewon Flexy (HMS)

El Ewon Flexy tiene un servidor OPC UA (firmware 11.2 o posterior) y un cliente OPC UA en su IO server (Tags → IO Servers → OPCUA). El manejo de certificados necesita firmware 13.1s0 o posterior. Cada lado tiene su propia PKI en la carpeta `/usr` del equipo, con las subcarpetas `own`, `trusted`, `rejected` y `auth`; el lado cliente usa `/usr/pki_cli`. Los archivos se manejan desde la interfaz web (el botón "+" de la lista de certificados, clic derecho para confiar), por FTP, o desde una tarjeta SD o un pendrive. El Flexy soporta las políticas None, Basic256 y Basic256Sha256; usar Basic256Sha256 con Sign and encrypt, y claves de 2048 bits.

El Flexy verifica el ApplicationUri, y sus valores son fijos:

| Rol del Flexy | Tipo de certificado | ApplicationUri a usar |
|---|---|---|
| Servidor OPC UA (un SCADA o HMI lee el Flexy) | Server | `urn:localhost:ewon:ewontags` |
| Cliente OPC UA (un tópico del IO server lee un PLC o servidor) | Client | `urn:HMS:IOServer:Client:C0` |

Un valor incorrecto hace fallar la conexión con `BadCertificateUriInvalid` en el registro de eventos del Flexy. Agregar la dirección IP del Flexy (`IP:`) al certificado cuando los clientes se conectan por dirección.

Pasos con el Flexy como servidor OPC UA:

1. Emitir un certificado **server** con ApplicationUri `urn:localhost:ewon:ewontags`, la dirección IP y el nombre de host del Flexy y una clave de 2048 bits; elegir DER `.der` y no proteger la clave con contraseña.
2. Subir el certificado y la clave al almacén `own` del servidor (interfaz web o FTP), reemplazando los autofirmados, y reiniciar el Flexy.
3. Subir `ca_cert` y la CRL al almacén `trusted`, para que el Flexy acepte clientes con certificados emitidos por tu CA.
4. En cada cliente, confiar en tu CA (paso 4 del procedimiento general) y conectar con Basic256Sha256 – Sign & Encrypt.

Pasos con el Flexy como cliente OPC UA: emitir un certificado **client** con ApplicationUri `urn:HMS:IOServer:Client:C0`, subirlo junto con su clave a `own` en `/usr/pki_cli`, confiar ahí en `ca_cert`, y confiar en tu CA en el servidor al que se conecta el Flexy.

Fuentes de HMS: notas de aplicación AUG-0064 (servidor OPC UA) y AUG-0074 (cliente OPC UA), y el artículo de la base de conocimiento "What happens when an OPCUA Certificate expires?".

<a id="kepware-kepserverex"></a>
### Kepware KEPServerEX

KEPServerEX maneja sus certificados OPC UA en el **OPC UA Configuration Manager** (clic derecho en el ícono de Administration en el área de notificación de Windows). En la pestaña **Instance Certificates** se puede importar un certificado de instancia del servidor; en **Trusted Clients** se agregan los certificados (o tu CA) que pueden conectarse; **Trusted Servers** es para el driver cliente OPC UA. Copiar el ApplicationUri de la información del endpoint que se muestra ahí, y elegir el formato que pide el diálogo de importación (certificado DER y clave PEM, o un `.pfx`). Reiniciar el runtime después de cambiar el certificado de instancia.

<a id="ignition-inductive-automation"></a>
### Ignition (Inductive Automation)

En la página web del Gateway abrir **Config → OPC UA → Security**. La pestaña **Server** maneja los certificados en los que confía el servidor OPC UA de Ignition, y la pestaña **Client** los servidores en los que confían las conexiones cliente OPC UA de Ignition; los certificados no confiables aparecen en **Quarantined Certificates**, donde se pueden aceptar. Subir ahí `ca_cert` para confiar en todos los certificados emitidos por tu CA. Cambiar el certificado propio del servidor de Ignition requiere reiniciar el módulo OPC UA; revisar la documentación de tu versión de Ignition para importar un certificado de servidor firmado por una CA.

<a id="uaexpert-unified-automation"></a>
### UaExpert (Unified Automation)

UaExpert es un cliente. Abrir **Settings → Manage Certificates** para ver su certificado y la carpeta de su PKI (**Open Certificate Location**). Emitir un certificado **client** con el ApplicationUri que UaExpert muestra para su propio certificado (incluye el nombre de la PC). Poner el certificado (DER) en `own/certs` y la clave (PEM, sin contraseña) en `own/private`, con los nombres de archivo del certificado existente de UaExpert, y reiniciar UaExpert. Poner `ca_cert` (DER) en `trusted/certs` y la CRL en `trusted/crl` para que UaExpert acepte servidores que usan tus certificados.

<a id="files-the-application-writes"></a>
## Archivos que escribe la aplicación

```text
<proyecto>\
├── project_config.json         configuración del proyecto: carpetas y valores por defecto del sujeto
├── certificate_log.csv         registro de certificados (solo crece)
└── certs\
    ├── ca\        ca_cert.pem, ca_key.pem, ca_crl.pem, ca_crl.crl
    ├── server\    <nombre>.pem|.cer|.crt|.der, <nombre>_key.pem, <nombre>.pfx (opcional)
    └── client\    <nombre>.pem|.cer|.crt|.der, <nombre>_key.pem, <nombre>.pfx (opcional)

%APPDATA%\OPCUACertManager\     (Linux: ~/.config/opcuacertmanager)
├── config.json                 configuración
└── recent_projects.json        proyectos recientes
```

<a id="troubleshooting"></a>
## Solución de problemas

| Mensaje o problema | Causa y solución |
|---|---|
| Las pestañas Server, Client y Batch están deshabilitadas | El proyecto no tiene CA. Crearla en la pestaña CA Certificate. |
| "A CA already exists ... immutable" | La carpeta de la CA ya tiene una CA. Crear un proyecto nuevo para otra CA. |
| "Country must be a two-letter code" | Usar un código de dos letras, como `AR`. |
| "exactly one URI: SAN entry" | Escribir el ApplicationUri una sola vez. No agregar otro `URI:` en el cuadro de nombres de host ni en el CSV. |
| "is not a valid ApplicationUri" | Usar un URI con esquema, por ejemplo `urn:host:empresa:producto`. |
| "is not a valid IP address" | Corregir la entrada `IP:`. |
| "The certificate would outlive the CA" | Reducir la validez para que el certificado venza antes que la CA. |
| "protected by a password" / "wrong password" | Escribir la contraseña de la CA o de la clave. No se puede recuperar; sin ella, crear un proyecto nuevo. |
| Al importar el CSV: "The CSV header is missing column(s)" | Copiar la línea de encabezado del archivo de ejemplo. El separador debe ser `;`. |
| Una fila del lote falla con "Output file already exists" | Los archivos los creó una ejecución anterior y no se tocaron. Ignorar la fila, o mover antes los archivos para crearlos de nuevo. Ver [Ejecutar un lote de nuevo](#running-a-batch-again). |
| `BadCertificateUriInvalid` (Ewon Flexy y otros) | El ApplicationUri del certificado no es el que espera el producto. Ver [Ewon Flexy](#ewon-flexy-hms). |
| Un cliente rechaza el certificado del servidor | Confiar en `ca_cert.pem` en el cliente, instalar la CRL, revisar la hora de ambos equipos y verificar que el host del endpoint esté en el certificado. |
| El producto informa que el ApplicationUri no coincide | Hacer que el campo ApplicationUri coincida exactamente con la configuración del producto. |
| "revocation status unknown" | Instalar `ca_crl.pem` o `ca_crl.crl`. En proyectos de la versión 0.2.x, primero hacer clic en **Create CRL**. |

<a id="security-recommendations"></a>
## Recomendaciones de seguridad

- Proteger la clave de la CA con contraseña y guardar la contraseña en un gestor de contraseñas.
- Tratar cada archivo `_key.pem` y `.pfx` como un secreto. Guardar los proyectos en una carpeta que solo vos puedas leer, y hacer una copia de seguridad de `ca_key.pem` fuera de línea.
- Usar la validez más corta que permita el mantenimiento, por ejemplo uno o dos años para las aplicaciones.
- No subir nunca carpetas de proyecto a Git ni enviar claves privadas por correo.
- Si una clave privada queda expuesta, revocar su certificado, distribuir la nueva CRL y emitir un certificado nuevo. Si queda expuesta `ca_key.pem`, crear un proyecto nuevo y reemplazar todos los certificados.
