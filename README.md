# Pueblo Cero — servidor

Prototipo multijugador. El servidor sirve el juego y reparte las posiciones de
quienes están conectados.

## Probar en tu computadora

```bash
npm install
npm start
```

Abrí `http://localhost:3000`. Para probar de a dos sin otra persona, abrí una
segunda pestaña en incógnito.

## Subir a Railway

1. Subí esta carpeta a un repositorio de GitHub.
2. En railway.com: **New Project** → **Deploy from GitHub repo** → elegí el repo.
3. Railway detecta Node solo y corre `npm start`. No hay variables que cargar:
   el puerto lo toma de `PORT`, que Railway define por su cuenta.
4. En **Settings → Networking**, si no hay dominio público, tocá
   **Generate Domain**.

El enlace que te da Railway es el que compartís. Cualquiera lo abre desde el
celular, sin instalar nada.

Para comprobar que está vivo sin abrir el juego: `TU-DOMINIO/salud`

## Vegetación

Los árboles son modelos de verdad, del **Ultimate Stylized Nature Pack** de
Quaternius (licencia CC0). Están en `public/modelos/naturaleza/` como archivos
FBX, que Three.js carga directamente sin necesidad de convertirlos.

Hay cinco especies y cinco variantes de cada una, en tamaños muy distintos. La
siembra —dónde va cada planta— la decide el código antes de que lleguen los
modelos, así el bosque es siempre el mismo aunque la descarga tarde.

Para sumar otra especie del paquete original: se copia el `.fbx` a esa carpeta
y se agrega una línea en `ARCHIVOS_NATURALEZA`, indicando el prefijo de sus
modelos y qué altura debe tener en metros.

## Ajustes

El engranaje de arriba a la derecha abre un panel con dos controles:

- **Distancia de cámara** — de 2,5 a 12. Lejos se entiende mejor el entorno,
  cerca se ve mejor el propio personaje.
- **Sensibilidad al mirar** — para pantallas y pulgares distintos.

Se guardan en el teléfono, así que no hay que reconfigurarlos cada vez.

## Terreno, agua y acciones

El personaje **se inclina con la pendiente**: se mide la altura del suelo
alrededor de sus pies y el cuerpo se orienta con esa inclinación. Antes sólo
copiaba la altura, así que bajaba las laderas como un ascensor.

En el agua hay dos etapas. Con poca profundidad **camina más lento**, con el
agua por las piernas. Pasado poco más de un metro **empieza a nadar**: el
cuerpo flota, se inclina hacia adelante y los brazos van al frente.

**Saltar**, **agacharse** y **tocar** están en los botones de abajo a la
derecha; en computadora, espacio, shift y la tecla E.

Saltar es en dos tiempos: el cuerpo flexiona para tomar impulso y recién
despega. Agacharse se mantiene mientras el botón esté apretado.

**Tocar** levanta el brazo hacia donde estás mirando y lo mantiene ahí mientras
sostengas el botón: mirando al techo el brazo sube, mirando al piso baja. Si lo
que querés tocar está fuera de alcance no llega, pero la intención se ve.

Las poses se suman al ciclo de caminata, así que se puede caminar agachado.

### Calibración automática de los huesos

Los modelos VRM no coinciden en hacia qué lado giran sus huesos: depende de
cómo los orientó quien hizo el modelo. Adivinarlo salió mal —los brazos
quedaban apuntando al cielo y las rodillas doblaban al revés—, así que ahora el
juego lo **mide** al cargar: prueba cada opción, mira dónde termina la mano o
el pie, y se queda con la que corresponde.

Es más código que poner un número, pero funciona con cualquier modelo VRM en
vez de con uno solo.

Los demás jugadores ven todo esto: saltos, agachadas y nado viajan por la red.

## Probar la lógica del servidor

```bash
node test-servidor.js
```

Conecta jugadores falsos y comprueba nombres, topes, entradas, salidas y datos
basura. No necesita red.

```bash
node test-fisica.js
```

Comprueba el salto, las dos etapas del agua y la inclinación del terreno con
las mismas fórmulas del juego.

```bash
node test-siembra.js
```

Comprueba que ninguna planta caiga dentro del agua ni encima del pueblo, y que
haya variedad de especies, variantes y tamaños.

```bash
node test-poses.js
```

Comprueba el impulso antes del salto, que el gesto de tocar siempre termine
—aunque se machaque el botón— y que el agachado sea simétrico.

```bash
npm test
```

Corre las cinco pruebas seguidas.

## Qué hace y qué no

El servidor **reparte** posiciones: no simula el mundo ni valida el movimiento.
Para un prototipo entre conocidos alcanza, pero significa que alguien podría
trucar su posición. Cuando el juego tenga economía y robos, el servidor tiene
que pasar a decidir él dónde está cada uno.

## Personajes

Viene con el modelo **Libby_free** de *rurune* ya instalado en
`public/modelos/personaje.glb`.

Leé `public/modelos/LICENCIA.md`: **no permite uso comercial**. Sirve para
probar, pero si el juego alguna vez cobra dinero hay que cambiarlo.

Para reemplazarlo, se pisa ese archivo con otro `.glb` o `.vrm` y listo. En
`public/modelos/LEEME.md` está de dónde bajar otros.

### Animación

El modelo no trae animaciones grabadas, así que el juego **le mueve los huesos**
directamente. No hace falta Mixamo ni ningún archivo extra.

Funciona porque los modelos VRM traen un mapa de huesos con nombres estándar
—`hips`, `leftUpperArm`, `rightUpperLeg`— que apuntan a los huesos reales del
esqueleto. El juego lee ese mapa y arma un ciclo de caminata rotándolos.

Como el mapa es parte del estándar VRM, esto sirve con **cualquier** modelo VRM
que pongas, no sólo con el que viene.

Lo que hace el ciclo: piernas alternadas, rodillas que sólo doblan hacia atrás,
brazos al revés que las piernas, cadera que sube una vez por paso, torso que
gira al lado contrario de la cadera, y respiración cuando está quieto.
