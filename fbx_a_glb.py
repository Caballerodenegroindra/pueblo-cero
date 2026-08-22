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

    geometrias = {}
    modelos = {}
    materiales = {}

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

    # Quién cuelga de quién.
    padres = {}
    for c in (conexiones.todos('C') if conexiones else []):
        if len(c.props) >= 3 and texto(c.props[0]) == 'OO':
            hijo, padre = c.props[1], c.props[2]
            padres.setdefault(hijo, []).append(padre)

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

        # Modelo dueño de esta geometría: de ahí sale el nombre.
        nombre = 'Malla'
        transformacion = None
        for p in padres.get(identGeo, []):
            if p in modelos:
                nombre = nombre_de(modelos[p])
                transformacion = modelos[p]
                break

        pos, nor, uv = [], [], []
        cara = []

        for i, bruto in enumerate(indices):
            fin = bruto < 0
            vi = (~bruto) if fin else bruto
            cara.append((vi, i))
            if not fin:
                continue

            # Abanico de triángulos: un polígono de N lados da N-2 triángulos.
            for k in range(1, len(cara) - 1):
                for (vi2, pvi) in (cara[0], cara[k], cara[k+1]):
                    pos.extend(vertices[vi2*3:vi2*3+3])

                    if normales:
                        modo = modoNormales[0]
                        if modo == 'ByPolygonVertex':
                            j = idxNormales[pvi] if idxNormales else pvi
                        else:
                            j = idxNormales[vi2] if idxNormales else vi2
                        nor.extend(normales[j*3:j*3+3])

                    if uvs:
                        j = idxUV[pvi] if idxUV else pvi
                        uv.extend(uvs[j*2:j*2+2])
            cara = []

        if not pos:
            continue

        # Aplicar la rotación y la escala del modelo, pero NO su posición: los
        # cinco árboles vienen separados en la escena original y hay que
        # traerlos a cada uno a su propio origen para poder plantarlos.
        if transformacion is not None:
            rot = propiedad(transformacion, 'Lcl Rotation') or [0, 0, 0]
            esc = propiedad(transformacion, 'Lcl Scaling') or [1, 1, 1]
            pos = aplicar_transformacion(pos, rot, esc)
            if nor:
                nor = aplicar_transformacion(nor, rot, [1, 1, 1])

        pos = apoyar_en_el_suelo(pos)

        color = (0.55, 0.55, 0.55)
        for p in padres.get(identGeo, []):
            pass
        for identMat, mat in materiales.items():
            if transformacion is not None and identMat in [c for c in padres.get(identMat, [])]:
                pass
        # Color del primer material conectado al modelo.
        if transformacion is not None:
            for identMat, mat in materiales.items():
                if transformacion.props[0] in padres.get(identMat, []):
                    d = propiedad(mat, 'DiffuseColor') or propiedad(mat, 'Diffuse')
                    if d and len(d) >= 3:
                        color = (float(d[0]), float(d[1]), float(d[2]))
                    break

        piezas.append({'nombre': nombre, 'pos': pos, 'nor': nor, 'uv': uv, 'color': color})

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

    def agregar(datos, objetivo):
        while len(binario) % 4:
            binario.append(0)
        off = len(binario)
        binario.extend(datos)
        vistas.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(datos), 'target': objetivo})
        return len(vistas) - 1

    for pieza in piezas:
        pos = pieza['pos']
        cuenta = len(pos) // 3

        bvPos = agregar(struct.pack('<%df' % len(pos), *pos), 34962)
        accesores.append({
            'bufferView': bvPos, 'componentType': 5126, 'count': cuenta, 'type': 'VEC3',
            'min': [min(pos[0::3]), min(pos[1::3]), min(pos[2::3])],
            'max': [max(pos[0::3]), max(pos[1::3]), max(pos[2::3])]
        })
        atributos = {'POSITION': len(accesores) - 1}

        if pieza['nor'] and len(pieza['nor']) == len(pos):
            bvNor = agregar(struct.pack('<%df' % len(pieza['nor']), *pieza['nor']), 34962)
            accesores.append({'bufferView': bvNor, 'componentType': 5126, 'count': cuenta, 'type': 'VEC3'})
            atributos['NORMAL'] = len(accesores) - 1

        if pieza['uv'] and len(pieza['uv']) == cuenta * 2:
            # glTF invierte la coordenada vertical respecto de FBX.
            uv = []
            for i in range(0, len(pieza['uv']), 2):
                uv.extend((pieza['uv'][i], 1.0 - pieza['uv'][i+1]))
            bvUV = agregar(struct.pack('<%df' % len(uv), *uv), 34962)
            accesores.append({'bufferView': bvUV, 'componentType': 5126, 'count': cuenta, 'type': 'VEC2'})
            atributos['TEXCOORD_0'] = len(accesores) - 1

        c = pieza['color']
        materiales.append({
            'name': pieza['nombre'] + '_mat',
            'pbrMetallicRoughness': {
                'baseColorFactor': [c[0], c[1], c[2], 1.0],
                'metallicFactor': 0.0, 'roughnessFactor': 0.9
            },
            'doubleSided': True
        })

        mallas.append({'name': pieza['nombre'],
                       'primitives': [{'attributes': atributos, 'material': len(materiales) - 1}]})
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
        print('    ', p['nombre'], '·', len(p['pos']) // 9, 'triángulos')
