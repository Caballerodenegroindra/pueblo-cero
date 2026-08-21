# Poné acá tu personaje

El juego busca el archivo **`personaje.glb`** en esta carpeta. Si no está, usa
una figura generada con código que sirve para probar pero no es lo que querés.

También sirve un `.vrm` renombrado a `.glb` (un .vrm es un .glb con extras).

## De dónde sacar uno, sin problemas de derechos

**VRoid Studio** — gratis, para Windows y Mac. Creás tu propio personaje anime
en un rato moviendo controles: cara, pelo, ropa, colores. Exportás `.vrm` y es
tuyo. Es lo que más recomiendo: queda a tu gusto y nadie te puede reclamar nada.

**Booth.pm** y **VRoid Hub** — miles de modelos `.vrm`, muchos gratuitos.
Revisá la licencia de cada uno antes de usarlo en algo público.

**Sketchfab** — filtrá por "Downloadable" y licencia CC0.

## Animaciones

Si el modelo no trae animaciones, el personaje se va a deslizar sin mover las
piernas. Se arregla con **Mixamo** (gratis, de Adobe): subís el modelo, elegís
"Walk" e "Idle", y descargás con las animaciones incluidas.

El juego busca clips cuyo nombre contenga `walk` o `idle` y mezcla entre los dos
según si el personaje se está moviendo.

## Sobre usar personajes existentes

Meter a Hatsune Miku o cualquier personaje con dueño en un juego que después se
publica es problema del que lo publica. Para probar entre amigos no pasa nada;
si el juego crece, un personaje propio hecho en VRoid evita el tema por completo.

## Si el archivo pesa demasiado para GitHub

GitHub no deja subir por la web archivos de más de 25 MB, y los modelos VRM
suelen pesar entre 15 y 40 MB casi todo en texturas.

En la raíz del proyecto está `achicar_modelo.py`, que las reduce sin tocar la
malla ni el esqueleto:

```bash
python3 achicar_modelo.py modelo-original.glb personaje.glb
```

Con el modelo que vino incluido bajó de 20,6 MB a 9,8 MB — más de la mitad—
sin diferencia visible en un teléfono. Las texturas de 2048 píxeles se
reducen a 512, que ya es más de lo que la pantalla puede mostrar en un
personaje del tamaño de un pulgar.

Necesita Python con Pillow: `pip install pillow`
