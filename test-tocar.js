/* Comprueba el brazo direccional y los ajustes. */
let ok=0; const comp=(n,c)=>{console.log((c?'  OK  ':'  MAL ')+n); c?ok++:process.exitCode=1;};
console.log('\nBrazo direccional y ajustes\n');

const dt=1/60;
const PITCH_MIN=-1.35, PITCH_MAX=1.35;

// El brazo sube y baja suave, sin saltos
let gesto=0, tocando=false;
function paso(){ gesto += ((tocando?1:0)-gesto)*Math.min(dt*7,1); if(gesto<0.002) gesto=0; }

tocando=true;
let maxSalto=0, previo=0, n=0;
while(gesto<0.98 && n<600){ const a=gesto; paso(); maxSalto=Math.max(maxSalto,Math.abs(gesto-a)); n++; }
comp('el brazo sube en un tiempo creíble ('+(n*dt).toFixed(2)+' s)', n*dt>0.2 && n*dt<1.2);
// Un suavizado exponencial da su paso más grande al principio; lo que
// importa es que no haya un salto brusco a mitad del recorrido.
comp('sube sin saltos ('+maxSalto.toFixed(4)+')', maxSalto<0.15);

tocando=false; let m=0;
while(gesto>0 && m<600){ paso(); m++; }
comp('al soltar, el brazo vuelve solo', gesto===0 && m<600);

// La altura del brazo tiene que seguir a la mirada, sin excepción
function alzada(pitch, g){
  const apunta=Math.max(-1.4,Math.min(1.4,-pitch));
  return Math.max(0.12, 1.25+apunta*0.95)*g;
}
const arriba=alzada(PITCH_MIN,1), frente=alzada(0,1), abajo=alzada(PITCH_MAX,1);
comp('mirando al cielo el brazo sube más que al frente', arriba>frente);
comp('mirando al piso el brazo baja más que al frente', abajo<frente);
comp('el brazo nunca gira al revés', abajo>=0);

// Monótono: a más arriba mires, más alto el brazo. Sin zonas raras.
let monotono=true, ant=-Infinity;
for(let p=PITCH_MAX;p>=PITCH_MIN;p-=0.02){ const v=alzada(p,1); if(v<ant-1e-9) monotono=false; ant=v; }
comp('la altura del brazo acompaña la mirada siempre', monotono);
comp('mirando al piso, el brazo cuelga adelante y no detrás', abajo>0.05);

// Sin tocar, el brazo no se mueve
comp('sin tocar, el brazo queda en reposo', alzada(0,0)===0);

/* ── Ajustes ─────────────────────────────────────────────────────────────── */
function validar(d){ return isFinite(d)&&d>=2.5&&d<=12 ? d : 9.5; }
comp('una distancia guardada válida se respeta', validar(4)===4);
comp('un valor corrupto vuelve al de fábrica', validar(NaN)===9.5 && validar(99)===9.5);
comp('el rango permite acercarse bastante', validar(2.5)===2.5);

console.log('\n'+ok+' comprobaciones correctas\n');
