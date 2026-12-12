# WhatAmICraft 07 en dos equipos

La Noblex guarda la cola y los archivos. Con cero candidatos genera un único reel a baja prioridad con un proceso de dibujo, un hilo de codificación y límites de CPU y memoria. Con entre uno y seis candidatos, el escritorio pide una reserva por SSH y devuelve el resultado a la Noblex. Con siete o más, ambos esperan. El límite se ajusta en TARGET de control.py. Cada equipo comprueba la cola dos minutos después de terminar su trabajo anterior.

La cola es exclusiva de la versión 07. No consulta el SQLite del sistema anterior ni Instagram. Un candidato es un MP4 que pasó la validación técnica con su PNG y su ficha JSON. La revisión editorial y la publicación son manuales. Funciona sin abrir puertos adicionales, guardar contraseñas ni llamar a una API de IA. El catálogo tiene 66 bloques. Al agotarse, el sistema espera que se amplíe el catálogo.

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

Para actualizar, repetí deploy.sh desde el checkout actualizado. El script prepara directorios release independientes y cambia el enlace current. Los datos viven fuera del código. Una segunda importación omite los bloques conocidos, incluidos los descartados y publicados. No hay despliegue desde el workflow de producción anterior.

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
