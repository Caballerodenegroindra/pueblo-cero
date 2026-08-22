#!/usr/bin/env python3
"""
Convierte FBX binario a GLB.

Por qué existe: cargar FBX en el navegador necesita dos librerías externas
(FBXLoader y un descompresor), y una de las dos venía fallando en silencio.
Convertir de una vez elimina el problema de raíz — el juego pasa a usar
GLTFLoader, que es el mismo que ya carga el personaje sin problemas.

Efectos secundarios buenos: el archivo pesa menos y carga más rápido, porque
GLB guarda los datos listos para la tarjeta gráfica en vez de tener que
descomprimirlos y reordenarlos en cada visita.

Uso:
    python3 fbx_a_glb.py entrada.fbx salida.glb
"""

import struct
import zlib
import json
import sys
import math


# ── Lectura del FBX binario ───────────────────────────────────────────────

class Nodo:
    __slots__ = ('nombre', 'props', 'hijos')

    def __init__(self, nombre):
        self.nombre = nombre
        self.props = []
        self.hijos = []

    def hijo(self, nombre):
        for h in self.hijos:
            if h.nombre == nombre:
                return h
        return None

    def todos(self, nombre):
        return [h for h in self.hijos if h.nombre == nombre]


def leer_fbx(ruta):
    d = open(ruta, 'rb').read()
    if d[:20] != b'Kaydara FBX Binary  ':
        raise ValueError('no es un FBX binario')
    version = struct.unpack('<I', d[23:27])[0]
    # A partir de la versión 7500 los desplazamientos pasan de 4 a 8 bytes.
    ancho = 8 if version >= 7500 else 4
    formato = '<QQQ' if ancho == 8 else '<III'
    cabecera = 25 if ancho == 8 else 13

    raiz = Nodo('root')

    def leer_props(off, cuantas):
        props = []
        for _ in range(cuantas):
            t = chr(d[off]); off += 1
            if t == 'Y':
                props.append(struct.unpack('<h', d[off:off+2])[0]); off += 2
            elif t == 'C':
                props.append(d[off] != 0); off += 1
            elif t == 'I':
                props.append(struct.unpack('<i', d[off:off+4])[0]); off += 4
            elif t == 'F':
                props.append(struct.unpack('<f', d[off:off+4])[0]); off += 4
            elif t == 'D':
                props.append(struct.unpack('<d', d[off:off+8])[0]); off += 8
            elif t == 'L':
                props.append(struct.unpack('<q', d[off:off+8])[0]); off += 8
            elif t in ('S', 'R'):
                ln = struct.unpack('<I', d[off:off+4])[0]; off += 4
                props.append(d[off:off+ln]); off += ln
            elif t in ('f', 'd', 'l', 'i', 'b'):
                # Arreglo. Puede venir crudo o comprimido con zlib: acá está
                # justamente lo que el navegador no podía descomprimir.
                largo, codif, comp = struct.unpack('<III', d[off:off+12]); off += 12
                datos = d[off:off+comp]; off += comp
                if codif == 1:
                    datos = zlib.decompress(datos)
                tam = {'f': 4, 'd': 8, 'l': 8, 'i': 4, 'b': 1}[t]
                letra = {'f': 'f', 'd': 'd', 'l': 'q', 'i': 'i', 'b': 'b'}[t]
                props.append(list(struct.unpack('<%d%s' % (largo, letra), datos[:largo*tam])))
            else:
                raise ValueError('tipo de propiedad desconocido: ' + t)
        return props, off

    def leer_nodo(off, padre):
        fin, cuantas, _ = struct.unpack(formato, d[off:off+ancho*3])
        off += ancho * 3
        largoNombre = d[off]; off += 1
        if fin == 0:
            return off, False        # nodo vacío: fin de la lista
        nombre = d[off:off+largoNombre].decode('utf8', 'ignore'); off += largoNombre

        n = Nodo(nombre)
        n.props, off = leer_props(off, cuantas)
        padre.hijos.append(n)

        # Lo que sobra hasta `fin` son los hijos.
        while off < fin - cabecera:
            off, hubo = leer_nodo(off, n)
            if not hubo:
                break
        return fin, True

    off = 27
    while off < len(d) - cabecera:
        off, hubo = leer_nodo(off, raiz)
        if not hubo:
            break
    return raiz


# ── Extraer las mallas ────────────────────────────────────────────────────

def texto(v):
    return v.decode('utf8', 'ignore') if isinstance(v, bytes) else str(v)


def nombre_de(nodo):
    """Los nombres vienen como 'Modelo\\x00\\x01Model'. Interesa la primera parte."""
    if len(nodo.props) < 2:
        return ''
    return texto(nodo.props[1]).split('\x00')[0]


def propiedad(nodo, clave):
    p70 = nodo.hijo('Properties70')
    if not p70:
        return None
    for p in p70.todos('P'):
        if p.props and texto(p.props[0]) == clave:
            return p.props[4:]
    return None


def capa(geo, nombreCapa, nombreDatos, nombreIndice):
    """Lee una capa (normales, UV) resolviendo cómo está mapeada."""
    c = geo.hijo(nombreCapa)
    if not c:
        return None, None, None
    datos = c.hijo(nombreDatos)
    idx = c.hijo(nombreIndice)
    mapeo = c.hijo('MappingInformationType')
    referencia = c.hijo('ReferenceInformationType')
    return (datos.props[0] if datos else None,
            idx.props[0] if idx else None,
            (texto(mapeo.props[0]) if mapeo else '',
             texto(referencia.props[0]) if referencia else ''))


def convertir(entrada, salida):
    raiz = leer_fbx(entrada)
    objetos = raiz.hijo('Objects')
    conexiones = raiz.hijo('Connections')
    if not objetos:
        raise ValueError('el archivo no tiene Objects')

    geometrias, modelos, materiales, texturas, videos = {}, {}, {}, {}, {}

    for n in objetos.hijos:
        if not n.props:
            continue
        ident = n.props[0]
        if n.nombre == 'Geometry':
            geometrias[ident] = n
        elif n.nombre == 'Model':
            modelos[ident] = n
        elif n.nombre == 'Material':
            materiales[ident] = n
        elif n.nombre == 'Texture':
            texturas[ident] = n
        elif n.nombre == 'Video':
            videos[ident] = n

    # Conexiones en los dos sentidos: hace falta saber tanto los padres de algo
    # como sus hijos, según qué se esté buscando.
    padres, hijos = {}, {}
    for c in (conexiones.todos('C') if conexiones else []):
        if len(c.props) >= 3 and texto(c.props[0]) in ('OO', 'OP'):
            hijo, padre = c.props[1], c.props[2]
            padres.setdefault(hijo, []).append(padre)
            hijos.setdefault(padre, []).append(hijo)

    # Las imágenes vienen incrustadas dentro del propio FBX, en nodos Video.
    # Ignorarlas era la razón de que todo saliera blanco: los materiales del
    # archivo son grises, el color de verdad está en la textura.
    imagenes = {}          # id del Video -> bytes del PNG
    for ident, v in videos.items():
        c = v.hijo('Content')
        if c and c.props and isinstance(c.props[0], bytes) and len(c.props[0]) > 100:
            imagenes[ident] = c.props[0]

    def textura_de(identMat):
        """El PNG de color de un material, siguiendo Material -> Texture -> Video."""
        for identTex in hijos.get(identMat, []):
            if identTex not in texturas:
                continue
            nombre = nombre_de(texturas[identTex]).lower()
            # El mapa de normales no es el color: usarlo pintaría todo violeta.
            if 'normal' in nombre or 'bump' in nombre:
                continue
            for identVid in hijos.get(identTex, []):
                if identVid in imagenes:
                    return imagenes[identVid]
        return None

    piezas = []

    for identGeo, geo in geometrias.items():
        vertNodo = geo.hijo('Vertices')
        idxNodo = geo.hijo('PolygonVertexIndex')
        if not vertNodo or not idxNodo:
            continue

        vertices = vertNodo.props[0]
        indices = idxNodo.props[0]

        normales, idxNormales, modoNormales = capa(geo, 'LayerElementNormal', 'Normals', 'NormalsIndex')
        uvs, idxUV, modoUV = capa(geo, 'LayerElementUV', 'UV', 'UVIndex')

        # A qué material pertenece cada polígono. Los árboles traen dos:
        # corteza y hojas. Sin separarlos, el árbol entero sale de un color.
        lm = geo.hijo('LayerElementMaterial')
        porPoligono = None
        if lm:
            mats = lm.hijo('Materials')
            mapeo = lm.hijo('MappingInformationType')
            if mats and mapeo and texto(mapeo.props[0]) == 'ByPolygon':
                porPoligono = mats.props[0]

        nombre = 'Malla'
        transformacion = None
        identModelo = None
        for p in padres.get(identGeo, []):
            if p in modelos:
                nombre = nombre_de(modelos[p])
                transformacion = modelos[p]
                identModelo = p
                break

        # Los materiales del modelo, EN ORDEN: el índice por polígono apunta a
        # esta lista, así que el orden no es un detalle.
        matsDelModelo = [m for m in hijos.get(identModelo, []) if m in materiales]

        # Un grupo de triángulos por material.
        grupos = {}
        cara = []
        poligono = 0

        for i, bruto in enumerate(indices):
            fin = bruto < 0
            vi = (~bruto) if fin else bruto
            cara.append((vi, i))
            if not fin:
                continue

            iMat = 0
            if porPoligono and poligono < len(porPoligono):
                iMat = porPoligono[poligono]
            g = grupos.setdefault(iMat, {'pos': [], 'nor': [], 'uv': []})

            for k in range(1, len(cara) - 1):
                for (vi2, pvi) in (cara[0], cara[k], cara[k + 1]):
                    g['pos'].extend(vertices[vi2 * 3:vi2 * 3 + 3])

                    if normales:
                        if modoNormales[0] == 'ByPolygonVertex':
                            j = idxNormales[pvi] if idxNormales else pvi
                        else:
                            j = idxNormales[vi2] if idxNormales else vi2
                        g['nor'].extend(normales[j * 3:j * 3 + 3])

                    if uvs:
                        j = idxUV[pvi] if idxUV else pvi
                        g['uv'].extend(uvs[j * 2:j * 2 + 2])

            cara = []
            poligono += 1

        if not grupos:
            continue

        rot = propiedad(transformacion, 'Lcl Rotation') if transformacion is not None else None
        esc = propiedad(transformacion, 'Lcl Scaling') if transformacion is not None else None

        # El desplazamiento se calcula con TODOS los grupos juntos: si cada uno
        # se centrara por su cuenta, las hojas se separarían del tronco.
        todos = []
        for g in grupos.values():
            p = g['pos']
            if rot or esc:
                p = aplicar_transformacion(p, rot or [0, 0, 0], esc or [1, 1, 1])
                g['pos'] = p
                if g['nor']:
                    g['nor'] = aplicar_transformacion(g['nor'], rot or [0, 0, 0], [1, 1, 1])
            todos.extend(p)

        xs = todos[0::3]; ys = todos[1::3]; zs = todos[2::3]
        cx = (min(xs) + max(xs)) / 2
        cz = (min(zs) + max(zs)) / 2
        my = min(ys)

        partes = []
        for iMat in sorted(grupos):
            g = grupos[iMat]
            p = []
            for i in range(0, len(g['pos']), 3):
                p.extend((g['pos'][i] - cx, g['pos'][i + 1] - my, g['pos'][i + 2] - cz))

            png = None
            if iMat < len(matsDelModelo):
                png = textura_de(matsDelModelo[iMat])

            partes.append({'pos': p, 'nor': g['nor'], 'uv': g['uv'], 'png': png})

        piezas.append({'nombre': nombre, 'partes': partes})

    if not piezas:
        raise ValueError('no se extrajo ninguna malla')

    escribir_glb(piezas, salida)
    return piezas


def aplicar_transformacion(valores, rot, esc):
    rx, ry, rz = [math.radians(float(a)) for a in rot[:3]]
    sx, sy, sz = [float(a) for a in esc[:3]]
    cx, sx_ = math.cos(rx), math.sin(rx)
    cy, sy_ = math.cos(ry), math.sin(ry)
    cz, sz_ = math.cos(rz), math.sin(rz)

    salida = []
    for i in range(0, len(valores), 3):
        x, y, z = valores[i] * sx, valores[i+1] * sy, valores[i+2] * sz
        # Orden XYZ, el que usa FBX por defecto.
        y, z = y * cx - z * sx_, y * sx_ + z * cx
        x, z = x * cy + z * sy_, -x * sy_ + z * cy
        x, y = x * cz - y * sz_, x * sz_ + y * cz
        salida.extend((x, y, z))
    return salida


def apoyar_en_el_suelo(pos):
    """Centra en X y Z, y deja la base en Y=0.

    Sin esto, un árbol cuyo origen quedó a diez metros de su tronco se
    plantaría flotando en el aire y desplazado del punto elegido."""
    xs = pos[0::3]; ys = pos[1::3]; zs = pos[2::3]
    cx = (min(xs) + max(xs)) / 2
    cz = (min(zs) + max(zs)) / 2
    my = min(ys)
    salida = []
    for i in range(0, len(pos), 3):
        salida.extend((pos[i] - cx, pos[i+1] - my, pos[i+2] - cz))
    return salida


# ── Escribir el GLB ───────────────────────────────────────────────────────

def escribir_glb(piezas, salida):
    binario = bytearray()
    vistas, accesores, mallas, nodos, materiales = [], [], [], [], []
    imagenes, muestras, texturas_glb = [], [], []
    yaGuardadas = {}          # bytes del PNG -> índice de textura, para no repetir

    def agregar(datos, objetivo=None):
        while len(binario) % 4:
            binario.append(0)
        off = len(binario)
        binario.extend(datos)
        v = {'buffer': 0, 'byteOffset': off, 'byteLength': len(datos)}
        if objetivo:
            v['target'] = objetivo
        vistas.append(v)
        return len(vistas) - 1

    def guardar_textura(png):
        """Incrusta el PNG una sola vez aunque lo usen varios modelos.

        Los cinco árboles comparten la misma corteza: guardarla cinco veces
        multiplicaría el peso del archivo sin ganar nada."""
        clave = hash(png)
        if clave in yaGuardadas:
            return yaGuardadas[clave]
        bv = agregar(png)
        imagenes.append({'bufferView': bv, 'mimeType': 'image/png'})
        if not muestras:
            # Repetición y filtrado suave: las texturas de estos modelos son
            # atlas y sin repetición se ven bandas en los bordes.
            muestras.append({'magFilter': 9729, 'minFilter': 9987,
                             'wrapS': 10497, 'wrapT': 10497})
        texturas_glb.append({'sampler': 0, 'source': len(imagenes) - 1})
        yaGuardadas[clave] = len(texturas_glb) - 1
        return yaGuardadas[clave]

    for pieza in piezas:
        primitivas = []

        for parte in pieza['partes']:
            pos = parte['pos']
            if not pos:
                continue
            cuenta = len(pos) // 3

            bvPos = agregar(struct.pack('<%df' % len(pos), *pos), 34962)
            accesores.append({
                'bufferView': bvPos, 'componentType': 5126, 'count': cuenta, 'type': 'VEC3',
                'min': [min(pos[0::3]), min(pos[1::3]), min(pos[2::3])],
                'max': [max(pos[0::3]), max(pos[1::3]), max(pos[2::3])]
            })
            atributos = {'POSITION': len(accesores) - 1}

            if parte['nor'] and len(parte['nor']) == len(pos):
                bvNor = agregar(struct.pack('<%df' % len(parte['nor']), *parte['nor']), 34962)
                accesores.append({'bufferView': bvNor, 'componentType': 5126,
                                  'count': cuenta, 'type': 'VEC3'})
                atributos['NORMAL'] = len(accesores) - 1

            if parte['uv'] and len(parte['uv']) == cuenta * 2:
                # glTF invierte la coordenada vertical respecto de FBX. Sin esto
                # la textura sale espejada y el color cae donde no va.
                uv = []
                for i in range(0, len(parte['uv']), 2):
                    uv.extend((parte['uv'][i], 1.0 - parte['uv'][i + 1]))
                bvUV = agregar(struct.pack('<%df' % len(uv), *uv), 34962)
                accesores.append({'bufferView': bvUV, 'componentType': 5126,
                                  'count': cuenta, 'type': 'VEC2'})
                atributos['TEXCOORD_0'] = len(accesores) - 1

            pbr = {'metallicFactor': 0.0, 'roughnessFactor': 0.95}
            if parte['png'] and 'TEXCOORD_0' in atributos:
                pbr['baseColorTexture'] = {'index': guardar_textura(parte['png'])}
            else:
                # Sin textura, un verde apagado: mejor que el blanco de fábrica.
                pbr['baseColorFactor'] = [0.45, 0.52, 0.35, 1.0]

            materiales.append({
                'name': pieza['nombre'] + '_' + str(len(materiales)),
                'pbrMetallicRoughness': pbr,
                # Las hojas son planos sueltos: sin esto desaparecen de perfil.
                'doubleSided': True,
                # Recorte por transparencia, no mezcla: las hojas tienen fondo
                # transparente y con mezcla se ven halos grises alrededor.
                'alphaMode': 'MASK',
                'alphaCutoff': 0.5
            })

            primitivas.append({'attributes': atributos, 'material': len(materiales) - 1})

        if not primitivas:
            continue

        mallas.append({'name': pieza['nombre'], 'primitives': primitivas})
        nodos.append({'name': pieza['nombre'], 'mesh': len(mallas) - 1})

    js = {
        'asset': {'version': '2.0', 'generator': 'fbx_a_glb.py'},
        'scene': 0,
        'scenes': [{'nodes': list(range(len(nodos)))}],
        'nodes': nodos,
        'meshes': mallas,
        'materials': materiales,
        'accessors': accesores,
        'bufferViews': vistas,
        'buffers': [{'byteLength': len(binario)}]
    }
    if imagenes:
        js['images'] = imagenes
        js['samplers'] = muestras
        js['textures'] = texturas_glb

    texto_js = json.dumps(js, separators=(',', ':')).encode('utf8')
    while len(texto_js) % 4:
        texto_js += b' '
    while len(binario) % 4:
        binario.append(0)

    total = 12 + 8 + len(texto_js) + 8 + len(binario)
    with open(salida, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(texto_js), 0x4E4F534A))
        f.write(texto_js)
        f.write(struct.pack('<II', len(binario), 0x004E4942))
        f.write(binario)


if __name__ == '__main__':
    piezas = convertir(sys.argv[1], sys.argv[2])
    import os
    print('%-18s %2d mallas  %6.2f MB -> %5.2f MB' % (
        os.path.basename(sys.argv[1]), len(piezas),
        os.path.getsize(sys.argv[1]) / 1048576,
        os.path.getsize(sys.argv[2]) / 1048576))
    for p in piezas[:8]:
        tri = sum(len(x['pos']) // 9 for x in p['partes'])
        conTex = sum(1 for x in p['partes'] if x['png'])
        print('    %-16s %6d triángulos · %d partes · %d con textura'
              % (p['nombre'], tri, len(p['partes']), conTex))
