# App Clawdy para relojes Xiaomi con HyperOS (Vela JS)

Es una quick app de Xiaomi Vela. Muestra los 3 anillos de uso, lo que está haciendo Claude Code
con Clawdy animado, y **vibra**:

- **corto** cuando Claude termina;
- **largo** cuando pide permiso o cuando un anillo pasa a amarillo (70 %) o a rojo (90 %).

![Reloj redondo, rectangular, banda pro y banda alargada](preview.png)

Esta imagen es un boceto hecho con Pillow. Para ver cómo queda de verdad, usa el simulador de
AIoT-IDE.

## Cómo funciona

```
Clawdy (PC)  ── servidor en tu WiFi: GET http://IP-de-la-PC:47647/clawdy?k=CLAVE ──▶  JSON
     ▲                                                                                  │
     └──────────── el reloj pregunta cada 3 s (system.fetch, por el celular) ◀─────────┘
```

La PC responde algo así:

```json
{"v":1,"state":"building","done":1795975560,"ask":0,"ask_text":null,"where":"clawdy",
 "rings":[{"k":"5h","pct":72,"reset":"4h 19m"},{"k":"sem","pct":41},{"k":"Opus","pct":93}],"lang":"es"}
```

- **Una sola interfaz para todas las pantallas.** La app se dibuja sobre 480 de ancho
  (`designWidth`), lee la forma de la pantalla con `device.getInfo()` y elige el diseño:
  - **redonda** (S1 Pro, S3, S4, S5, H1): Clawdy dentro de los anillos;
  - **rectangular** (Redmi Watch 5/6, Band 8 Pro/9 Pro): igual, con el proyecto y el tiempo
    hasta el reinicio debajo;
  - **alargada** (Band 9/10): Clawdy arriba y tres barras.
- **Estados de Clawdy:** pensando, escribiendo, ejecutando, leyendo, subagentes, compactando,
  te necesita, error, terminó, esperando, sin conexión. Cada uno tiene su animación en
  `src/common/clawdy/`; se generan con `tools/make_sprites.py`.
- **Solo con la app abierta.** Vela no deja que una quick app siga pidiendo datos en segundo
  plano, así que solo vibra mientras está en pantalla. Para que vibre siempre, usa también los
  **avisos de ntfy** ([../README.md](../README.md), sección 1).

## Compilar e instalar

### 1. En la PC

```powershell
python clawdy.py --watch-app watch/vela
```

Este comando:

1. activa el servidor de Clawdy;
2. elige una clave;
3. escribe la dirección en `watch/vela/src/config.js`.

Luego abre Clawdy desde el repo (`python clawdy.py`) y déjalo abierto. La primera vez, Windows
te va a preguntar si dejas que Python use la red: acepta para **redes privadas**.

> Si tu PC tiene varias redes (VPN como Radmin o Hamachi), el comando te muestra las otras
> direcciones. Elige la del WiFi de tu casa con `--ip`, por ejemplo
> `python clawdy.py --watch-app watch/vela --ip 192.168.1.20`.
> Si cambia la IP de tu PC, vuelve a correr el comando y a instalar la app. Conviene reservarle
> una IP fija en el router.

### 2. Compilar la app (.rpk)

1. Instala **AIoT-IDE**, el editor oficial de Xiaomi para Vela:
   https://iot.mi.com/vela/quickapp/en/tools/
2. Abre la carpeta `watch/vela` en AIoT-IDE. La primera vez, en una terminal dentro de esa
   carpeta, instala las dependencias:
   ```powershell
   npm install
   ```
3. Prueba la app en el **simulador** de AIoT-IDE, en redondo, rectangular y banda.
4. Usa **Build → Package**, o el comando:
   ```powershell
   npm run release
   ```
   Te queda un `.rpk` en `watch/vela/dist/`.

Para revisar la lógica sin reloj (y, con la URL, leer a Clawdy en vivo):

```powershell
node watch/vela/tools/test_logic.mjs
```

### 3. Instalarla en el reloj

Xiaomi no tiene tienda abierta para apps de terceros, así que hay dos caminos:

- **Oficial:** el menú de desarrollador de Mi Fitness (**Perfil → Acerca de → Debug →
  Third-Party Apps →** escribir el paquete `com.clawdy.watch` **→ Install third app →** elegir
  el `.rpk`). Xiaomi lo habilita para desarrolladores registrados.
- **Comunidad (Android, firmware internacional):**
  [xiaomi-band-development](https://github.com/mhdbaselar/xiaomi-band-development).
  Instala el `.rpk` usando ADB y el menú oculto de Mi Fitness. No es oficial y puede dejar de
  funcionar con una actualización de Mi Fitness.

Si reinstalas, desinstala primero la versión anterior del reloj.

### 4. Si dice "Sin conexión"

- ¿Clawdy está abierto en la PC y `python clawdy.py --watch-app` mostró una dirección?
- ¿El celular está en el **mismo WiFi** que la PC, y Mi Fitness conectado al reloj?
- Abre la dirección en el navegador del celular. Si ves el JSON, la red está bien. Si no, el
  firewall de Windows está bloqueando el puerto 47647.

## Lo que todavía no está probado

- La app no se compiló todavía con aiot-toolkit ni se probó en un reloj real. Los anillos,
  las imágenes y los tamaños hay que revisarlos en el simulador de AIoT-IDE y ajustarlos.
- No sé si el `fetch` del reloj llega a la red de tu casa a través del celular. Es lo primero
  que hay que comprobar en un reloj real.
- Bandas sin `fetch` (Band 8 Pro, 9, 9 Pro, 10) y Redmi Watch 4: la app ya escucha
  `system.interconnect` (si `config.js` no tiene URL), pero falta la **app puente Android**.
  Esa app tendría que recibir el JSON de la PC y pasárselo al reloj, con el mismo nombre de
  paquete y el mismo certificado que esta quick app. Ver la
  [documentación de interconnect](https://iot.mi.com/vela/quickapp/en/features/network/interconnect.html).
