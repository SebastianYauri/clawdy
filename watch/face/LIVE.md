# Clawdy Live en el Redmi Watch 5 Lite (experimental)

Clawdy **se mueve** con el segundero, la línea de arriba dice **qué está haciendo Claude** y hay
**3 barritas** con tus porcentajes (5 h, semanal y por modelo), en verde, amarillo y rojo.

![Clawdy Live](preview_live.png)

## Cómo llega el dato a un reloj que no instala apps

```
PC (Clawdy) ──ntfy──▶ app Clawdy (celular) ──"clima"──▶ Gadgetbridge ──Bluetooth──▶ esfera Clawdy Live
```

La esfera lee el **clima**, y la app Clawdy le pasa el uso disfrazado de clima:

| La esfera lee | Lo que en realidad es |
|---|---|
| temperatura | % de la sesión de 5 h |
| máxima del día | % semanal |
| mínima del día | % semanal del modelo |
| ícono del clima | lo que hace Claude: pensando, ejecutando, te necesita… |

Por eso el reloj tiene que estar conectado con **Gadgetbridge** y no con Mi Fitness:
**Mi Fitness no deja que otra app le ponga el clima**.

## La prueba (una sola vez)

**En el celular:**

1. Instala la **app Clawdy nueva**: el `.apk` que GitHub compila en el PR.
2. Saca la **clave de tu reloj**: en Mi Fitness → **Perfil → Acerca de**, toca el ícono varias
   veces. Se crea un zip en `Download/wearablelog`. Ábrelo, busca `token=` en
   `Transfer.device.log` y copia los 32 caracteres que siguen.
3. Instala **Gadgetbridge** desde F-Droid y agrega el reloj. Mantén presionado **Redmi Watch 5
   Lite** → **Clave de autenticación** → escribe `0x` seguido de esos 32 caracteres.
   Antes, en Ajustes → Apps, **fuerza la detención de Mi Fitness**.

**En la PC:**

4. Instala **Mi Create** (https://github.com/ooflet/Mi-Create/releases). Después corre:
   ```powershell
   python watch/face/make_clawdy_live.py --compile
   ```
   Así obtienes `watch/face/build/Clawdy_Live/output/Clawdy_Live.bin`. Si da error, abre el
   `.fprj` en Mi Create y pulsa **Build**.

**De nuevo en el celular:**

5. Pasa `Clawdy_Live.bin` al celular. En Gadgetbridge abre **⋮ → Instalador de archivos**,
   elige el archivo y pulsa **Instalar**. Pon esa esfera en el reloj.

**La prueba en sí:**

6. Manda un clima falso desde la PC:
   ```powershell
   python clawdy.py --watch-weather 72 41 93 building
   ```
   En unos segundos el reloj debería mostrar **EJECUTANDO** y las barras en **72 / 41 / 93**.
   La app Clawdy también lo muestra en su pantalla, junto a ⌚.

## Qué mirar y qué hacer si falla

| Si… | Entonces… |
|---|---|
| Clawdy se mueve cada segundo | ✅ la animación funciona |
| Clawdy está quieto | El reloj no redibuja por segundo: queda una pose fija por estado |
| La barra de 5 h y su número cambian | ✅ el "clima" llega |
| Solo la de 5 h cambia; SEM y MOD quedan en 0 | Tu reloj no tiene máxima/mínima: usa `--safe` |
| La línea de arriba no cambia con el estado | El ícono del clima no llega: hay que buscar otro canal |
| El reloj se reinicia al poner la esfera | Prueba `make_clawdy_live.py --safe`. Si sigue, cambia un color y recompila: este reloj rechaza algunas imágenes sin motivo claro |

Estados que puedes probar con `--watch-weather`: `idle`, `thinking`, `typing`, `building`,
`reading`, `groove`, `juggling`, `sweeping`, `notification`, `error`, `happy` y `offline`.

Cuando la prueba funcione, falta un paso: que Clawdy en la PC mande el clima solo cada vez que
cambie el estado o el uso.
