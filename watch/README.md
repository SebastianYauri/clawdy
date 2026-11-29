# Clawdy en el reloj (Redmi Watch 5 Lite)

El Redmi Watch 5 Lite **no puede instalar apps** (no usa Xiaomi Vela, solo acepta esferas y
muestra las notificaciones del celular). Por eso Clawdy llega al reloj de dos formas:

| Parte | Qué hace | Se actualiza |
|---|---|---|
| **Esfera Clawdy** | Clawdy dentro de los 3 anillos (5 h, semanal, semanal por modelo), hora, fecha y batería. También hay una versión oscura para la noche o la pantalla siempre encendida. | Los anillos son un **medidor fijo** (verde hasta 70 %, amarillo hasta 90 %, rojo después). La hora, la fecha y la batería sí cambian. |
| **Avisos de Clawdy** | La PC manda un aviso al celular por [ntfy](https://ntfy.sh) y el reloj **vibra** y lo muestra: *Claude terminó*, *Claude te necesita (permiso)*, *Sesión (5h) al 80 %*. Cada aviso trae tu uso real: `5h 72% · sem 40% · Opus 55%`. | En vivo, mientras Clawdy esté abierto en la PC. |

![Esfera normal y versión oscura](face/preview.png)

```
PC (Clawdy) ──HTTPS──▶ ntfy ──▶ celular (app ntfy) ──Mi Fitness──▶ reloj (vibra)
PC ── Mi Create ──▶ esfera .bin ──Gadgetbridge──▶ reloj (una sola vez)
```

---

## 1. Avisos en el reloj (lo que vibra)

Necesitas este código de Clawdy (la rama `watch-companion`) corriendo en la PC. El Clawdy que
tienes instalado todavía no lo trae: hasta que salga en una versión, ciérralo y ábrelo desde
esta carpeta.

1. **En la PC**, desde la carpeta del repo:
   ```powershell
   python clawdy.py --watch-setup
   ```
   Te muestra un **tema** del tipo `clawdy-AbC123…` y manda un aviso de prueba. El tema es
   tu "contraseña": cualquiera que lo conozca puede leer tus avisos, así que no lo compartas.
2. **En el celular (Android)**: instala **ntfy** (Play Store o F-Droid), toca **+** y suscríbete
   al tema (servidor `https://ntfy.sh`). Debería llegarte el aviso *Clawdy está en tu muñeca*.
   En los ajustes de ntfy, activa la **entrega instantánea** para que los avisos lleguen sin
   demora, y quítale a ntfy la optimización de batería de Android.
3. **En Mi Fitness**: Dispositivo → **Notificaciones de apps** → activa **ntfy**. Desde ahí, el
   reloj vibra con cada aviso.
4. Abre Clawdy desde el repo (`python clawdy.py`). En su menú deja activadas **Avisar al
   terminar** y **Avisar cerca del límite**, porque el reloj recibe esos mismos avisos.
   - *Claude terminó* solo llega si la tarea duró más que lo que elegiste en **Avisar si la
     tarea tarda más de** (30 s, 1, 2 o 5 min).
   - Los avisos de límite saltan al **80 %** y al **95 %**, una vez por cada ventana de uso.

Otros comandos:

```powershell
python clawdy.py --watch-test
```

```powershell
python clawdy.py --watch-off
```

**Sin pasar por internet:** si tienes tu propio servidor ntfy, usa
`python clawdy.py --watch-setup http://IP-de-tu-servidor:puerto`.

**Qué sale de tu PC:** solo el texto del aviso (título, nombre de la carpeta del proyecto, cuánto
tardó) y tus porcentajes de uso. No sale código ni conversaciones. Mientras el reloj no esté
configurado, no se envía nada.

---

## 2. La esfera de Clawdy

### Generarla

Necesitas Python con Pillow (`pip install pillow`).

```powershell
python watch/face/make_clawdy_face.py
```

```powershell
python watch/face/make_clawdy_face.py --aod
```

Cada comando crea un proyecto de Mi Create en `watch/face/build/Clawdy/` (o en `Clawdy_AOD/`)
con su `preview.png`. Usa `--lang en` si quieres los días en inglés.

### Compilarla con Mi Create (Windows)

1. Instala **Mi Create** desde https://github.com/ooflet/Mi-Create/releases.
2. Si al compilar te sale un error: descarga `EasyFace_Gen2_CompilerV….zip` de
   https://github.com/m0tral/EasyFace/releases, renombra su `Compiler.exe` a `compile.exe` y
   reemplaza con él el de la carpeta `compiler` de Mi Create.
3. Abre Mi Create **como administrador**, abre `watch/face/build/Clawdy/Clawdy.fprj`,
   revisa que el dispositivo sea **Redmi Watch 5 Lite** y pulsa **Build**.
   Otra opción: `python watch/face/make_clawdy_face.py --compile`.
4. Te queda un `Clawdy.face`. Cámbiale el nombre a `Clawdy.bin` (con `--compile` ya sale el `.bin`).

### Instalarla en el reloj (Android + Gadgetbridge)

Xiaomi no deja subir esferas propias con Mi Fitness, así que se usa **Gadgetbridge** (gratis,
de F-Droid). Para conectarse, Gadgetbridge necesita la *clave de autenticación* de tu reloj,
y esa clave la sacas tú:

1. En Mi Fitness: **Perfil → Acerca de** y toca el ícono varias veces. Se crea un zip en
   `Download/wearablelog`. Ábrelo, busca `token=` en `Transfer.device.log` y copia los 32
   caracteres que siguen.
   (Otra forma: [Xiaomi-cloud-tokens-extractor](https://github.com/PiotrMachowski/Xiaomi-cloud-tokens-extractor).)
2. Sincroniza Mi Fitness, luego **fuerza su detención** y desactiva su inicio automático. Así no
   se pelea con Gadgetbridge por el Bluetooth. No desvincules el reloj de Mi Fitness.
3. En Gadgetbridge, agrega el reloj. Mantén presionado **Redmi Watch 5 Lite** → **Clave de
   autenticación** → escribe `0x` seguido de los 32 caracteres.
4. Copia `Clawdy.bin` al celular. En Gadgetbridge abre **⋮ → Instalador de archivos**, elige
   `Clawdy.bin` y pulsa **Instalar**.
5. Vuelve a activar el inicio automático de Mi Fitness y sincroniza. La esfera aparece en el
   reloj junto a las demás.

### Pantalla siempre encendida (modo suspendido)

Activa la pantalla siempre encendida en el reloj: **Ajustes → Pantalla → Pantalla siempre
encendida**. Xiaomi muestra el AOD de la esfera si la esfera trae uno, y si no, muestra el AOD
predeterminado.

- **Lo seguro:** instala también **Clawdy_AOD** (oscura, gasta menos batería) y úsala como
  esfera de noche.
- **Para probar:** en Mi Create abre `Clawdy.fprj`, usa **Quick AOD** y elige las imágenes de
  `Clawdy_AOD/images`. Todavía no está comprobado que este reloj respete un AOD hecho así.
  Si no lo hace, el reloj muestra su AOD de siempre.

### Límites que conviene saber

- Las reglas de la esfera vienen de quienes ya hicieron esferas para este reloj
  ([n35tef/redmi-watch5lite-claude-faces](https://github.com/n35tef/redmi-watch5lite-claude-faces)):
  - máximo 14 elementos (esta usa 6);
  - imágenes PNG de 8 bits (paleta);
  - listas de números con 11 imágenes;
  - sin animaciones, porque hacen que el reloj se reinicie. Por eso Clawdy queda quieto en la esfera.
- Si el reloj se reinicia al poner la esfera, suele ser por una imagen concreta: cambia un poco
  algún color en el script y vuelve a generarla.
- Los anillos no pueden mostrar tu uso real. Ninguna esfera de este reloj recibe datos de afuera,
  solo de sus propios sensores. El uso real llega con los avisos.

## ¿Y con otro reloj?

Los relojes Xiaomi con **Vela** que aceptan quick apps (Watch S3, S4, S5, S1 Pro, Redmi Watch 5
y 6, el normal, no el Lite) sí pueden tener una app con los anillos en vivo y Clawdy animado.
Leería el uso desde la PC con `system.fetch` por la red local. Eso todavía no está hecho; queda
como siguiente paso si cambias de reloj. Los avisos de la sección 1 funcionan con **cualquier**
reloj que muestre las notificaciones del celular.
