# Del botón al video

Una generación termina en **revisión humana**, nunca publicada. El flujo tiene dos disparadores: la tarea programada de OpenClaw y el botón o comando de Telegram. Ambos convergen en la misma tubería de producción.

## Recorrido completo

El diagrama resume cómo se produce un video en producción, desde el disparo hasta la decisión humana. Cada paso indica en lenguaje simple qué pasa y, en letra chica, qué función o archivo lo hace.

<div class="wac-flow">
<svg viewBox="0 0 980 1876" role="img" aria-labelledby="flow-title flow-desc" xmlns="http://www.w3.org/2000/svg" font-family="system-ui, -apple-system, 'Segoe UI', sans-serif">
  <title id="flow-title">Cómo nace un video de WhatAmICraft</title>
  <desc id="flow-desc">Flujo completo explicado con modelos de IA por paso: disparadores, pedido editorial con tope de pendientes, guion escrito por openai/gpt-6.3-astra, con fallback a acp-antigravity/gemini-4-neon en high y luego a opencode/deepseek-v4.1-flash-free en pensamiento máximo avisando explícitamente, voz de Alex con caché o ElevenLabs eleven_v4, render determinista en la Lenovo, título y descripción, bandeja de revisión, aviso por Telegram y decisión humana final.</desc>
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0 0 L10 5 L0 10 z" fill="#006d60"/>
    </marker>
    <marker id="arrow-warn" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0 0 L10 5 L0 10 z" fill="#a36a00"/>
    </marker>
  </defs>

  <!-- Encabezado -->
  <rect x="80" y="20" width="880" height="68" rx="11" fill="#112d37"/>
  <text x="520" y="47" text-anchor="middle" fill="#ffffff" font-size="17" font-weight="700">Cómo nace un video de WhatAmICraft</text>
  <text x="520" y="69" text-anchor="middle" fill="#83e1cc" font-size="12.5">Estado observado al 17/12/2026 · incluye modelos de IA por paso · nada se publica automáticamente</text>
  <line x1="380" y1="88" x2="380" y2="110" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Disparadores -->
  <rect x="80" y="112" width="600" height="86" rx="11" fill="#112d37"/>
  <text x="104" y="136" fill="#83e1cc" font-size="11.5" font-weight="700" letter-spacing="1">DISPARADORES</text>
  <text x="104" y="157" fill="#ffffff" font-size="13.5">1. Tarea automática diaria a las 10:00 ART (OpenClaw)</text>
  <text x="104" y="176" fill="#ffffff" font-size="13.5">2. Pedido manual desde Telegram: /generar [bloque] o el menú</text>
  <line x1="380" y1="198" x2="380" y2="220" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Pedido editorial -->
  <rect x="80" y="222" width="600" height="128" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="246" fill="#112d37" font-size="14.5" font-weight="700">1 · Pedido editorial: una orden de trabajo temporal</text>
  <text x="104" y="267" fill="#112d37" font-size="13">El sistema elige un bloque no usado y entrega sus 3 hechos verificados.</text>
  <text x="104" y="287" fill="#112d37" font-size="13">Es solo el permiso para escribir el guion: no es el guion ni una aprobación.</text>
  <text x="104" y="307" fill="#526c75" font-size="11.5" font-weight="700">SIN IA · selección de bloque y tope de pendientes determinísticos</text>
  <text x="104" y="326" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">editorial brief → ID + editorial/&lt;id&gt;/brief.json · válido 60 min</text>
  <line x1="380" y1="350" x2="380" y2="370" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Decisión max_pending -->
  <polygon points="380,372 540,420 380,468 220,420" fill="#fff6dc" stroke="#d4b25f" stroke-width="1.5"/>
  <text x="380" y="412" text-anchor="middle" fill="#5b4300" font-size="13.5" font-weight="700">¿Ya hay 3 videos</text>
  <text x="380" y="430" text-anchor="middle" fill="#5b4300" font-size="13.5" font-weight="700">esperando revisión?</text>
  <text x="380" y="447" text-anchor="middle" fill="#7a5c10" font-size="10.5">tope max_pending (producción: 3)</text>

  <!-- Rama sí -->
  <line x1="540" y1="420" x2="708" y2="420" stroke="#a36a00" stroke-width="2" stroke-dasharray="6 4" marker-end="url(#arrow-warn)"/>
  <rect x="710" y="372" width="250" height="96" rx="11" fill="#fff6dc" stroke="#ebdbad"/>
  <text x="730" y="396" fill="#5b4300" font-size="13.5" font-weight="700">SÍ → SE FRENA</text>
  <text x="730" y="417" fill="#5b4300" font-size="12.5">no se genera nada</text>
  <text x="730" y="436" fill="#5b4300" font-size="12">devuelve skipped_max_pending</text>
  <text x="730" y="454" fill="#7a5c10" font-size="11.5">no gasta voz ni render</text>

  <!-- No -->
  <text x="392" y="485" fill="#006d60" font-size="12" font-weight="700">No</text>
  <line x1="380" y1="468" x2="380" y2="488" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Guion -->
  <rect x="80" y="490" width="600" height="196" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="514" fill="#112d37" font-size="14.5" font-weight="700">2 · Guion: tres pistas escritas por el agente</text>
  <text x="104" y="535" fill="#112d37" font-size="13">El agente escribe una pista en inglés por cada hecho,</text>
  <text x="104" y="554" fill="#112d37" font-size="13">de la más difícil (3 puntos) a la más fácil (1 punto).</text>
  <text x="104" y="573" fill="#112d37" font-size="13">Se valida que sean cortas, sin spoilers, sin repetirse y con buen ritmo.</text>
  <text x="104" y="596" fill="#006d60" font-size="11.5" font-weight="700">IA · 1) openai/gpt-6.3-astra → escribe las 3 pistas</text>
  <text x="104" y="614" fill="#006d60" font-size="11.5" font-weight="700">si falla → 2) acp-antigravity/gemini-4-neon (thinking high)</text>
  <text x="104" y="632" fill="#8a5a00" font-size="11.5" font-weight="700">si también falla → 3) opencode/deepseek-v4.1-flash-free (pensamiento máximo)</text>
  <rect x="100" y="643" width="560" height="22" rx="5" fill="#fff6dc" stroke="#ebdbad"/>
  <text x="110" y="659" fill="#5b4300" font-size="11.5" font-weight="700">⚠ SI SE USA EL FALLBACK 3: avisar explícitamente que se usó DeepSeek/OpenCode</text>
  <text x="104" y="678" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">editorial check ID → editorial produce ID (una sola vez)</text>

  <!-- Modelos IA (referencia) -->
  <rect x="710" y="486" width="250" height="200" rx="11" fill="#eef4fb" stroke="#cddcef"/>
  <text x="730" y="510" fill="#1d3a5f" font-size="13.5" font-weight="700">Modelos IA del guion</text>
  <text x="730" y="530" fill="#1d3a5f" font-size="11">• 1) openai/gpt-6.3-astra</text>
  <text x="730" y="546" fill="#1d3a5f" font-size="11">• 2) acp-antigravity/gemini-4-neon</text>
  <text x="730" y="561" fill="#1d3a5f" font-size="11">  (thinking high)</text>
  <text x="730" y="577" fill="#1d3a5f" font-size="11">• 3) opencode/</text>
  <text x="730" y="592" fill="#1d3a5f" font-size="11">  deepseek-v4.1-flash-free</text>
  <text x="730" y="607" fill="#1d3a5f" font-size="11">  (pensamiento máximo)</text>
  <text x="730" y="626" fill="#8a5a00" font-size="10.8" font-weight="700">⚠ Al usar el fallback 3:</text>
  <text x="730" y="641" fill="#8a5a00" font-size="10.8" font-weight="700">avisar explícitamente.</text>
  <text x="730" y="660" fill="#1d3a5f" font-size="11">• Voz: ElevenLabs eleven_v4</text>
  <text x="730" y="674" fill="#1d3a5f" font-size="11">  (Alex) · solo si falta caché</text>

  <!-- Voz: panel con decisiones -->
  <rect x="80" y="714" width="880" height="410" rx="11" fill="#f7fbfa" stroke="#cfe1db"/>
  <text x="104" y="740" fill="#112d37" font-size="14.5" font-weight="700">3 · Voz de Alex</text>
  <line x1="380" y1="686" x2="380" y2="768" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Decisión 1: caché -->
  <polygon points="380,772 530,814 380,856 230,814" fill="#fff6dc" stroke="#d4b25f" stroke-width="1.5"/>
  <text x="380" y="810" text-anchor="middle" fill="#5b4300" font-size="13" font-weight="700">¿La voz ya está</text>
  <text x="380" y="828" text-anchor="middle" fill="#5b4300" font-size="13" font-weight="700">en la caché local?</text>

  <!-- Sí caché -->
  <text x="543" y="806" fill="#006d60" font-size="12" font-weight="700">Sí</text>
  <line x1="530" y1="814" x2="576" y2="814" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <rect x="580" y="774" width="350" height="80" rx="11" fill="#eef7f4" stroke="#cde3dc"/>
  <text x="600" y="798" fill="#112d37" font-size="13.5" font-weight="700">SÍ → usa la voz guardada</text>
  <text x="600" y="818" fill="#112d37" font-size="12.5">caché local · costo cero</text>
  <text x="600" y="836" fill="#526c75" font-size="11.5">sin IA de voz · no llama a ElevenLabs</text>

  <!-- No caché → Decisión 2: allow_tts -->
  <text x="392" y="876" fill="#006d60" font-size="12" font-weight="700">No</text>
  <line x1="380" y1="856" x2="380" y2="894" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <polygon points="380,898 530,940 380,982 230,940" fill="#fff6dc" stroke="#d4b25f" stroke-width="1.5"/>
  <text x="380" y="936" text-anchor="middle" fill="#5b4300" font-size="13" font-weight="700">¿allow_tts está</text>
  <text x="380" y="954" text-anchor="middle" fill="#5b4300" font-size="13" font-weight="700">permitido?</text>

  <!-- Sí ElevenLabs -->
  <text x="543" y="932" fill="#006d60" font-size="12" font-weight="700">Sí</text>
  <line x1="530" y1="940" x2="576" y2="940" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <rect x="580" y="892" width="350" height="96" rx="11" fill="#eef7f4" stroke="#cde3dc"/>
  <text x="600" y="916" fill="#112d37" font-size="13.5" font-weight="700">SÍ → pide la voz a ElevenLabs</text>
  <text x="600" y="935" fill="#006d60" font-size="11.5" font-weight="700">IA de voz · ElevenLabs eleven_v4 (voz Alex)</text>
  <text x="600" y="953" fill="#112d37" font-size="12.5">sintetiza el audio y consume créditos</text>
  <text x="600" y="970" fill="#526c75" font-size="11.5">guarda la toma en la caché local</text>

  <!-- No allow_tts -->
  <text x="392" y="1002" fill="#006d60" font-size="12" font-weight="700">No</text>
  <line x1="380" y1="982" x2="380" y2="1010" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <rect x="210" y="1012" width="340" height="58" rx="11" fill="#fff6dc" stroke="#ebdbad"/>
  <text x="380" y="1035" text-anchor="middle" fill="#5b4300" font-size="13.5" font-weight="700">NO → sigue sin voz</text>
  <text x="380" y="1054" text-anchor="middle" fill="#7a5c10" font-size="11.5">sin IA de voz · render instrumental</text>

  <text x="600" y="1030" fill="#526c75" font-size="11.5">Los tres caminos se juntan</text>
  <text x="600" y="1046" fill="#526c75" font-size="11.5">y siguen hacia el render.</text>

  <!-- Convergencia de los tres caminos de voz -->
  <line x1="930" y1="814" x2="944" y2="814" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="930" y1="940" x2="944" y2="940" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="380" y1="1070" x2="380" y2="1097" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="946" y1="814" x2="946" y2="1100" stroke="#006d60" stroke-width="2"/>
  <line x1="946" y1="1100" x2="382" y2="1100" stroke="#006d60" stroke-width="2"/>
  <circle cx="946" cy="1100" r="3.5" fill="#006d60"/>
  <circle cx="380" cy="1100" r="3.5" fill="#006d60"/>
  <line x1="380" y1="1100" x2="380" y2="1148" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Render -->
  <rect x="80" y="1150" width="600" height="136" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="1174" fill="#112d37" font-size="14.5" font-weight="700">4 · Render del video</text>
  <text x="104" y="1195" fill="#112d37" font-size="13">Se arma el video con intro, remate, portada y variante elegidos.</text>
  <text x="104" y="1214" fill="#112d37" font-size="13">La mini PC envía el trabajo por SSH a la Lenovo y recibe</text>
  <text x="104" y="1233" fill="#112d37" font-size="13">el video, la portada y la ficha.</text>
  <text x="104" y="1253" fill="#526c75" font-size="11.5" font-weight="700">SIN IA · motor determinista offline (Cairo + FFmpeg) en la Lenovo</text>
  <text x="104" y="1273" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">resultado: .mp4 + .png + .json · dev suma .source.zip y hoja de contacto</text>
  <line x1="380" y1="1286" x2="380" y2="1308" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Nota render -->
  <rect x="710" y="1152" width="250" height="110" rx="11" fill="#eef7f4" stroke="#cde3dc"/>
  <text x="730" y="1176" fill="#112d37" font-size="13.5" font-weight="700">Render en la Lenovo</text>
  <text x="730" y="1197" fill="#112d37" font-size="12">Si la Lenovo no responde,</text>
  <text x="730" y="1216" fill="#112d37" font-size="12">el render falla. El fallback</text>
  <text x="730" y="1235" fill="#112d37" font-size="12">local está desactivado (0).</text>
  <text x="730" y="1248" fill="#526c75" font-size="11.5">No se publica nada por este fallo.</text>

  <!-- Copy -->
  <rect x="80" y="1310" width="600" height="134" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="1334" fill="#112d37" font-size="14.5" font-weight="700">5 · Título y descripción para redes</text>
  <text x="104" y="1355" fill="#112d37" font-size="13">Se generan título y descripción sin spoilers y sin repetir publicaciones recientes.</text>
  <text x="104" y="1374" fill="#112d37" font-size="13">Si la IA falla, se usa un texto de respaldo: el video ya está listo.</text>
  <text x="104" y="1394" fill="#006d60" font-size="11.5" font-weight="700">IA · agente diario: openai/gpt-6.3-astra → redacta título y descripción</text>
  <text x="104" y="1412" fill="#006d60" font-size="11.5">copy_gen directo usa openai/gpt-6-luna · si la IA falla, respaldo determinista</text>
  <text x="104" y="1431" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">copy_gen save → copy.json</text>
  <line x1="380" y1="1444" x2="380" y2="1466" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Revisión -->
  <rect x="80" y="1468" width="600" height="124" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="1492" fill="#112d37" font-size="14.5" font-weight="700">6 · Bandeja de revisión (aún NO publicado)</text>
  <text x="104" y="1513" fill="#112d37" font-size="13">El video queda en una carpeta privada con su huella digital (SHA-256)</text>
  <text x="104" y="1532" fill="#112d37" font-size="13">y sus datos. El bloque se marca como usado para no volver a generarlo.</text>
  <text x="104" y="1552" fill="#526c75" font-size="11.5" font-weight="700">SIN IA · guardado, hash y marcado de bloque usados son determinísticos</text>
  <text x="104" y="1572" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">pending_review/&lt;bloque&gt;/ + review.json</text>
  <line x1="380" y1="1592" x2="380" y2="1614" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Telegram -->
  <rect x="80" y="1616" width="600" height="118" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="104" y="1640" fill="#112d37" font-size="14.5" font-weight="700">7 · Aviso por Telegram</text>
  <text x="104" y="1661" fill="#112d37" font-size="13">El bot manda el video y botones a la persona a cargo:</text>
  <text x="104" y="1680" fill="#112d37" font-size="13">aprobar, guardar en inventario, rechazar, pedir cambios o regenerar.</text>
  <text x="104" y="1700" fill="#526c75" font-size="11.5" font-weight="700">SIN IA · el bot solo envía mensajes y botones</text>
  <text x="104" y="1720" fill="#526c75" font-size="12" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">telegram_bot send-pending</text>
  <line x1="380" y1="1734" x2="380" y2="1756" stroke="#006d60" stroke-width="2" marker-end="url(#arrow)"/>

  <!-- Decisión humana -->
  <rect x="80" y="1758" width="600" height="80" rx="40" fill="#006d60"/>
  <text x="380" y="1783" text-anchor="middle" fill="#ffffff" font-size="14.5" font-weight="700">8 · Decisión humana</text>
  <text x="380" y="1803" text-anchor="middle" fill="#ffffff" font-size="12.5">Una persona elige en Telegram o Studio. Nada se publica ni se programa antes.</text>
  <text x="380" y="1821" text-anchor="middle" fill="#d8f3ec" font-size="11.5">Sin IA en la decisión · publicación se detalla en «Revisión y publicación»</text>

  <!-- Frenos -->
  <rect x="710" y="1468" width="250" height="164" rx="11" fill="#f2f8f6" stroke="#d6e4e0"/>
  <text x="730" y="1492" fill="#112d37" font-size="13.5" font-weight="700">Frenos automáticos</text>
  <text x="730" y="1513" fill="#112d37" font-size="12">• Tope de videos pendientes (3)</text>
  <text x="730" y="1532" fill="#112d37" font-size="12">• No repetir un bloque ya usado</text>
  <text x="730" y="1551" fill="#112d37" font-size="12">• Un pedido se ejecuta una vez</text>
  <text x="730" y="1570" fill="#112d37" font-size="12">• La ficha del catálogo no cambia</text>
  <text x="730" y="1589" fill="#112d37" font-size="12">• Validación antes de aprobar</text>
  <text x="730" y="1608" fill="#112d37" font-size="12">• Ningún agente aprueba ni publica</text>
  <text x="730" y="1622" fill="#526c75" font-size="10.5">detalle en la tabla siguiente</text>
</svg>
</div>

<p class="wac-flow-note">Diagrama del flujo observado en producción al 17/12/2026. El ID de <code>editorial brief</code> es un pedido temporal: <code>editorial produce</code> lo rechaza si pasaron más de 60 minutos desde <code>brief.json</code> (<code>created</code>) o si ya existe la marca <code>started</code>. No vence el bloque ni el video. La aprobación se describe en <a href="publicacion.html">Revisión y publicación</a>.</p>

## Reglas que frenan el flujo

| Control | Dónde actúa | Qué evita |
|---|---|---|
| `max_pending` (producción: 3) | `editorial.brief`, `editorial.run` y `auto_produce` | Acumular videos sin revisar y gastar voz/render de más |
| Bloque ya usado | `used_blocks()` mira intentos activos, `pending_review`, `ready`, `published`, `rejected` y `posts` | Repetir un bloque en otro carril |
| Pedido único | Archivo `started` y bloqueo en `editorial/<id>` | Ejecutar dos veces el mismo `produce` |
| Selección manual | `.daily-selection` con vencimiento de 600 s | Mezclar un pedido manual con la corrida programada |
| Sin publicación automática | El prompt diario prohíbe aprobar, programar y publicar; el agente solo envía a revisión | Que un error del agente publique |
| Validación de inventario | `inventory.validate` antes de `ready/` y antes de despachar | Publicar un MP4 incompleto, con ficha vieja o fuera de Standard |

## Producción frente a dev

- **Producción** conserva el pedido editorial y el resultado en `pending_review/`, pero el trabajo intermedio pesado puede vivir en un temporal. No se observó en el servicio activo la pantalla de historial de intentos ni la revisión por partes que sí están en dev.
- **Dev** agrega `attempts/<id>` con estado persistente, reintento por etapa y una CLI de reanudación: `python3 -m whatamicraft.studio.auto_produce --resume ID`. Esto no migra automáticamente los temporales de producción. Ver [Historial y fragmentos (dev)](fragmentos.md).

## Archivos que produce una corrida

En datos locales (`~/.local/share/whatamicraft`, o `WAC_DATA`):

- `pending_review/<bloque>/`: `WhatAmICraft-<bloque>.json`, `.png`, `.mp4`, `review.json`, `contact-sheet.png`, `copy.json` y, si aplica, `thumbnails/`.
- `ready/<bloque>/`: el trío movido al aprobarlo; es la cola de publicación y el archivo de respaldo del inventario.
- `published/<bloque>/`: archivo final cuando todas las redes registradas quedaron `live` y se retiró el bloque.
- `rejected/<bloque>[-timestamp]/`: pendiente descartado con `rejection.json` y motivo si se agregó.
- `editorial/<id>/`: pedido, guion aceptado y marca de inicio.
- `attempts/<id>/` (dev): estado del intento, guion, voces, renders y punto de control.

## Cómo diagnosticar una generación

Sin iniciar otra corrida:

- Mirar la cola pendiente y los rechazados en Studio o con consultas de [Persistencia](persistencia.md).
- Revisar los logs del servicio de Studio o del gateway de OpenClaw según dónde se disparó.
- Si falló el render remoto, empezar por [Lenovo no responde](incidentes.md#lenovo-no-responde).
- Si `editorial brief` devuelve `skipped_max_pending`, resolver primero los pendientes; no forzar `--force` sin decisión humana.
- Si el bloque ya existe en `pending_review`, no pisarlo con `stage_video`: usar el control de revisión o `expected_revision` según corresponda.
