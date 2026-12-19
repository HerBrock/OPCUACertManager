# Guía de usuario

Cómo usar OPC UA Certificate Manager para crear la Autoridad Certificante (CA) de un proyecto y emitir, exportar y revocar certificados OPC UA de servidores, clientes y usuarios. Para la instalación, ver el [README](../../README.md). Para archivos de lote, ver la [referencia del CSV por lotes](BATCH_CSV.md).

Esta es la traducción al español de la [guía en inglés](../USER_GUIDE.md). Los botones y campos se nombran en **negrita** con el texto que muestra la aplicación en español.

<a id="contents"></a>
## Contenido

1. [Conceptos](#concepts)
2. [Iniciar la aplicación](#starting-the-application)
3. [Obtener ayuda](#getting-help)
4. [Crear un proyecto y su CA](#creating-a-project-and-its-ca)
5. [La ventana principal](#the-main-window)
6. [Emitir un certificado de servidor o de cliente](#issuing-a-server-or-client-certificate)
7. [Emitir un certificado de usuario](#issuing-a-user-certificate)
8. [Firmar la solicitud de un equipo (CSR)](#signing-a-device-request-csr)
9. [Emitir certificados por lotes](#issuing-certificates-in-batch)
10. [Certificados, vencimientos y renovación](#certificates-expiry-and-renewal)
11. [Registro de certificados y revocación](#certificate-log-and-revocation)
12. [Menús, preferencias y atajos](#menus-and-settings)
13. [Instalar certificados en productos OPC UA](#installing-certificates-in-opc-ua-products)
14. [Archivos que escribe la aplicación](#files-the-application-writes)
15. [Solución de problemas](#troubleshooting)
16. [Recomendaciones de seguridad](#security-recommendations)

<a id="concepts"></a>
## Conceptos

| Término | Significado |
|---|---|
| Proyecto | Una carpeta con una CA, los certificados que emitió, la configuración del proyecto y el registro de certificados. |
| CA (Autoridad Certificante) | El certificado raíz autofirmado del proyecto. Firma todos los certificados del proyecto. Se crea una sola vez y no se puede reemplazar. Un proyecto también puede tener dos niveles: una CA raíz que solo firma una CA intermedia, que luego firma todos los certificados. |
| Certificado de servidor | Identifica a un servidor OPC UA. También sirve cuando ese servidor se conecta a otros servidores (Extended Key Usage serverAuth y clientAuth). |
| Certificado de cliente | Identifica a un cliente OPC UA, como un HMI, un SCADA o UaExpert (Extended Key Usage clientAuth). |
| Certificado de usuario | Identifica a una persona o cuenta de servicio que inicia sesión en un servidor OPC UA con un certificado en lugar de usuario y contraseña. No lleva ApplicationUri. |
| ApplicationUri | El URI único de una aplicación OPC UA, por ejemplo `urn:kepware-server.local:Kepware.KEPServerEX.V6`. Debe ser idéntico en el certificado y en la configuración de la aplicación. |
| SAN (Subject Alternative Name) | Las identidades de un certificado: exactamente un ApplicationUri (`URI:`), más nombres de host (`DNS:`) y direcciones IP (`IP:`). |
| CRL (lista de revocación) | Un archivo firmado por la CA con los certificados revocados. Las aplicaciones que confían en la CA lo leen para rechazar certificados revocados. |
| PEM / DER | Dos codificaciones del mismo certificado. PEM es texto que empieza con `-----BEGIN CERTIFICATE-----`; DER es binario. |
| PFX / PKCS#12 | Un archivo protegido con contraseña que contiene un certificado, su clave privada y el certificado de la CA. Común en Windows. |

<a id="starting-the-application"></a>
## Iniciar la aplicación

![La pantalla de inicio con un proyecto reciente](../images/manual/es/start.png)

Ejecutar `OPCUACertManager-<versión>-windows-x64.exe` de la release de GitHub (no hace falta instalarlo) o, desde la carpeta del repositorio, `python -m opcuacertmanager`. Para abrir un proyecto directamente, pasar su carpeta como primer argumento, por ejemplo en un acceso directo de Windows: `OPCUACertManager.exe C:\Proyectos\PlantaA`. Si no, la pantalla de inicio ofrece:

- **Crear proyecto nuevo**: pide un nombre y una carpeta padre, crea el proyecto y después pide crear la CA.
- **Abrir proyecto existente**: abre una carpeta que contiene un proyecto.
- **Manual de usuario (F1)**: abre este manual dentro de la aplicación.
- **Proyectos recientes**: los últimos 10 proyectos abiertos, cada uno con un botón **Abrir**. Los proyectos que ya no existen se quitan de la lista. **Actualizar** vuelve a cargar la lista.

<a id="getting-help"></a>
## Obtener ayuda

![La ventana de ayuda, abierta en la sección de lotes](../images/manual/es/help.png)

Este manual está incluido en la aplicación. Se abre con **F1**, con **Ayuda → Ayuda de esta pantalla** o **Ayuda → Manual de usuario**, arriba a la derecha de la ventana principal, o con **Manual de usuario (F1)** en la pantalla de inicio.

- En la ventana principal, F1 abre el tema de la pantalla en la que estás.
- En un formulario, F1 abre la parte del manual sobre el campo que tiene el foco del teclado. Por ejemplo, F1 en **ApplicationUri** abre [Identidad](#identity).
- El botón **Ayuda del formato CSV** de la pantalla Lotes abre la referencia del archivo de lote.

| Parte de la ventana de ayuda | Uso |
|---|---|
| Contenido (izquierda) | Los temas de la guía de usuario y de la [referencia del CSV por lotes](BATCH_CSV.md). Un clic en un tema o en uno de sus subtemas lo abre. |
| Buscar | Escribir una o más palabras, por ejemplo `pfx contraseña`. La lista muestra solo los temas que contienen todas las palabras, con el mejor resultado primero, y las palabras quedan resaltadas. **Limpiar** (o borrar el texto) vuelve a mostrar todos los temas. Ctrl+F lleva al cuadro de búsqueda. |
| Enlaces | El texto subrayado abre otro tema. Los enlaces a sitios web se abren en el navegador. |
| Atrás y Adelante | Vuelven a los temas abiertos antes (también Alt+Izquierda y Alt+Derecha). |
| Esc | Cierra la ventana de ayuda. |

El manual se muestra en el idioma elegido en **Preferencias**: inglés o español (`docs/es/`). Los demás idiomas muestran el manual en inglés.

<a id="creating-a-project-and-its-ca"></a>
## Crear un proyecto y su CA

1. Hacer clic en **Crear proyecto nuevo**, escribir el **Nombre del proyecto** (sin `\ / : * ? " < > |`) y escribir o elegir (**Examinar...**) la **Carpeta padre**. La carpeta del proyecto es `<carpeta padre>\<nombre del proyecto>`. **Crear proyecto** queda desactivado hasta que los dos campos sean válidos.
2. Se abre el diálogo de la CA. Para usar una CA que ya tienes, ver [Importar una CA existente](#importing-an-existing-ca). El diálogo tiene dos secciones; un clic en el título de una sección (− abierta, + plegada), o llegar a él con Tab y pulsar Espacio o Intro, la pliega o la despliega. Una sección plegada muestra un resumen de una línea con sus valores.

| Sección | Campo | Obligatorio | Notas |
|---|---|---|---|
| Identidad | Common Name (CN) | Sí | Un nombre descriptivo, por ejemplo `Planta 1 OPC UA CA`. Como máximo 64 caracteres. |
| Identidad | Organización, País, Provincia / Estado, Localidad | No | Se completan con los valores por defecto del proyecto. País es un código de dos letras, como `AR` o `ES`. Los campos vacíos no se incluyen en el certificado. |
| Clave y validez | Validez (días) | Sí | 3650 por defecto (10 años). Todos los certificados deben vencer antes que la CA. |
| Clave y validez | Clave | Sí | RSA de 2048, 3072 o 4096 bits, o una curva ECC (nistP256, nistP384, brainpoolP256r1, brainpoolP384r1). Todos los certificados del proyecto deberían usar el mismo tipo de clave que la CA; ver [Elegir el tipo de clave](#choosing-a-key-type). |
| Clave y validez | Proteger la clave privada de la CA con contraseña | Recomendado (activado por defecto) | Después de **Crear CA** se elige una contraseña de al menos 8 caracteres. La aplicación la pide una vez por sesión, la primera vez que firma. No se puede recuperar. Desmarcarla pide confirmación: cualquiera que copie un `ca_key.pem` sin cifrar puede emitir certificados en los que confían todos los equipos. |
| Clave y validez | Dos niveles | No (desactivado por defecto) | Una CA raíz firma una CA intermedia, que emite los certificados. Ver [CA de dos niveles](#two-level-ca). |

3. Hacer clic en **Crear CA** (o pulsar Intro). Una clave RSA de 4096 bits puede tardar unos segundos; una barra en movimiento muestra el trabajo y la ventana sigue respondiendo. El certificado de la CA, su clave y una lista de revocación vacía se escriben en `certs\ca`, y se abre la ventana principal.

Los campos se comprueban mientras escribes: un valor incorrecto lleva una marca ✗ y un mensaje en rojo debajo del campo, y el botón de crear queda desactivado hasta que todos los campos son válidos.

Si se cancela el diálogo de la CA, el proyecto se crea igual, sin CA. Al abrirlo más tarde, la ventana principal muestra la pantalla CA con el mismo formulario, y Servidores, Clientes, Usuarios, Firmar solicitudes y Lotes quedan desactivados hasta que la CA exista.

<a id="two-level-ca"></a>
### CA de dos niveles (raíz e intermedia)

Por defecto la CA del proyecto es una sola CA autofirmada que firma todos los certificados. Marcar **Dos niveles: una CA raíz firma una CA intermedia, que emite los certificados** crea en cambio una jerarquía:

| CA | Archivos | Firma | Validez |
|---|---|---|---|
| CA raíz | `certs\ca\root\root_ca_cert.pem`, `root_ca_crl.pem`, `root_ca_crl.crl`; la clave `<nombre>_root_ca_key.pem` va a una carpeta **fuera** del proyecto | Solo la CA intermedia y su propia CRL | El doble de la validez indicada |
| CA intermedia | `certs\ca\ca_cert.pem`, `ca_key.pem`, `ca_crl.pem`, `ca_crl.crl` y `ca_chain.pem` (intermedia + raíz) | Todos los certificados del proyecto | La validez indicada |

Las dos CA usan el mismo sujeto y tipo de clave; el Common Name de la raíz termina en " Root". Todo lo demás funciona igual que con una sola CA: la CA intermedia es "la CA" de las pantallas Servidores, Clientes, Usuarios, Firmar solicitudes, Lotes y Registro de certificados, y los archivos `.pfx` incluyen los dos certificados de CA.

Para qué sirven dos niveles: si alguna vez se pierde o se expone la clave intermedia, la raíz puede firmar una sustituta y los productos de la planta siguen confiando en la raíz. Eso solo funciona si la clave raíz no se roba junto con la intermedia, así que la aplicación nunca la guarda en el proyecto:

1. Después de **Crear CA**, se elige una carpeta **fuera** del proyecto para la clave raíz, mejor un pendrive que luego se guarde en una caja fuerte. Una carpeta dentro del proyecto se rechaza, y nunca se sobrescribe un archivo de clave que ya exista.
2. Se elige la contraseña de la clave raíz. Es obligatoria.
3. Se elige la contraseña de la clave de la CA emisora (intermedia). Debe ser **distinta** de la de la raíz, para que una contraseña filtrada no comprometa las dos; desmarcar **Proteger la clave privada de la CA** pide confirmación, igual que con una sola CA.

La clave raíz se escribe como `<Common Name>_root_ca_key.pem`, cifrada con su contraseña y legible solo por ti cuando la carpeta admite permisos. Un pendrive FAT32 no los admite: la aplicación avisa de que la clave queda protegida solo por su contraseña. La pantalla CA indica dónde está la clave raíz, y la barra de estado muestra su ruta una vez.

La clave raíz solo hace falta para volver a firmar la CRL raíz: en la pantalla CA, **Volver a firmar la CRL raíz...** pide el archivo de la clave raíz y su contraseña. **Volver a firmar la CRL** solo firma la CRL de la CA intermedia.

Los proyectos creados con la versión 1.0.0 guardaban la clave raíz en `certs\ca\root\root_ca_key.pem`, con la contraseña de la CA. Entonces la pantalla CA avisa y muestra **Sacar la clave raíz...**: pide una carpeta fuera del proyecto y una contraseña nueva para la raíz (distinta de la de la CA), escribe allí la clave, la vuelve a leer y solo entonces la borra del proyecto.

Para instalar una cadena de dos niveles en un producto OPC UA: confiar en `root_ca_cert.pem`, agregar `ca_cert.pem` a los emisores de confianza (o a la lista de emisores) e instalar las dos CRL. Los productos que solo aceptan un archivo de CA normalmente pueden importar `ca_chain.pem`.

La elección se hace al crear el proyecto y no se puede cambiar, como el resto de la CA. Los proyectos creados antes de la versión 0.6.0 tienen una sola CA.

<a id="importing-an-existing-ca"></a>
### Importar una CA existente

En lugar de crear una CA, el diálogo de la CA puede usar una que ya tengas: elige **Importar una CA existente** arriba del diálogo. Sirve cuando la planta o el cliente ya tienen una CA en la que confían los productos, por ejemplo una PKI corporativa. Solo se puede importar mientras el proyecto no tiene CA, así que nunca se reemplaza la CA de un proyecto.

Sección **Archivos de la CA**:

| Campo | Obligatorio | Notas |
|---|---|---|
| Certificado de la CA o archivo PFX | Sí | PEM o DER (`.pem`, `.crt`, `.cer`, `.der`), o un archivo PFX/P12 con el certificado, su clave y normalmente la cadena. |
| Clave privada de la CA | Sí, salvo si se elige un PFX | PEM o DER; PKCS#8 o el antiguo PKCS#1 (`RSA PRIVATE KEY`, `EC PRIVATE KEY`), sin cifrar o cifrada. |
| Contraseña de los archivos | Si la clave o el PFX están cifrados | Solo se usa para leer los archivos. |

Sección **CA raíz y CRL** (plegada):

| Campo | Cuándo | Notas |
|---|---|---|
| Certificado de la CA raíz | CA intermedia (firmada por otra CA) | No hace falta si el PFX ya lo incluye. Solo se acepta una CA firmada directamente por una raíz autofirmada. Nunca se pide la clave de la raíz. |
| CRL existente de la CA | Si la CA ya publicó una CRL | Se conservan sus revocaciones y la nueva CRL sigue su número (los equipos rechazan una CRL con un número menor). Sin ella se crea una CRL vacía con número 1. |
| CRL de la CA raíz | CA intermedia, si la tienes | Se copia tal cual: el proyecto no puede volver a firmarla. Sin ella, los equipos que comprueban toda la cadena pueden rechazar los certificados. |

Sección **Clave en el proyecto**: **Proteger la clave privada de la CA con contraseña**, igual que al crear una CA. La contraseña del proyecto puede ser la misma que la de los archivos.

Haz clic en **Importar CA**. La aplicación lee los archivos y los comprueba antes de escribir nada:

- **La importación se rechaza** si el certificado no es de una CA (Basic Constraints), su Key Usage no permite firmar certificados (keyCertSign), la clave no es la del certificado, la CA (o su raíz) caducó o aún no es válida, la clave no es de las que usa OPC UA (RSA de 2048, 3072 o 4096 bits; nistP256, nistP384, brainpoolP256r1, brainpoolP384r1), la raíz no firmó la CA, o una CRL no la firmó su CA.
- **Se muestra un aviso y decides tú** si la CA caduca en menos de un año (los certificados no pueden durar más que ella), está firmada con SHA-1, su Key Usage no incluye cRLSign, una CA intermedia permite más niveles de CA por debajo, o falta la CRL de la raíz.

Un resumen muestra el tipo de CA (raíz o intermedia), su sujeto, clave, validez, raíz y el número de revocaciones que se conservan, con los avisos. Después de **Sí** eliges la contraseña del proyecto para la clave, y la CA se escribe con los mismos archivos que una CA creada (`ca_cert.pem`, `ca_key.pem`, `ca_crl.pem`, `ca_crl.crl`; para una CA intermedia también `root\root_ca_cert.pem`, `ca_chain.pem` y la CRL de la raíz). Los archivos de origen solo se leen. A partir de ahí el proyecto funciona como cualquier otro. El País, Provincia, Localidad, Organización y Common Name de la CA por defecto del proyecto se toman de la CA, el registro de certificados anota la CA con el estado `imported`, y `project_config.json` guarda `"ca_origin": "imported"` y los nombres de los archivos de origen.

Los certificados que la CA emitió antes, fuera de la aplicación, no se importan: no aparecen en la pantalla Certificados y no se pueden revocar desde ella.

<a id="the-main-window"></a>
## La ventana principal

| Parte | Contenido |
|---|---|
| Cabecera (arriba) | El nombre del proyecto, el nombre de la CA y su estado (válida hasta una fecha, vence pronto, vencida o todavía no creada) y, a la derecha, el menú **Ayuda**. |
| Barra lateral (izquierda) | Las pantallas: Resumen, CA, Servidores, Clientes, Usuarios, Firmar solicitudes, Lotes, Certificados y Registro de certificados. Servidores, Clientes y Usuarios muestran cuántos certificados de cada tipo están en uso; Certificados, cuántos vencen dentro de 60 días. Al pie, **Archivo** abre el menú del proyecto (nuevo, abrir, recientes, salir) y **Preferencias** la configuración del tema y del idioma. |
| Pantalla (centro) | La pantalla elegida en la barra lateral. Se desplaza cuando la ventana es pequeña. |
| Barra de estado (abajo) | El resultado de la última acción. Después de crear un certificado ofrece **Abrir carpeta** y **Copiar ruta**. Una barra en movimiento indica que hay trabajo en segundo plano. **Registro de actividad** muestra u oculta el registro de esta sesión. |

El **Registro de actividad** lista lo que pasó en esta sesión: proyecto cargado, certificados creados, avisos y errores. Se abre solo cuando hay un error. **Limpiar registro** lo vacía; no cambia el registro de certificados del proyecto.

Ctrl+1 a Ctrl+9 abren las pantallas en el orden de la barra lateral; las flechas Arriba y Abajo recorren la barra lateral cuando tiene el foco del teclado.

<a id="overview"></a>
### Resumen

![La pantalla Resumen de un proyecto con CA de dos niveles](../images/manual/es/overview.png)

La primera pantalla de un proyecto con CA:

- la CA, su estado y los días que faltan para que venza (color de aviso desde 180 días antes);
- la cantidad de certificados de servidor, de cliente y de usuario en uso y la cantidad de revocados;
- accesos a **Nuevo certificado de servidor**, **Nuevo certificado de cliente**, **Nuevo certificado de usuario** y **Lote desde CSV**;
- los certificados que vencen en los próximos 60 días o que ya vencieron, el más próximo primero;
- los últimos ocho eventos del registro de certificados.

Las cantidades salen del registro de certificados: un certificado está en uso desde su fila `created` hasta una fila `revoked` del mismo archivo.

<a id="ca-certificate-tab"></a>
### Pantalla CA

![La pantalla CA](../images/manual/es/ca.png)

Si el proyecto todavía no tiene CA, la pantalla muestra el mismo formulario que el diálogo de la CA (ver [Crear un proyecto y su CA](#creating-a-project-and-its-ca)) más una sección **Salida** con la carpeta de la CA, y un botón **Crear CA**. Cuando la CA existe, la pantalla muestra sus datos y el formulario ya no se puede usar.

Con CA, la pantalla muestra su sujeto, las fechas de validez, el tipo de clave (por ejemplo `RSA 2048 bits` o `ECC nistP256`), si su clave está protegida con contraseña, la lista de revocación con la cantidad de certificados revocados y la carpeta de la CA.

- **Abrir carpeta de la CA** abre la carpeta en el explorador de archivos.
- **Volver a firmar la CRL** firma otra vez la lista de revocación con las mismas entradas. Los proyectos creados con la versión 0.2.x muestran **Crear CRL**, que publica su primera lista.

<a id="issuing-a-server-or-client-certificate"></a>
## Emitir un certificado de servidor o de cliente

![La pantalla Servidores con el preset de Ewon Flexy](../images/manual/es/server.png)

Las pantallas Servidores y Clientes tienen el mismo formulario, en cuatro secciones. Identidad está abierta; Sujeto, Clave y validez y Salida están plegadas y muestran un resumen de sus valores, así que la mayoría de los certificados solo necesitan la sección Identidad. Una sección con un valor incorrecto se abre sola.

<a id="identity"></a>
### Identidad

| Campo | Obligatorio | Qué escribir |
|---|---|---|
| Common Name (CN) | Sí | Normalmente el nombre de host de la máquina, por ejemplo `kepware-server.local`. También es el nombre del archivo. Como máximo 64 caracteres. |
| ApplicationUri | Sí | Copiarlo de la configuración OPC UA del producto. Mientras escribes el Common Name se completa con `urn:<CN>:opcua` como punto de partida; cuando lo editas, ya no cambia. **Sugerir desde el Common Name** vuelve a escribir la sugerencia. |
| Nombres de host | Recomendado | Los nombres DNS que usan los clientes, separados por comas: `kepware-server.local, kepware`. En la pantalla Servidores sigue al Common Name hasta que lo editas. Una dirección IP en este campo se marca como error. |
| Direcciones IP | Recomendado | Las direcciones IPv4 o IPv6 que usan los clientes, separadas por comas: `192.168.1.100`. |

Incluir todos los nombres y direcciones que los clientes usan en la URL del endpoint (`opc.tcp://<aquí>:4840`). Se aceptan las costumbres anteriores: los prefijos `DNS:` e `IP:` se quitan.

<a id="product-presets"></a>
### Presets por producto

La lista **Producto** al principio de la sección Identidad completa el formulario con lo que espera un producto. **Genérico (sin preset)** no cambia nada.

| Producto | Tipo | ApplicationUri | Clave y formato |
|---|---|---|---|
| Ewon Flexy, servidor OPC UA | Servidor | `urn:localhost:ewon:ewontags` (fijo) | RSA 2048, DER `.der`, clave sin contraseña |
| Ewon Flexy, cliente OPC UA (IO server) | Cliente | `urn:HMS:IOServer:Client:C0` (fijo) | RSA 2048, DER `.der`, clave sin contraseña |
| Kepware KEPServerEX, servidor OPC UA | Servidor | Sigue al Common Name; copiar el real del producto | RSA 2048, DER `.der` |
| Ignition, servidor OPC UA | Servidor | Sigue al Common Name; copiar el real del producto | RSA 2048, PEM `.pem`, con `.pfx` |
| UaExpert, cliente OPC UA | Cliente | Sigue al Common Name; copiar el que muestra UaExpert | RSA 2048, DER `.der`, clave sin contraseña |

Un preset solo completa campos; cualquiera se puede cambiar después si la instalación lo necesita. Con una CA ECC la clave se mantiene en la curva de la CA. No se guarda nada con el certificado: el producto se vuelve a elegir al crear su [paquete de despliegue](#deployment-packages).

<a id="subject"></a>
### Sujeto

País (dos letras), Provincia / Estado, Localidad y Organización, completados con los valores por defecto del proyecto. **Guardar como valores del proyecto** guarda los valores en el proyecto, para que cada certificado nuevo empiece con ellos.

<a id="key-and-validity"></a>
### Clave y validez

| Campo | Notas |
|---|---|
| Validez (días) | Debe terminar antes de que venza la CA. Uno o dos años es lo habitual. Como máximo 36500. |
| Clave | RSA 2048 (la más compatible), 3072 o 4096, o una curva ECC. Usar el tipo de clave de la CA; ver [Elegir el tipo de clave](#choosing-a-key-type). |
| Proteger la clave privada con contraseña | La contraseña se elige después de hacer clic en Crear. Algunos productos no leen claves cifradas; para ellos usar un `.pfx`. |

<a id="choosing-a-key-type"></a>
### Elegir el tipo de clave

La lista **Clave** fija la clave de la CA o del certificado. De ella dependen las políticas de seguridad OPC UA con las que funciona el certificado.

| Clave | Políticas de seguridad | Firma | Cuándo usarla |
|---|---|---|---|
| RSA 2048 | Basic256Sha256, Aes128_Sha256_RsaOaep, Aes256_Sha256_RsaPss | SHA-256 | La opción por defecto. Todos los productos OPC UA la soportan. |
| RSA 3072, RSA 4096 | Las mismas políticas RSA | SHA-256 | Cuando la política del sitio pide claves más largas. Tardan más en crearse y algunos equipos antiguos no las aceptan. |
| ECC nistP256 | ECC_nistP256 | ECDSA SHA-256 | Productos que soportan las políticas ECC de OPC UA (OPC UA 1.05 o posterior). |
| ECC nistP384 | ECC_nistP384 | ECDSA SHA-384 | Como nistP256, con una clave más larga. |
| ECC brainpoolP256r1 | ECC_brainpoolP256r1 | ECDSA SHA-256 | Productos y sitios que exigen curvas Brainpool. |
| ECC brainpoolP384r1 | ECC_brainpoolP384r1 | ECDSA SHA-384 | Como brainpoolP256r1, con una clave más larga. |

Reglas:

- **Usar el mismo tipo de clave en la CA y en sus certificados.** Una política OPC UA comprueba cada firma de la cadena con su propio algoritmo, así que la mayoría de los productos rechaza un certificado ECC firmado por una CA RSA, o un certificado RSA firmado por una CA ECC. Los tamaños RSA sí se pueden mezclar. La clave de la CA se elige al crear el proyecto y no se puede cambiar, así que una instalación con equipos RSA y ECC necesita dos proyectos: uno con una CA RSA y otro con una CA ECC. Cuando la CA usa una curva ECC, las pantallas Servidores, Clientes y Usuarios empiezan con esa curva. Un certificado cuya clave no coincide con la de la CA se escribe igual, con un aviso.
- Un certificado ECC lleva KeyUsage digitalSignature solamente, como exige OPC UA para claves ECC; un certificado RSA lleva además nonRepudiation, keyEncipherment y dataEncipherment.
- Una aplicación que ofrece políticas RSA y ECC necesita un certificado de cada tipo, los dos con el mismo ApplicationUri.
- No todos los productos soportan ECC todavía. Revisar la lista de políticas de seguridad del producto antes de elegir una clave ECC; el Ewon Flexy, por ejemplo, solo soporta RSA.

<a id="output"></a>
### Salida

| Campo | Notas |
|---|---|
| Carpeta | Dónde se escriben los archivos. **Examinar...** la cambia; la elección se guarda en el proyecto. |
| Formato de exportación, Extensión del archivo | PEM o DER, y `.pem`, `.cer`, `.crt` o `.der`. La extensión no cambia la codificación; revisar qué espera el producto. El formato por defecto sale de **Preferencias**. |
| Crear también un archivo .pfx | Escribe `<nombre>.pfx` con el certificado, la clave y el certificado de la CA. Usa la contraseña de la clave si se eligió una; si no, se elige una contraseña para el PFX. |

<a id="creating-the-certificate"></a>
### Crear el certificado

Hacer clic en **Crear certificado de servidor** o **Crear certificado de cliente**, o pulsar Intro en cualquier campo. El botón queda desactivado, con la nota "Corrige N campo(s)", mientras haya un campo incorrecto. Si la clave de la CA está protegida, la primera vez se pide su contraseña.

La clave se genera en segundo plano: la barra de estado muestra una barra en movimiento y la ventana sigue respondiendo. Al terminar, la barra de estado muestra los archivos creados con **Abrir carpeta** y **Copiar ruta**; Ctrl+Mayús+O también abre la carpeta.

El nombre del archivo sale del Common Name: los espacios pasan a guiones bajos y se quitan los caracteres que no sean letras, dígitos, `.`, `_` y `-`. Para el CN `kepware-server.local` los archivos son `kepware-server.local.pem` y `kepware-server.local_key.pem`. Si ya existen, la aplicación pregunta antes de reemplazarlos.

Después de escribir, la aplicación vuelve a leer los archivos y comprueba la firma, el par de claves y las fechas de validez; los problemas aparecen en un aviso.

<a id="issuing-a-user-certificate"></a>
## Emitir un certificado de usuario

![La pantalla Usuarios](../images/manual/es/user.png)

Un certificado de usuario identifica a una persona o a una cuenta de servicio, no a una aplicación. Un cliente OPC UA lo envía para iniciar sesión en un servidor (un `X509IdentityToken`), en lugar de usuario y contraseña. El certificado de aplicación del cliente sigue protegiendo la conexión; el certificado de usuario solo dice quién inició sesión. El servidor asocia el certificado a un usuario y sus roles, normalmente por su huella (thumbprint) o por su sujeto.

La pantalla **Usuarios** tiene el mismo formulario que Servidores y Clientes, con una diferencia en la sección Identidad: solo pide el **Nombre de usuario (CN)**, el nombre que muestra el servidor, por ejemplo `operador1` o `servicio-mantenimiento`. Un certificado de usuario no lleva ApplicationUri, nombres de host ni IP. Las secciones Sujeto, Clave y validez y Salida son iguales; conviene completar la Organización.

Hacer clic en **Crear certificado de usuario**. Los archivos se escriben por defecto en `certs\user`, con los mismos nombres y comprobaciones que los demás certificados. El certificado sigue el perfil OPC UA de certificado de usuario (OPC 10000-6, tabla 51): el nombre de usuario como Common Name, un Authority Key Identifier y BasicConstraints `CA:FALSE`. Lleva el mismo KeyUsage que un certificado de aplicación y el Extended Key Usage clientAuth, para que los productos lo acepten en cualquier lugar que revise esos campos.

Para usarlo:

1. Entregar a la persona el certificado y su clave privada, como `.pfx` con contraseña o como `<nombre>.pem` + `<nombre>_key.pem`. Clientes como UaExpert piden los dos al elegir autenticación por certificado en una conexión.
2. En el servidor, confiar en la CA (o en el propio certificado de usuario) en el almacén de certificados de usuario, que suele ser distinto del de certificados de aplicación. Los productos basados en el stack .NET de la OPC Foundation, por ejemplo, tienen los almacenes `TrustedUserCertificates` y `UserIssuerCertificates`; el manual del producto indica el lugar exacto.
3. Asociar el certificado a un usuario o rol en la gestión de usuarios del servidor.

Un certificado de usuario revocado aparece en la CRL como cualquier otro, así que hay que instalar la CRL nueva en el servidor después de revocarlo.

No hay un tipo aparte para un certificado combinado de cliente y servidor: un certificado de **servidor** ya lleva serverAuth y clientAuth, así que el mismo certificado sirve cuando un servidor también se conecta a otros servidores como cliente.

<a id="signing-a-device-request-csr"></a>
## Firmar la solicitud de un equipo (CSR)

![La pantalla Firmar solicitudes con la solicitud de un PLC cargada](../images/manual/es/csr.png)

Algunos equipos crean su propio par de claves y solo exportan una solicitud de firma de certificado (CSR, PKCS#10): un archivo `.csr`, `.req`, `.p10`, `.pem` o `.der`. La clave privada nunca sale del equipo. La pantalla **Firmar solicitudes** firma esa solicitud con la CA del proyecto; después se importa el certificado (y el certificado de la CA y la CRL) en el equipo.

1. En el equipo, configurar su ApplicationUri, nombres de host y direcciones IP, y exportar la solicitud. Muchos productos tienen un botón "Create CSR" o "Certificate request" en la configuración de seguridad OPC UA.
2. Hacer clic en **Examinar CSR...** y elegir el archivo, o escribir su ruta en **Archivo de solicitud (CSR)**. La pantalla muestra lo que pide la solicitud: el sujeto, la clave, el ApplicationUri, los nombres de host y las direcciones IP. Una solicitud modificada después de que el equipo la firmó se rechaza.
3. Elegir el **Tipo de certificado**: servidor, cliente o usuario. Define el Extended Key Usage, igual que en las otras pantallas.
4. Revisar la **Validez (días)**, la **Carpeta** de salida (la carpeta del proyecto para ese tipo) y el **Formato de exportación**; la mayoría de los equipos importan DER.
5. Hacer clic en **Firmar solicitud**. Solo se escribe el certificado, con el nombre del Common Name de la solicitud. Aparece en el registro de certificados como cualquier otro y se puede revocar igual.

Qué contiene el certificado:

| Sale de la solicitud | Lo decide la CA |
|---|---|
| La clave pública, el sujeto y el SAN (ApplicationUri, nombres de host, direcciones IP) | La validez, el KeyUsage según el tipo de clave, el Extended Key Usage del tipo, los identificadores de clave y `CA:FALSE`. Las demás extensiones de la solicitud se ignoran. |

Una solicitud de servidor o de cliente debe tener Common Name y exactamente un ApplicationUri; si no, corregirla en el equipo y exportarla de nuevo. Para un certificado de usuario el SAN de la solicitud se deja fuera, con un aviso. La clave debe ser RSA o una de las curvas ECC de OPC UA, y debería coincidir con el tipo de clave de la CA (ver [Elegir el tipo de clave](#choosing-a-key-type)).

<a id="issuing-certificates-in-batch"></a>
## Emitir certificados por lotes

El modo por lotes crea muchos certificados de servidor, de cliente y de usuario en una sola ejecución a partir de un archivo CSV, todos firmados por la CA del proyecto. Sirve para poner en marcha una planta o una flota de equipos, o para tener la definición de todos los certificados en un archivo que se puede revisar y guardar en control de versiones.

<a id="before-you-start"></a>
### Antes de empezar

- El proyecto debe tener una CA. Si la clave de la CA está protegida, tener la contraseña a mano.
- Preparar el archivo CSV. **Guardar CSV de ejemplo...** en la pantalla Lotes escribe el ejemplo [`batch_certificates_example.csv`](../batch_certificates_example.csv), que crea dos servidores y dos clientes, y lo deja elegido. Cada columna se explica en la [referencia del CSV por lotes](BATCH_CSV.md); **Ayuda del formato CSV** la abre.
- Revisar el formato de exportación por defecto en **Preferencias**. Un lote escribe todos los certificados en ese formato (PEM `.pem` o DER `.cer`).
- Conseguir el ApplicationUri de cada aplicación en su configuración. Un ApplicationUri incorrecto es la causa más común de que un producto rechace un certificado.

<a id="step-by-step"></a>
### Paso a paso

![La pantalla Lotes después de Importar CSV, con cuatro filas listas](../images/manual/es/batch.png)

1. Abrir la pantalla **Lotes**.
2. Elegir el **Tipo por defecto** (servidor, cliente o usuario). Se aplica a las filas cuya columna `Type` está vacía y a todas las filas de un archivo sin columna `Type`.
3. Revisar la **Carpeta de salida** (**Examinar...** la cambia). Las filas del tipo por defecto se escriben ahí. Las filas de otro tipo se escriben en la carpeta del proyecto de ese tipo (`certs\server`, `certs\client` o `certs\user`), así un archivo puede mezclar servidores, clientes y usuarios.
4. Hacer clic en **Examinar CSV...** y elegir el archivo, o escribir su ruta en **Archivo CSV**.
5. Hacer clic en **Importar CSV**. Todas las filas se validan antes de crear nada:
   - las filas válidas aparecen en la lista con su nombre, tipo, CN, validez en días, clave y el estado `Lista`;
   - las filas no válidas aparecen en el aviso **Filas del CSV no válidas** con su número de línea (la cabecera es la línea 1) y todos los problemas encontrados, y quedan fuera de la ejecución;
   - si la cabecera es incorrecta, se rechaza todo el archivo y no se lista nada.
6. Corregir el archivo e importarlo de nuevo hasta que la lista muestre todas las filas esperadas. Importar de nuevo reemplaza la lista.
7. Hacer clic en **Generar el lote**. Si la clave de la CA está protegida, escribir su contraseña (se recuerda hasta cerrar la ventana). La barra de progreso cuenta los certificados y el estado de cada fila pasa a `Creado` (verde) o `Falló: <motivo>` (rojo) a medida que se procesa. La ventana se puede usar mientras corre el lote. **Detener** termina la ejecución después del certificado que se está creando; las filas restantes quedan como `Omitido`.
8. Al terminar, la línea de estado y la barra de estado muestran `Lote terminado: N creados, M con error, K omitidos`, y un mensaje **Lote terminado** lista cada fila fallida con su motivo. Las filas fallidas también se escriben en el registro de actividad.
9. Revisar el resultado en la pantalla **Registro de certificados**: cada certificado creado tiene una fila `created` con la ruta de su archivo.

<a id="what-each-row-creates"></a>
### Qué crea cada fila

Para una fila con `cert_name` `Ewon_Client`:

| Archivo | Contenido |
|---|---|
| `Ewon_Client.pem` (o `.cer`) | El certificado, en el formato de exportación por defecto de Preferencias. |
| `Ewon_Client_key.pem` | La clave privada, PEM, **sin** contraseña. |

El certificado tiene el mismo perfil que uno emitido desde las pantallas Servidores o Clientes: el sujeto de la fila, el SAN con el ApplicationUri, los nombres de host y las direcciones IP, y los usos de clave de servidor o de cliente. Una fila de usuario no lleva SAN (dejar la columna vacía) y su CN es el nombre de usuario; el certificado es igual a uno de la pantalla Usuarios.

<a id="differences-from-issuing-one-certificate"></a>
### Diferencias con emitir un solo certificado

| Característica | Pantallas Servidores, Clientes y Usuarios | Lote |
|---|---|---|
| Archivos existentes | Pregunta antes de reemplazarlos | Nunca se reemplazan: la fila falla con "Output file already exists" |
| Contraseña de la clave privada | Opcional | No disponible: las claves se escriben sin contraseña |
| Archivo PFX | Opcional | No disponible |
| Formato de exportación y extensión | Se eligen en el formulario | Salen de Preferencias (PEM `.pem` o DER `.cer`) |
| Nombre del archivo | Sale del Common Name | Sale de `cert_name` |

Para proteger las claves de un lote, o para tener un PFX de alguna, emitir ese certificado de nuevo desde la pantalla Servidores, Clientes o Usuarios con los mismos valores; la pantalla pregunta antes de reemplazar los archivos.

<a id="running-a-batch-again"></a>
### Ejecutar un lote de nuevo

Un lote nunca sobrescribe archivos, así que se puede ejecutar el mismo archivo otra vez sin riesgo:

- las filas cuyos archivos existen fallan con "Output file already exists" y los archivos no se tocan;
- las filas cuyos archivos faltan se crean.

Para agregar equipos más adelante, agregar filas al archivo y ejecutarlo de nuevo (las filas existentes aparecen como fallidas y se pueden ignorar), o tener un archivo aparte solo con las filas nuevas. Para reemplazar un certificado, borrar o mover antes sus dos archivos, o emitirlo desde la pantalla Servidores, Clientes o Usuarios.

<a id="common-problems"></a>
### Problemas comunes

| Problema | Solución |
|---|---|
| "The CSV header is missing column(s)" | Copiar la línea de cabecera del archivo de ejemplo (**Guardar CSV de ejemplo...**) y comprobar que el separador sea `;`. Ver [Reglas del archivo](BATCH_CSV.md#file-rules). |
| Falta una fila en la lista | No es válida: leer el mensaje **Filas del CSV no válidas**. El número de línea cuenta la cabecera como línea 1. |
| "SAN must contain exactly one URI: entry" | Agregar el ApplicationUri con el prefijo `URI:`, o quitar el segundo. Ver [El campo SAN](BATCH_CSV.md#the-san-field). |
| "The certificate would outlive the CA" | Bajar `Validity days` para que el certificado termine antes que la CA. |
| Excel cambió el archivo | Ver [Editar el archivo en Excel](BATCH_CSV.md#editing-the-file-in-excel). |

<a id="certificates-expiry-and-renewal"></a>
## Certificados, vencimientos y renovación

![La pantalla Certificados, con un certificado a punto de vencer](../images/manual/es/certificates.png)

La pantalla **Certificados** muestra una vez cada certificado de servidor, cliente y usuario del proyecto, con su estado actual, primero los que vencen antes. Se lee del registro de certificados: la fila más nueva de cada archivo de certificado decide su estado.

| Estado | Significado |
|---|---|
| Válido, quedan *n* días | En uso y a más de 60 días del vencimiento. |
| Vence en *n* días (naranja) | En uso y vence dentro de 60 días. Renovarlo ahora. |
| Vencido (rojo) | En uso pero pasado su último día válido. Los pares OPC UA lo rechazan. |
| Revocado, Eliminado | Ya no está en uso. Solo se ven con **Mostrar revocados y eliminados**. |

Los avisos de vencimiento aparecen en tres lugares: la barra de estado al abrir un proyecto, el número junto a **Certificados** en la barra lateral y la lista "Vencen en los próximos 60 días" del Resumen. La CA tiene su propio aviso en la cabecera desde 180 días antes de vencer.

| Botón | Acción |
|---|---|
| Renovar... | Emitir un certificado nuevo que reemplaza al seleccionado (doble clic en una fila hace lo mismo). |
| Paquete de despliegue... | Guardar un archivo ZIP con el certificado, su clave, la CA, las CRL y los pasos de instalación para un producto (ver abajo). |
| Revocar seleccionado... | Revocar el certificado seleccionado, como en la [pantalla Registro de certificados](#revoking-a-certificate). |
| Abrir carpeta | Abrir la carpeta que contiene el certificado seleccionado. |

<a id="deployment-packages"></a>
### Paquetes de despliegue

**Paquete de despliegue...** guarda un archivo ZIP con todo lo que necesita una aplicación, en las carpetas que usa su producto:

- el certificado, en el formato del producto (se convierte si hace falta);
- su clave privada y su `.pfx`, cuando están en el proyecto (un certificado firmado a partir de la solicitud de un equipo no los tiene);
- el certificado de la CA (y el de la CA raíz con una CA de dos niveles) y las CRL;
- `README.txt` con los pasos de instalación para ese producto, en el idioma de la interfaz.

Elegir el producto, hacer clic en **Guardar** y elegir dónde guardar el archivo. El archivo ZIP no está cifrado: si la clave no tiene contraseña, cualquiera con el archivo puede usarla. Copiarlo solo al equipo de destino y borrarlo una vez instalados los archivos.

<a id="renewing-a-certificate"></a>
### Renovar un certificado

1. Seleccionar el certificado y hacer clic en **Renovar...**.
2. Revisar las opciones y hacer clic en **Renovar**:
   - **Validez (días)**: la validez del certificado nuevo; por defecto, la que tenía el anterior. Tiene que terminar antes que la CA.
   - **Generar un par de claves nuevo (recomendado)**: una clave privada nueva del mismo tipo y tamaño reemplaza `<nombre>_key.pem`. Sin esta opción se vuelve a firmar la clave pública anterior. Un certificado firmado a partir de la solicitud de un equipo (CSR) no tiene clave privada en el proyecto, así que siempre se renueva con su propia clave; el equipo sigue usando la suya.
   - **Proteger la nueva clave privada con contraseña**: marcada cuando la clave anterior tenía contraseña.
   - **Volver a crear el archivo .pfx**: marcada cuando el certificado anterior tenía un archivo `.pfx`. La aplicación pide su contraseña.
   - **Revocar el certificado anterior**: agrega el certificado anterior a la CRL en el momento. Dejarla sin marcar para reemplazar certificados sin cortes: el anterior sigue válido hasta que vence, y se puede revocar más tarde desde el Registro de certificados.
3. Escribir la contraseña de la CA y las contraseñas nuevas si se piden.

El certificado nuevo conserva el sujeto, el ApplicationUri, los nombres de host, las direcciones IP y el Extended Key Usage del anterior, y recibe un número de serie nuevo y el perfil OPC UA actual. Se escribe con los mismos nombres de archivo y el mismo formato, así que la aplicación que usaba los archivos anteriores encuentra los nuevos en el mismo lugar. Antes, los archivos anteriores se mueven a `archive\<nombre>_<fecha>` en la misma carpeta. El registro de certificados recibe una fila `created` nueva (y una fila `revoked` para el certificado anterior cuando se revocó).

Las aplicaciones OPC UA suelen confiar en cada certificado en sí, no solo en su CA. Después de renovar, instalar el certificado nuevo (y la clave nueva, si no se conservó) en la aplicación, y copiar el certificado nuevo a la lista de confianza de cada par que confiaba en el anterior. Ver [Instalar certificados en productos OPC UA](#installing-certificates-in-opc-ua-products).

<a id="certificate-log-and-revocation"></a>
## Registro de certificados y revocación

La aplicación lleva dos registros:

| Registro | Dónde | Contenido | Se conserva |
|---|---|---|---|
| Registro de actividad | Botón **Registro de actividad** de la barra de estado | Mensajes de esta sesión: proyecto cargado, certificados creados, avisos y errores (incluidas las filas fallidas de un lote). | Hasta cerrar la ventana o hacer clic en **Limpiar registro**. |
| Registro de certificados | Pantalla **Registro de certificados**, archivo `certificate_log.csv` en la carpeta del proyecto | Una fila por cada certificado creado o revocado en el proyecto. | Para siempre. Es la historia del proyecto. |

<a id="the-certificate-log-tab"></a>
### La pantalla Registro de certificados

![La pantalla Registro de certificados con un certificado revocado](../images/manual/es/log.png)

La lista muestra la historia de la más antigua a la más nueva, con la fila más nueva a la vista; las filas revocadas aparecen en rojo. **Ayuda → Ver registro** también abre esta pantalla.

| Columna | Contenido |
|---|---|
| Fecha y hora (UTC) | Fecha y hora del evento, en UTC. |
| Nombre del certificado | El nombre del archivo sin extensión: el CN para certificados individuales, `cert_name` para filas de un lote, `ca_cert` para la CA. |
| Tipo | `ca`, `server` o `client`. |
| Estado | `created` o `revoked` (los proyectos antiguos pueden tener también `deleted`). |
| Vencimiento | El último día válido del certificado. |
| Sujeto | El sujeto del certificado, por ejemplo `CN=ewon-flexy, O=MiEmpresa, C=AR`. |
| Archivo | La ruta completa del archivo del certificado. |

El registro solo crece: cada evento agrega una fila y nunca cambia las anteriores. Si se emite de nuevo un certificado con el mismo nombre, se agrega una segunda fila `created`; la fila más nueva describe los archivos que hay en disco. Después de una revocación, el certificado tiene una fila `created` y una fila `revoked` posterior. Las operaciones fallidas y las filas fallidas de un lote no se escriben en este registro; aparecen en el registro de actividad.

| Botón | Acción |
|---|---|
| Actualizar | Vuelve a cargar la lista desde el archivo. |
| Exportar a CSV... | Guarda una copia de todo el registro en un archivo CSV a elección, por ejemplo para una auditoría o un informe de mantenimiento. |
| Revocar seleccionado... | Revoca el certificado de la fila seleccionada (ver más abajo). |
| Abrir carpeta | Abre la carpeta que contiene el certificado seleccionado. |

<a id="revoking-a-certificate"></a>
### Revocar un certificado

Revocar un certificado cuando su clave privada puede estar expuesta (se perdió un equipo, se envió una clave por correo) o cuando un equipo se retira y ya no debe conectarse.

1. En la pantalla **Registro de certificados**, seleccionar la fila `created` del certificado.
2. Hacer clic en **Revocar seleccionado...** y confirmar. La revocación no se puede deshacer.
3. Escribir la contraseña de la CA si se pide.
4. La aplicación agrega el número de serie del certificado a la lista de revocación, aumenta el número de CRL, vuelve a firmar la lista, escribe `ca_crl.pem` y `ca_crl.crl` en la carpeta de la CA y agrega una fila `revoked` al registro. La pantalla CA muestra la nueva cantidad de certificados revocados, y la barra de estado ofrece **Abrir carpeta** para la nueva CRL.
5. Copiar el nuevo `ca_crl.pem` o `ca_crl.crl` a la carpeta de CRL de **todas** las aplicaciones que confían en la CA. Hasta que una aplicación tenga la lista nueva, sigue aceptando el certificado revocado.
6. Emitir un certificado nuevo para el equipo si sigue en servicio.

La CA no se puede revocar a sí misma; para reemplazar una CA, crear un proyecto nuevo y emitir certificados nuevos. Para revocar hace falta el archivo del certificado: si se movió o se borró, la aplicación muestra "Archivo no encontrado".

<a id="the-log-file"></a>
### El archivo de registro

`certificate_log.csv`, en la carpeta del proyecto, es un archivo separado por comas con las columnas `timestamp, certificate_name, certificate_type, file_path, expires_at, subject, issuer, status`. Los proyectos creados con la versión 0.3.x o anterior tenían nombres de archivo y de columnas en español (`config_proyecto.json`, `registro_certificados.csv`); se renombran solos la primera vez que se abre el proyecto, sin cambiar ninguna fila. Se puede abrir, o abrir la copia exportada, en Excel o en cualquier hoja de cálculo. No editarlo a mano con la aplicación abierta; para dejar constancia de un cambio, hacerlo con la aplicación.

El registro es historia; los archivos de certificado y la CRL son la verdad. Un certificado existe en cuanto se escribe su archivo, y está revocado en cuanto su número de serie está en `ca_crl.pem`. Si no se puede escribir el registro (casi siempre porque `certificate_log.csv` está abierto en Excel, que lo bloquea en Windows), el certificado se crea, renueva o revoca igualmente: la aplicación lo avisa e indica que el registro se reparará. Cada vez que se abre un proyecto, la aplicación compara cada archivo de certificado de las carpetas de servidor, cliente y usuario (sin los archivados) con el registro y la CRL, y añade las filas que faltan: `revoked` para un certificado que está en la CRL, y `created` para un archivo que el registro no conoce o cuya caducidad cambió (una renovación). Las filas marcadas `deleted` no se tocan. El registro de actividad indica cuántas filas se añadieron. La reparación solo va de los archivos al registro, nunca al revés: el registro nunca puede deshacer una revocación.

<a id="menus-and-settings"></a>
## Menús, preferencias y atajos

![La ventana Preferencias](../images/manual/es/preferences.png)

El menú **Archivo** se abre desde el pie de la barra lateral, justo encima de **Preferencias**, y el menú **Ayuda** desde el botón de la derecha de la cabecera. La ventana no tiene barra de menús clásica, así que toda ella sigue el tema claro u oscuro.

| Menú | Opción | Atajo | Acción |
|---|---|---|---|
| Archivo | Nuevo proyecto | Ctrl+N | Vuelve a la pantalla de inicio. |
| Archivo | Abrir proyecto... | Ctrl+O | Abre otra carpeta de proyecto. |
| Archivo | Proyectos recientes | | Abre uno de los últimos 10 proyectos. |
| Archivo | Salir | Alt+F4 | Cierra la aplicación. |
| Ayuda | Ayuda de esta pantalla | F1 | Abre este manual en el tema de la pantalla o del campo actual. |
| Ayuda | Manual de usuario | | Abre este manual por el principio. |
| Ayuda | Acerca de... | | Versión y licencia. |

Las **Preferencias** (al pie de la barra lateral) se guardan en `config.json`, en la carpeta de datos del usuario (`%APPDATA%\OPCUACertManager` en Windows).

| Preferencia | Opciones | Notas |
|---|---|---|
| Tema | Igual que Windows, Claro, Oscuro | Por defecto: Igual que Windows. Se aplica al guardar. |
| Idioma | English, Español | En el primer inicio sigue al sistema operativo. Se aplica al instante: la ventana se reconstruye en el idioma nuevo y se queda en la misma pantalla. |
| Formato por defecto | PEM (`.pem`), DER (`.cer`) | Lo usa la generación por lotes y es el valor inicial de los formularios de certificados. |

Otros atajos:

| Tecla | Dónde | Acción |
|---|---|---|
| Ctrl+1 a Ctrl+9 | Ventana principal | Abren las pantallas en el orden de la barra lateral. |
| Intro | Un campo de un formulario | Crea el certificado (o la CA, o el proyecto). |
| Ctrl+Mayús+O | Ventana principal | Abre la carpeta del último archivo mostrado en la barra de estado. |
| F1 | En cualquier lugar | Abre el manual en la pantalla o el campo actual. |

<a id="installing-certificates-in-opc-ua-products"></a>
## Instalar certificados en productos OPC UA

Los pasos son los mismos en todos los productos; solo cambian los nombres de los menús y los formatos de archivo. Un [paquete de despliegue](#deployment-packages) pone los archivos de una aplicación en las carpetas correctas, con estos pasos en un README. Las rutas de menú de abajo salen de la documentación de cada producto y pueden variar entre versiones: ante la duda, seguir el manual del producto.

<a id="general-procedure"></a>
### Procedimiento general

Para cada aplicación OPC UA (servidor o cliente):

1. **Buscar su ApplicationUri** en la configuración OPC UA del producto, y los nombres de host y direcciones IP que se usan en las URL de endpoint (`opc.tcp://<host>:<puerto>`).
2. **Emitir su certificado** en la pantalla Servidores o Clientes (o en un lote) con ese ApplicationUri, y elegir el formato que espera el producto (ver la tabla de abajo).
3. **Instalar el certificado de instancia de la aplicación**: el certificado y su clave privada (`<nombre>.pem` + `<nombre>_key.pem`, o `<nombre>.pfx`), normalmente en el almacén "own" del producto. El producto puede necesitar un reinicio para usarlo.
4. **Confiar en la CA**: agregar `ca_cert.pem` (o una copia DER) a los certificados de confianza o emisores de confianza del producto, para que acepte todos los certificados firmados por tu CA. Con una [CA de dos niveles](#two-level-ca), confiar en `root\root_ca_cert.pem` y agregar `ca_cert.pem` como emisor.
5. **Instalar la CRL**: agregar `ca_crl.pem` o `ca_crl.crl` a la carpeta de CRL del producto (con una CA de dos niveles, también `root\root_ca_crl.crl`). Muchas pilas OPC UA rechazan certificados firmados por una CA si falta la CRL del emisor ("revocation status unknown").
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

UaExpert es un cliente. Abrir **Settings → Manage Certificates** para ver su certificado y la carpeta de su PKI (**Open Certificate Location**). Emitir un certificado de **cliente** con el ApplicationUri que UaExpert muestra para su propio certificado (incluye el nombre de la PC). Poner el certificado (DER) en `own/certs` y la clave (PEM, sin contraseña) en `own/private`, con los nombres de archivo del certificado existente de UaExpert, y reiniciar UaExpert. Poner `ca_cert` (DER) en `trusted/certs` y la CRL en `trusted/crl` para que UaExpert acepte servidores que usan tus certificados.

<a id="files-the-application-writes"></a>
## Archivos que escribe la aplicación

```text
<proyecto>\
├── project_config.json         configuración del proyecto: carpetas y valores por defecto del sujeto
├── certificate_log.csv         registro de certificados (solo crece)
└── certs\
    ├── ca\        ca_cert.pem, ca_key.pem, ca_crl.pem, ca_crl.crl (dos niveles: también ca_chain.pem)
    │   └── root\  solo dos niveles: root_ca_cert.pem, root_ca_crl.pem, root_ca_crl.crl (la clave raíz se guarda fuera)
    ├── server\    <nombre>.pem|.cer|.crt|.der, <nombre>_key.pem, <nombre>.pfx (opcional)
    ├── client\    <nombre>.pem|.cer|.crt|.der, <nombre>_key.pem, <nombre>.pfx (opcional)
    └── user\      <nombre>.pem|.cer|.crt|.der, <nombre>_key.pem, <nombre>.pfx (opcional)
        (en cada carpeta de certificados: archive\<nombre>_<fecha>\ guarda los archivos reemplazados al renovar)

%APPDATA%\OPCUACertManager\     (Linux: ~/.config/opcuacertmanager)
├── config.json                 configuración
└── recent_projects.json        proyectos recientes
```

<a id="troubleshooting"></a>
## Solución de problemas

| Mensaje o problema | Causa y solución |
|---|---|
| Servidores, Clientes, Usuarios, Firmar solicitudes y Lotes están desactivados en la barra lateral | El proyecto no tiene CA. Crearla en la pantalla CA. |
| "A CA already exists ... immutable" | La carpeta de la CA ya tiene una CA. Crear un proyecto nuevo para otra CA. |
| "Country must be a two-letter code" | Usar un código de dos letras, como `AR`. |
| "exactly one URI: SAN entry" | Escribir el ApplicationUri una sola vez. No agregar otro `URI:` en el CSV. |
| "is not a valid ApplicationUri" | Usar un URI con esquema, por ejemplo `urn:host:empresa:producto`. |
| "no es una dirección IP" | Corregir la dirección en **Direcciones IP** o la entrada `IP:` del CSV. |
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
