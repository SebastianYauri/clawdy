# Clawdy en el reloj (Xiaomi / Redmi con HyperOS)

Clawdy sigue haciendo su trabajo en la PC, y el reloj solo muestra lo que la PC le pasa. Hay
tres piezas, y cada reloj usa las que puede:

| Pieza | Qué hace | Para qué relojes |
|---|---|---|
| **App Clawdy** ([vela/](vela/README.md)) | Los 3 anillos **en vivo** (5 h, semanal, semanal por modelo; verde, amarillo desde 70 %, rojo desde 90 %), lo que hace Claude Code con Clawdy animado, y **vibra** cuando termina, pide permiso o un anillo cambia de color. | Relojes con Xiaomi Vela que aceptan quick apps y pueden pedir datos por red. |
| **Avisos de Clawdy** (sección 1) | La PC manda un aviso a la app Clawdy del celular y el reloj **vibra** y lo muestra: *Claude terminó*, *Claude te necesita*, *Sesión al 80 %*, con tu uso real. | **Cualquier** reloj o banda que muestre las notificaciones del celular. |
| **Esfera Clawdy** (sección 2) | Clawdy y los 3 anillos como esfera, con hora, fecha y batería. Los anillos son un medidor fijo. | Redmi Watch 5 Lite (el formato de esfera es de ese modelo). |

## ¿Qué funciona en mi reloj?

| Reloj | Pantalla | App Clawdy | Avisos | Esfera |
|---|---|---|---|---|
| Xiaomi Watch S1 Pro | redonda 480×480 | ✅ | ✅ | – |
| Xiaomi Watch S3, S4, S4 Sport | redonda 466×466 | ✅ | ✅ | – |
| Xiaomi Watch S5 | redonda 480×480 | ✅ | ✅ | – |
| Redmi Watch 5 | rectangular 432×514 | ✅ | ✅ | – |
| Redmi Watch 6 | rectangular | ✅ | ✅ | – |
| Xiaomi Watch H1 | redonda 466×466 | ⚠️ sin confirmar | ✅ | – |
| Smart Band 8 Pro, Band 9 Pro | rectangular 336×480 | ⏳ falta la app puente | ✅ | – |
| Smart Band 9 | alargada 192×490 | ⏳ falta la app puente | ✅ | – |
| Smart Band 10 | alargada 212×520 | ⏳ falta la app puente | ✅ | – |
| Redmi Watch 4 | rectangular | ⏳ falta la app puente | ✅ | – |
| Redmi Watch 5 Lite / Active y otros sin Vela | – | ❌ no instalan apps | ✅ | ✅ (5 Lite) |

- **✅ App:** según la documentación de Xiaomi, estos modelos tienen `system.fetch`, así que el
  reloj puede pedirle los datos a Clawdy por la red.
- **⚠️ H1:** está en la tabla de pantallas de Xiaomi, pero no aparece en la tabla de `fetch`.
- **⏳ Bandas y Redmi Watch 4:** corren Vela, pero no tienen `fetch`. Su único canal es
  `system.interconnect`, que necesita una app Android hecha a medida, firmada con el mismo
  certificado que la quick app. La quick app ya escucha ese canal y la interfaz de banda
  alargada ya está hecha. Lo que falta es esa **app puente Android**, y con iPhone no hay forma.
- **❌ Sin Vela:** Xiaomi no deja instalar nada en estos relojes. Les quedan los avisos y, en el
  Redmi Watch 5 Lite, la esfera.

```
App:     PC (Clawdy, servidor en tu WiFi) ◀──HTTP── reloj (vía el celular) cada 3 s
Avisos:  PC (Clawdy) ──HTTPS──▶ ntfy ──▶ celular (app Clawdy) ──Mi Fitness──▶ reloj (vibra)
Esfera:  PC ── Mi Create ──▶ esfera .bin ──Gadgetbridge──▶ reloj (una sola vez)
```

![La app en reloj redondo, rectangular, banda pro y banda alargada](vela/preview.png)

---

## 1. Avisos en el reloj (lo que vibra)

Para el usuario son 3 pasos:

1. **En la PC**, abre el menú de Clawdy → **Ajustes → Conectar el reloj…**. Aparece una ventana
   con dos códigos QR.
2. **En el celular (Android)**:
   - escanea con la cámara el **código chico** para descargar la app **Clawdy** e instálala;
   - después escanea el **código grande** y ábrelo con Clawdy.

   El celular queda vinculado, el reloj vibra para confirmarlo y la ventana de la PC muestra
   *✓ Celular conectado*. Si la cámara no abre el enlace, escribe en la app el código que
   aparece debajo del QR.
3. **En Mi Fitness** (o la app de tu reloj): **Notificaciones de apps** → activa **Clawdy**.

La app también muestra a **Clawdy animado con las 3 barritas en vivo**, como en la PC, siempre
que el celular esté en el mismo WiFi que la PC.

Desde ahí, mientras Clawdy esté abierto en la PC, el reloj vibra con:

- **Claude terminó.** Solo si la tarea duró más de lo que elegiste en **Avisar si la tarea
  tarda más de**: 30 s, 1, 2 o 5 min.
- **Claude te necesita**, cuando pide permiso.
- **Sesión al 80 %** y **al 95 %**, una vez por cada ventana de uso.

Cada aviso trae tu uso: `5h 72% · sem 40% · Opus 55%`.

La app Android está en [`android/`](../android). GitHub Actions la compila y publica
`Clawdy-android.apk` en cada versión. Por dentro, la PC le pasa los avisos al celular a través
de [ntfy](https://ntfy.sh), en un tema privado y difícil de adivinar. El usuario no ve ntfy ni
tiene que configurarlo. Si ya usas la app ntfy suscrita a ese mismo tema, también sigue
funcionando.

Otros comandos:

```powershell
python clawdy.py --watch-test
```

```powershell
python clawdy.py --watch-off
```

Por consola, sin la ventana: `python clawdy.py --watch-setup` muestra el tema. Con un servidor
ntfy propio, usa `python clawdy.py --watch-setup http://IP-de-tu-servidor:puerto`.

**Qué sale de tu PC:** solo el texto del aviso (título, nombre de la carpeta del proyecto, cuánto
tardó) y tus porcentajes de uso. No sale código ni conversaciones. Mientras el reloj no esté
configurado, no se envía nada.

---

## 2. La esfera de Clawdy (Redmi Watch 5 Lite)

![Esfera normal y versión oscura](face/preview.png)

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

## 3. La app Clawdy (relojes con Vela)

Cómo compilarla e instalarla está en [vela/README.md](vela/README.md).
