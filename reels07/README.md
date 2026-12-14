# WhatAmICraft · producción manual en escritorio

El flujo actual no usa servidor ni la Noblex. No ejecutar los comandos de instalación, sincronización o programación históricos de abajo. La salida es local: revisar y subir a mano una única edición, verificando antes el historial por red. El motor 08 sigue por defecto; `--classic` conserva 14 s. No se modifica el inventario.

## ElevenLabs · configuración local sin publicación

Desde `reels07`, ejecutá `python3 social.py desktop` y abrí `http://127.0.0.1:8767/cuentas` en esta PC. El formulario está integrado en Cuentas. Para consultar también una captura histórica local, pasá la ruta de `WhatAmICraft-Estudio.html` como último argumento (solo exportaciones propias, sin secretos). No inicia workers, colas, temporizadores, túneles ni redes sociales. Usa el mismo puerto que el estudio completo: no arrancar ambos. El modo local está pensado para una PC personal, no requiere iniciar sesión y no debe exponerse por proxy o túnel. En el estudio completo, entrá por Cuentas → ElevenLabs con tu sesión.

Guardar API key consulta `GET /v2/voices` para validar la clave y el permiso Voices: Read; si falla, no se guarda. No pide voz ni modelo y no usa créditos. Se conserva en `$WAC_DATA/narration/elevenlabs.json` (por defecto `~/.local/share/whatamicraft07/narration/`, carpeta 0700, archivo 0600 sin cifrar). Al cambiar valores se conserva una copia privada `previous-*`. Las claves rotadas deben revocarse en el proveedor. No subir estos archivos ni compartirlos. La verificación no comprueba permisos de síntesis ni usa TTS. El motor local sigue sin generar cargos.

## Arquitectura · auditoría de escritorio

En `python3 social.py desktop` abrí **Arquitectura** (`/arquitectura`). El archivo exportado contiene un enlace al servicio, no resultados estáticos. No se agrega ninguna operación al publicador. Mantené la página en loopback. La instalación histórica distribuida no es el entorno de este auditor.

- `architecture.py` lee con AST los `.py` del primer nivel de `engine/`, no ejecuta sus módulos. Los roles y reglas están al comienzo del archivo. Las flechas significan «importa»; las líneas pertenecen al origen. Seleccioná un vecino para navegar. Incluye imports dentro de funciones y ramas condicionales: un ciclo es un acoplamiento posible, no necesariamente una falla de ejecución. Cada enlace de un ciclo se cuenta una vez. Los tests se muestran como referencias, no como cobertura.
- Revisá **Volver a analizar** después de editar: la huella refleja archivos del motor, no los datos de Minecraft. Se señalan diferencias desde la lectura anterior de la pestaña. El historial muestra hasta tres revisiones por archivo entre los 60 commits recientes del motor, si Git está disponible. El informe JSON se descarga a pedido y no contiene las credenciales del Estudio.
- Las reglas buscan rutas de imports explícitos (un camino mínimo por destino). No prueban ausencia de acoplamiento por datos, efectos secundarios, referencias dinámicas o programas externos; no incluyen el laboratorio `voice10`. Un archivo nuevo o un error de lectura se señala para revisión. No confundir `engine/studio.py` (dibujo) con el servidor `social.py`.
- **Probar aislamiento** compara la composición de Magma y la revisión de dificultad con y sin Cairo. El validador recibe la ficha del control. También se prueba que la mezcla instrumental de la edición 08 no altere esa ficha, sus pistas o su guion. No se generaliza al catálogo. Requiere Linux, `/usr/bin/bwrap`, `/usr/bin/python3`, Cairo y NumPy. Son procesos separados, sin red, con el motor en solo lectura y `/tmp` efímero. No se genera video ni se usa TTS. Si el sistema no permite el aislamiento, no hay ejecución alternativa sin protección.
- Desde `reels07`: `python3 architecture.py` falla por hallazgos nuevos; `python3 architecture.py --strict` también falla por los conocidos. `python3 ../scripts/test_reels07_architecture.py` forma parte del recorrido de CI existente. `python3 -m unittest test_architecture` prueba los límites HTTP y el manejo de errores. Los controles estáticos no sustituyen la prueba de Magma en esta PC.
- `architecture_baseline.json` es una lista explícita de hallazgos preexistentes, no de excepciones válidas. Al corregir una dependencia, revisá la evidencia y quitá su entrada en el mismo cambio para evitar su reintroducción. No regenerar automáticamente la lista. El objetivo inicial es romper `composer → director → challenge → art → cairo` sin cambiar las pistas.

## Motor 09 optativo

Desde `reels07`, definir `WAC_VOICES` apuntando a un banco de laboratorio separado. Para prepararlo, usar el Python del entorno Kokoro con el modelo local (`PY_TTS` y `MODEL`); la generación de video usa el Python del sistema con Cairo. Usar un directorio de salida nuevo por toma.

```bash
export WAC_VOICES="$HOME/.local/share/whatamicraft09-lab/voices"
python3 engine/generate.py --all --plan | "$PY_TTS" engine/voice_bank.py --model "$MODEL" --v09 macro
python3 engine/generate.py --all --plan | python3 engine/voice_bank.py --check --v09 macro
python3 engine/generate.py --block magma_block --v09 macro --voice kokoro --out /tmp/wac09-macro
python3 engine/generate.py --block magma_block --voice off --out /tmp/wac08-control
```

Para los pilotos `dive` y `duel`, reemplazar `--all` por `--block magma_block` y `macro` por el modo elegido en los comandos 09. Sin voz, usar `--voice off`. `--plan` emite fichas de origen, no guiones finales. No mezclar ediciones en una carpeta: los nombres se mantienen por compatibilidad.

`engine/formats09.py` compila escenas, guion y metadatos de 9 s. Macro muestra textura, después dos pistas comprobadas de la ficha y la respuesta a los 6,8 s. Duel confronta dos opciones y Dive abre en primera persona. Estos dos últimos tienen guiones específicos de Magma; se rechazan otros bloques. `short_audio.py` adapta música y efectos al formato; se reutilizan render, verificación, Kokoro y caché de voces. La ficha JSON acompaña al MP4 y la portada. No se habilita ingesta automática ni despliegue.

## Referencia histórica: motor 08 y estudio en dos equipos

La Noblex guarda el inventario y sirve el panel. El escritorio renderiza en cuanto la cantidad de candidatos baja de siete. Si el inventario se vacía y el escritorio lleva más de cinco minutos sin contactar, falla o vence su reserva, la Noblex puede producir un episodio de respaldo con un proceso de dibujo y un hilo de codificación. Los dos equipos usan la misma resolución y las mismas voces. Las reservas son exclusivas. El objetivo se ajusta en `TARGET` de `control.py`.

La cola de reels07 admite las ediciones 07 y 08. Es independiente del SQLite del publicador anterior. Un candidato es un MP4 que pasó la validación técnica con su PNG y su ficha JSON. La revisión editorial es manual. El estudio programa envíos aprobados por red y conserva las métricas. Funciona sin abrir puertos adicionales, guardar contraseñas ni llamar a una API de IA. El catálogo tiene 66 bloques. Al agotarse, el sistema espera que se amplíe el catálogo.

## Motor 08 y voces locales

El formato predeterminado es vertical de 1080 × 1920 a 30 fps. Las pistas arrancan a los 0, 2 y 4 segundos. La primera pregunta está visible desde el primer cuadro y la voz entra a los 45 ms. La respuesta aparece a los 6,8 segundos. El último cuadro retoma la pose inicial. Las fichas incluyen guion, orden de las pistas y voz para identificar cada mezcla.

El motor usa WAV de [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) generados en el escritorio. La Noblex reproduce esas líneas con música y efectos sintetizados localmente. El render no necesita cargar el modelo. Con el paquete que ya incluye `voices/`, podés probarlo con los siguientes comandos desde la carpeta de este README.

```bash
export WAC_VOICES="$PWD/voices"
python3 engine/generate.py --all --plan | python3 engine/voice_bank.py --check
python3 engine/generate.py --block magma_block --voice kokoro --out /tmp/magma-con-voz
python3 engine/generate.py --block magma_block --voice off --out /tmp/magma-sin-voz
python3 engine/generate.py --block magma_block --classic --out /tmp/magma-original
```

Cada destino debe estar libre. `--voice auto` busca las cuatro líneas en `WAC_VOICES` o en `~/.local/share/whatamicraft07/voices`. Si falta una, la toma completa queda instrumental. `--voice kokoro` exige todas las voces. El controlador usa este modo estricto si tiene instalado el banco. `--classic` conserva el formato anterior de 14 segundos.

### Regenerar las voces en el escritorio

Para un checkout sin audio, descargá la [versión multilingüe 1.0 de Kokoro para sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-multi-lang-v1_0.tar.bz2) y prepará el banco una sola vez. Guardá el modelo y el entorno de Python fuera del repositorio. El siguiente ejemplo supone que el archivo está en `~/Downloads`. El hash corresponde a la versión probada.

```bash
set -euo pipefail
tts="$HOME/.local/opt/whatamicraft07/tts"
mkdir -p "$tts"
archive="$HOME/Downloads/kokoro-multi-lang-v1_0.tar.bz2"
echo "60703707bc05ccd48d60e1eb723f38b07d6e474795a0b6a588d7220400e0f7a4  $archive" | sha256sum -c -
tar -xjf "$archive" -C "$tts"
python3 -m venv "$tts/venv"
"$tts/venv/bin/python" -m pip install sherpa-onnx==1.13.8 numpy
export WAC_VOICES="$HOME/.local/share/whatamicraft07/voices"
bash runtime.sh python3 engine/generate.py --all --plan |
  "$tts/venv/bin/python" engine/voice_bank.py --model "$tts/kokoro-multi-lang-v1_0"
```

Para instalar el banco en los dos equipos después de generarlo o descomprimirlo, dejá `WAC_VOICES` apuntando a la carpeta de origen y ajustá `destino`. Se copian únicamente las líneas que usa el catálogo. Los cambios de texto tienen un identificador nuevo y se pueden regenerar sin rehacer el resto del banco.

```bash
destino=usuario@equipo
exportdir=$(mktemp -d)
bash runtime.sh python3 engine/generate.py --all --plan |
  python3 engine/voice_bank.py --check --export "$exportdir/voices"
mkdir -p "$HOME/.local/share/whatamicraft07/voices"
cp "$exportdir"/voices/*.wav "$HOME/.local/share/whatamicraft07/voices/"
tar -C "$exportdir" -cf - voices |
  ssh -oStrictHostKeyChecking=yes "$destino" 'umask 077 && mkdir -p ~/.local/share/whatamicraft07 && tar -xf - -C ~/.local/share/whatamicraft07'
```

Al recibir una ficha narrada, el controlador genera también una mezcla instrumental. FFmpeg copia los cuadros sin recodificarlos. Se validan los dos archivos antes de ofrecer el reel. En **Publicaciones → Inventario → Ver** podés alternar las mezclas y, si se conservó una toma de 14 segundos, verla también. **Usar en el inventario** cambia la selección para ese bloque. El estudio bloquea el cambio si ya hay un envío registrado y rechaza la programación desde una vista previa desactualizada. Al archivar se conservan juntas todas las versiones.

## Instalación desde el escritorio

Usá Linux con systemd de usuario en ambas máquinas y un destino SSH ya conocido y verificado. Desde esta carpeta ejecutá el siguiente comando, cambiando el destino y la ruta del lote descomprimido. Omití la ruta si querés empezar vacío. El lote contiene archivos WhatAmICraft-*.mp4, .png y .json del motor 07 u 08, todos al mismo nivel.

```bash
bash deploy.sh usuario@equipo /ruta/al/lote
```

El script comparte una conexión SSH de tu sesión. En Debian o Ubuntu, si falta alguna dependencia, APT calcula qué paquetes necesita el equipo, los descarga de los repositorios configurados y dpkg-deb los extrae en ~/.local/opt/whatamicraft07. La primera descarga requiere red y espacio libre. El script usa Python del sistema y valida NumPy, Cairo, FFmpeg, ffprobe y Lato antes de activar la versión nueva. Funciona sin sudo y deja intactas las claves SSH y la instalación global de Python.

El controlador intenta habilitar linger para seguir activo cuando se cierre la última sesión de la Noblex. Si aparece un aviso de linger desactivado, el temporizador funciona mientras haya una sesión abierta de ese usuario y puede detenerse al salir. Confirmalo en la Noblex con `loginctl show-user "$USER" -p Linger`. Con autenticación por contraseña, si se corta la conexión o reiniciás el escritorio, ejecutá de nuevo el siguiente comando en el escritorio.

```bash
bash ~/.local/opt/whatamicraft07/current/connect.sh usuario@equipo
```

Para actualizar, repetí deploy.sh desde el checkout actualizado. El script prepara directorios release independientes y cambia el enlace current. Los datos viven fuera del código. Una segunda importación omite los bloques conocidos, incluidos los descartados y publicados. El despliegue del estudio es independiente del workflow de producción anterior.

## Operación en la Noblex

```bash
cd ~/.local/opt/whatamicraft07/current
python3 control.py status
python3 control.py pause
python3 control.py resume
# Solo después de haberlo publicado o descartado, elegí una acción
python3 control.py mark emerald_block published
python3 control.py mark copper_block rejected
```

Los archivos están en ~/.local/share/whatamicraft07/ready/ID. Para copiar uno al escritorio usá por ejemplo `scp -r usuario@equipo:.local/share/whatamicraft07/ready/emerald_block .`. Los cambios de estado mueven el directorio a published o rejected y evitan repetir el bloque. Las carpetas incompletas se excluyen del conteo y se pueden marcar rejected. La pausa frena reservas nuevas. Los trabajos iniciados terminan antes del cambio de equipo. Tras perder contacto una reserva de escritorio vence en 20 minutos, una local en dos horas. No se aceptan entregas tardías. Se requieren 512 MiB libres para iniciar una reserva.

En cada equipo consultá `systemctl --user list-timers 'whatamicraft07-*'`. Para ver el registro o desactivar la automatización usá los siguientes comandos con el rol adecuado.

```bash
rol=noblex  # desktop en el escritorio
journalctl --user -u "whatamicraft07-$rol.service" -n 40
systemctl --user disable --now "whatamicraft07-$rol.timer"
```

## Pruebas locales

Se usan Python 3.11 o posterior, NumPy, Cairo, Lato, FFmpeg con libx264 y ffprobe. La generación y las pruebas de medios corren sin conexión. La base knowledge.json contiene relaciones extraídas de la última versión oficial (release) de Minecraft Java Edition y puede actualizarse automáticamente con `python3 engine/knowledge.py --sync` (usando `version_manifest_v2.json` de Mojang, sin snapshots). El dibujo y el sonido son procedurales.

```bash
python3 -m unittest -v test_control test_social
(cd engine && python3 -m unittest discover)
export WAC_DATA="$(mktemp -d)"
python3 control.py local
python3 control.py status
python3 -c 'import control,sys; control.desktop([sys.executable,"control.py"],control.catalog())'
python3 control.py status
unset WAC_DATA
```

La última prueba simula el transporte con un proceso local. Para verificar un despliegue real, comprobá ambos timers, el estado de la cola en la Noblex y el registro del servicio de escritorio después de un ciclo.


## Estudio y publicación

El despliegue instala whatamicraft07-social.service en la Noblex. Ejecutá `bash panel.sh usuario@equipo` en el escritorio para reconectar el acceso SSH y abrir el panel. Solo escucha en 127.0.0.1:8767. No compartas el enlace de inicio ni el contenido de studio.key. El acceso del navegador queda limitado a la pestaña. El servicio de la mini PC usa SQLite y sigue trabajando aunque el escritorio esté apagado.

La primera instalación deja los envíos en pausa. Las actualizaciones conservan la pausa elegida y los datos. El instalador no importa claves ni agendas del publicador anterior. Para usar el nuevo estudio, configurá las cuentas en el panel y revisá que la agenda anterior esté detenida. Cuando tengas todo listo, revisá los horarios pendientes y elegí Reanudar en Publicaciones.

Si necesitás una migración manual, en la mini PC detené el servicio con `systemctl --user stop whatamicraft07-social.service`, ejecutá desde el directorio current `bash runtime.sh python3 social.py import-config /ruta/al/proyecto` y volvé a iniciarlo con `systemctl --user start whatamicraft07-social.service`. La importación conserva los campos ya configurados en el estudio.

1. En Cuentas verificá la identidad de cada destino. Si falta autorización, ingresá en el panel los tokens ya emitidos por la aplicación del proveedor. Los valores quedan en accounts.json con permisos de usuario. No hay asistente de alta OAuth ni renovación automática de credenciales de Meta.
2. Para una publicación previa, elegí Ver publicaciones y vinculá el video al bloque que corresponda. Confirmá el horario real y los likes propios. No hay asociación automática por título. Las mediciones anteriores al alta requieren carga manual. El archivo opcional indicado en WAC_SEED agrega una medición inicial sin subir el video.
3. Programá un reel por vez. Podés seleccionar varias redes verificadas, revisar la vista previa y confirmar el texto y la fecha de Buenos Aires. La cola se ejecuta automáticamente. No se envía todo el inventario por defecto. Después de confirmar todos los destinos automáticos de un bloque, el archivo pasa al historial y se libera su lugar para renderizar. Para destinos cargados a mano usá Archivar cuando termines.
4. La pausa detiene nuevos envíos y confirmaciones, pero no retira publicaciones ya enviadas. Revisá en la plataforma cualquier intento interrumpido o vencido antes de reintentar. Un resultado incierto queda en revisión. El identificador del contenedor o transferencia puede diferir del identificador público.
5. Se toma una lectura por hora durante las primeras 76 horas y luego una por día para los ID vinculados. Los cortes de 24 y 72 horas admiten hasta dos horas de demora y no inventan datos históricos. El CSV exporta todas las lecturas del filtro de red. Los likes ajenos son el total informado menos los propios registrados.

### Navegación y API local

Abrí las secciones en la pestaña que iniciaste con el enlace del panel. Cada vista tiene su propio GET y POST autenticado. Todos los cambios requieren el origen local y las acciones válidas de cada sección.

| Vista | Endpoint | Acciones |
| --- | --- | --- |
| /metricas | `/api/metricas` | `sync`, `latest` |
| /publicaciones | `/api/publicaciones` | `schedule`, `pause`, `cancel`, `retry`, `link`, `retire`, `edition`, `reset_inbox` |
| /cuentas | `/api/cuentas` | `probe`, `connect`, `recent` |

`/state` y `/action` mantienen operativas las pestañas abiertas antes de actualizar. El panel nuevo usa rutas independientes. **Consultar último reel** devuelve el último reel de Instagram. Solo guarda la medición si el identificador y la cuenta ya están vinculados. Con cero vistas, el panel y el CSV excluyen el tiempo medio y la omisión. Para evaluar la voz, compará distintos reels de igual duración y audiencia a la misma edad. Cada reel con omisión conocida pesa lo mismo en la media.

Al guardar o verificar una cuenta, el estudio comprueba de solo lectura la identidad, la coincidencia exacta del ID y los permisos de lectura, publicación y métricas en las cuatro redes antes de reemplazar la configuración o dar la cuenta por verificada (sin subir archivos de prueba). Los errores de red transitorios permiten un reintento de consulta. Nunca se repite automáticamente una carga o publicación de resultado incierto. Los borradores de TikTok entregados a la bandeja que no se publicaron se pueden restablecer desde la agenda. Se conserva cualquier registro que tenga métricas, esté publicado o ya haya cambiado de estado.

### Permisos y límites

- Instagram profesional con Facebook Login usa carga local, token de página, ID de Instagram o de su página vinculada y permisos instagram_basic, instagram_content_publish, instagram_manage_insights y pages_read_engagement. Con Instagram Login usá los permisos instagram_business_basic, instagram_business_content_publish e instagram_business_manage_insights y una base HTTPS que sirva el MP4 por nombre. El estudio no sirve archivos a Meta.
- Facebook requiere el ID y el token de la página con permisos pages_manage_posts, pages_read_engagement y read_insights para la consulta de métricas.
- YouTube requiere las API Data y Analytics y un refresh token para youtube.upload, youtube.readonly e yt-analytics.readonly. Los envíos solicitan visibilidad pública. Si el proveedor restringe la publicación a privada, el panel pide revisión. Ante `invalid_grant`, renová el permiso y actualizá el token desde Cuentas. Verificá el canal original y revisá el envío antes de reintentar.
- TikTok usa la API REST v2 de Zernio. Conectá TikTok en tu perfil de Zernio y pegá la clave en **Cuentas → TikTok → Configurar**. Si la clave permite ver varias cuentas de TikTok, ingresá el ID de la que querés usar. El estudio sube el MP4 al enviar el borrador y confirma su entrega en la bandeja de TikTok. Completá la publicación en la app y vinculá el ID público para sincronizar sus métricas mediante Zernio. Para datos de una cuenta vinculada antes del cambio, volvé a vincular el mismo video desde la cuenta verificada en Zernio.
- No guardes tokens, datos de rendimiento reales ni copias de la base en Git. El estudio no detiene otros publicadores del equipo ni modifica Docker.

Pruebas sin publicar con `python3 -m unittest test_control test_social`. Diagnóstico del servicio con `journalctl --user -u whatamicraft07-social.service -n 40`. Usá `systemctl --user disable --now whatamicraft07-social.service` para detener el estudio.
