#!/usr/bin/env python3
"""
Achica un modelo .glb reduciendo sus texturas.

El modelo venía con texturas de 2048x2048. Para un personaje que se ve del
tamaño de un pulgar en la pantalla de un teléfono, eso es tirar megabytes:
512 píxeles ya son más de los que la pantalla puede mostrar.

Además trae una imagen "Thumbnail" de 2 MB que es la vista previa que usan las
galerías de modelos — no se dibuja nunca dentro del juego.

Qué NO toca: la malla, el esqueleto ni los materiales. Sólo se reemplazan los
píxeles de las imágenes y se recalculan las posiciones dentro del archivo.
"""

import struct
import json
import io
import sys
from PIL import Image

ENTRADA = sys.argv[1]
SALIDA = sys.argv[2]
MAX_LADO = 512          # tope para cualquier textura
MAX_MINIATURA = 64      # la vista previa no se dibuja: basta con que exista


def leer_glb(ruta):
    d = open(ruta, 'rb').read()
    magia, version, total = struct.unpack('<III', d[:12])
    assert magia == 0x46546C67, 'no es un archivo glb'

    largo_json, tipo_json = struct.unpack('<II', d[12:20])
    js = json.loads(d[20:20 + largo_json].decode('utf8'))

    inicio_bin = 20 + largo_json
    largo_bin, tipo_bin = struct.unpack('<II', d[inicio_bin:inicio_bin + 8])
    binario = d[inicio_bin + 8:inicio_bin + 8 + largo_bin]
    return js, binario


def comprimir_imagen(datos, es_miniatura):
    """Devuelve (bytes, mimeType) o None si conviene dejarla como está."""
    try:
        img = Image.open(io.BytesIO(datos))
        img.load()
    except Exception:
        return None

    tope = MAX_MINIATURA if es_miniatura else MAX_LADO
    ancho, alto = img.size

    if max(ancho, alto) > tope:
        k = tope / max(ancho, alto)
        # LANCZOS: al achicar tanto, un remuestreo pobre deja la textura con
        # bordes dentados que en el personaje se ven como suciedad.
        img = img.resize((max(1, int(ancho * k)), max(1, int(alto * k))), Image.LANCZOS)

    salida = io.BytesIO()
    tiene_alfa = img.mode in ('RGBA', 'LA') or 'transparency' in img.info

    if tiene_alfa:
        # Con transparencia hay que quedarse en PNG: el JPEG no la soporta y
        # el pelo y las pestañas dependen de ella para recortarse.
        img.convert('RGBA').save(salida, 'PNG', optimize=True)
        mime = 'image/png'
    else:
        img.convert('RGB').save(salida, 'JPEG', quality=88, optimize=True)
        mime = 'image/jpeg'

    nuevos = salida.getvalue()
    # Si el "arreglo" engorda el archivo, se deja el original.
    return (nuevos, mime) if len(nuevos) < len(datos) else None


def main():
    js, binario = leer_glb(ENTRADA)

    imagenes = js.get('images', [])
    de_imagen = {}
    for i, im in enumerate(imagenes):
        if 'bufferView' in im:
            de_imagen[im['bufferView']] = i

    reemplazos = {}
    ahorro = 0
    print('Reduciendo texturas...')
    for indice_bv, indice_img in de_imagen.items():
        bv = js['bufferViews'][indice_bv]
        datos = binario[bv['byteOffset']:bv['byteOffset'] + bv['byteLength']]
        nombre = imagenes[indice_img].get('name', '')

        r = comprimir_imagen(datos, nombre.lower().startswith('thumbnail'))
        if r is None:
            continue

        nuevos, mime = r
        reemplazos[indice_bv] = nuevos
        imagenes[indice_img]['mimeType'] = mime
        ahorro += len(datos) - len(nuevos)
        print('  %-30s %6d KB -> %5d KB' % (nombre[:30], len(datos) // 1024, len(nuevos) // 1024))

    # Reconstruir el binario. Se recorren las vistas en su orden original y se
    # anota la posición nueva de cada una: los índices no cambian, así que los
    # accesores y las mallas siguen apuntando a lo mismo.
    salida = bytearray()
    for i, bv in enumerate(js['bufferViews']):
        datos = reemplazos.get(i)
        if datos is None:
            datos = binario[bv['byteOffset']:bv['byteOffset'] + bv['byteLength']]

        # Alineación a 4 bytes: glTF lo exige y, si falta, algunos lectores
        # devuelven basura en vez de fallar, que es peor.
        while len(salida) % 4:
            salida.append(0)

        bv['byteOffset'] = len(salida)
        bv['byteLength'] = len(datos)
        salida.extend(datos)

    while len(salida) % 4:
        salida.append(0)

    js['buffers'][0]['byteLength'] = len(salida)
    js['buffers'][0].pop('uri', None)

    texto = json.dumps(js, separators=(',', ':')).encode('utf8')
    while len(texto) % 4:
        texto += b' '

    total = 12 + 8 + len(texto) + 8 + len(salida)
    with open(SALIDA, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(texto), 0x4E4F534A))
        f.write(texto)
        f.write(struct.pack('<II', len(salida), 0x004E4942))
        f.write(salida)

    import os
    antes = os.path.getsize(ENTRADA)
    despues = os.path.getsize(SALIDA)
    print('\nantes:   %.2f MB' % (antes / 1024 / 1024))
    print('después: %.2f MB  (%.0f%% menos)' % (despues / 1024 / 1024, 100 * (1 - despues / antes)))


main()
