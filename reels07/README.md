# WhatAmICraft 07 en dos equipos

La Noblex guarda la cola y los archivos. Con cero candidatos genera un único reel a baja prioridad con un proceso de dibujo, un hilo de codificación y límites de CPU y memoria. Con entre uno y seis candidatos, el escritorio pide una reserva por SSH y devuelve el resultado a la Noblex. Con siete o más, ambos esperan. El límite se ajusta en TARGET de control.py. Cada equipo comprueba la cola dos minutos después de terminar su trabajo anterior.

La cola es exclusiva de la versión 07. No consulta el SQLite del sistema anterior ni Instagram. Un candidato es un MP4 que pasó la validación técnica con su PNG y su ficha JSON. La revisión editorial es manual. El estudio programa envíos aprobados por red y conserva las métricas. Funciona sin abrir puertos adicionales, guardar contraseñas ni llamar a una API de IA. El catálogo tiene 66 bloques. Al agotarse, el sistema espera que se amplíe el catálogo.

## Instalación desde el escritorio

Usá Linux con systemd de usuario en ambas máquinas y un destino SSH ya conocido y verificado. Desde esta carpeta ejecutá el siguiente comando, cambiando el destino y la ruta del lote descomprimido. Omití la ruta si querés empezar vacío. El lote contiene archivos WhatAmICraft-*.mp4, .png y .json del motor 07, todos al mismo nivel.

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

Se usan Python 3.11 o posterior, NumPy, Cairo, Lato, FFmpeg con libx264 y ffprobe. La generación y las pruebas de medios corren sin conexión. La base knowledge.json contiene relaciones de Java Edition 26.1.2. knowledge.py permite reconstruirla desde un cliente local. El dibujo y el sonido son procedurales.

```bash
python3 -m unittest -v test_control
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

### Permisos y límites

- Instagram profesional con Facebook Login usa carga local, token de página, ID de Instagram y permisos instagram_basic, instagram_content_publish, instagram_manage_insights y pages_read_engagement. Con Instagram Login usá los permisos instagram_business_basic, instagram_business_content_publish e instagram_business_manage_insights y una base HTTPS que sirva el MP4 por nombre. El estudio no sirve archivos a Meta.
- Facebook requiere el ID y el token de la página con permisos pages_manage_posts, pages_read_engagement y read_insights para la consulta de métricas.
- YouTube requiere las API Data y Analytics y un refresh token para youtube.upload, youtube.readonly e yt-analytics.readonly. Los envíos solicitan visibilidad pública. Si el proveedor restringe la publicación a privada, el panel pide revisión. Ante `invalid_grant`, renová el permiso y actualizá el token desde Cuentas. Verificá el canal original y revisá el envío antes de reintentar.
- TikTok usa la API REST v2 de Zernio. Conectá TikTok en tu perfil de Zernio y pegá la clave en **Cuentas → TikTok → Configurar**. Si la clave permite ver varias cuentas de TikTok, ingresá el ID de la que querés usar. El estudio sube el MP4 al enviar el borrador y confirma su entrega en la bandeja de TikTok. Completá la publicación en la app y vinculá el ID público para sincronizar sus métricas mediante Zernio. Para datos de una cuenta vinculada antes del cambio, volvé a vincular el mismo video desde la cuenta verificada en Zernio.
- No guardes tokens, datos de rendimiento reales ni copias de la base en Git. El estudio no detiene otros publicadores del equipo ni modifica Docker.

Pruebas sin publicar con `python3 -m unittest test_control test_social`. Diagnóstico del servicio con `journalctl --user -u whatamicraft07-social.service -n 40`. Usá `systemctl --user disable --now whatamicraft07-social.service` para detener el estudio.
