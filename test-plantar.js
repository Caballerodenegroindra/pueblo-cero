/* Comprueba la composición de matrices al plantar. El riesgo real: si el orden
   está invertido, un árbol hecho de tronco y hojas se planta con las hojas en
   el origen del mapa y el tronco en su lugar — y eso no se ve hasta abrirlo. */

function mat4(){ return [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]; }
function mult(a,b){ // a*b, en columna como Three.js
  const r=new Array(16);
  for(let c=0;c<4;c++) for(let f=0;f<4;f++){
    let s=0; for(let k=0;k<4;k++) s+=a[k*4+f]*b[c*4+k];
    r[c*4+f]=s;
  }
  return r;
}
function trasladar(x,y,z){ const m=mat4(); m[12]=x;m[13]=y;m[14]=z; return m; }
function escalar(k){ const m=mat4(); m[0]=m[5]=m[10]=k; return m; }
function aplicar(m,p){
  return [ m[0]*p[0]+m[4]*p[1]+m[8]*p[2]+m[12],
           m[1]*p[0]+m[5]*p[1]+m[9]*p[2]+m[13],
           m[2]*p[0]+m[6]*p[1]+m[10]*p[2]+m[14] ];
}

let ok=0; const comp=(n,c)=>{console.log((c?'  OK  ':'  MAL ')+n); c?ok++:process.exitCode=1;};
console.log('\nPlantado de vegetación\n');

// Un árbol en (50, 0, -30), escala 2. Sus hojas están 3 unidades arriba del
// origen del árbol.
const planta = mult(trasladar(50,0,-30), escalar(2));
const hojasRelativa = trasladar(0,3,0);

// El orden que usa el código: planta * relativa
const correcto = mult(planta, hojasRelativa);
const pHojas = aplicar(correcto, [0,0,0]);
comp('las hojas caen sobre el árbol, no en el origen',
  Math.abs(pHojas[0]-50)<1e-9 && Math.abs(pHojas[2]+30)<1e-9);
comp('las hojas quedan arriba, y la escala las afecta ('+pHojas[1]+')', Math.abs(pHojas[1]-6)<1e-9);

// El orden invertido: así se vería el error
const invertido = mult(hojasRelativa, planta);
const pMal = aplicar(invertido, [0,0,0]);
comp('el orden invertido daría un resultado distinto (por eso importa)',
  Math.abs(pMal[1]-pHojas[1])>1e-6 || Math.abs(pMal[0]-pHojas[0])>1e-6);

// El tronco, sin desplazamiento propio, debe caer justo en el punto sembrado
const tronco = mult(planta, mat4());
const pTronco = aplicar(tronco,[0,0,0]);
comp('el tronco queda exactamente donde se sembró',
  Math.abs(pTronco[0]-50)<1e-9 && Math.abs(pTronco[1])<1e-9 && Math.abs(pTronco[2]+30)<1e-9);

// Con varias plantas, cada una lleva sus piezas a SU sitio
const puntos=[[10,0,10],[-40,2,60],[0,-1,-80]];
let todasBien=true;
for(const p of puntos){
  const m=mult(mult(trasladar(p[0],p[1],p[2]), escalar(1.5)), hojasRelativa);
  const q=aplicar(m,[0,0,0]);
  if(Math.abs(q[0]-p[0])>1e-9 || Math.abs(q[2]-p[2])>1e-9) todasBien=false;
  if(Math.abs(q[1]-(p[1]+4.5))>1e-9) todasBien=false;
}
comp('cada planta lleva sus piezas a su propio sitio', todasBien);

console.log('\n'+ok+' comprobaciones correctas\n');
