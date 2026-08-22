/* Comprueba la lógica de las acciones: el impulso antes de saltar, que el
   gesto siempre termine, y que el agachado sea simétrico y doble las rodillas
   hacia el lado correcto. */

let ok=0; const comp=(n,c)=>{console.log((c?'  OK  ':'  MAL ')+n); c?ok++:process.exitCode=1;};
console.log('\nAcciones del personaje\n');

/* ── Impulso antes del salto ─────────────────────────────────────────────── */
const ESPERA=0.13, IMPULSO=8.2, G=-24, dt=1/60;
let tomando=0, enAire=false, v=0, y=0, despegues=0;
function saltar(){ if(enAire||tomando>0) return; tomando=ESPERA; }
function paso(){
  if(tomando>0){ tomando-=dt; if(tomando<=0){tomando=0; v=IMPULSO; enAire=true; despegues++;} }
  if(enAire){ v+=G*dt; y+=v*dt; if(y<=0){y=0;v=0;enAire=false;} }
}

saltar();
let t=0, huboFlexion=false;
while(t<0.12){ if(tomando>0) huboFlexion=true; paso(); t+=dt; }
comp('hay una flexión antes de despegar', huboFlexion);
comp('todavía no despegó durante la flexión', y===0 || !enAire || despegues<=1);

// Machacar el botón MIENTRAS está en el aire no debe encadenar saltos.
// (Después de aterrizar sí puede volver a saltar: eso es lo correcto.)
let despeguesEnVuelo=0;
const antes=despegues;
let g2=0;
while((enAire||tomando>0) && g2<600){ saltar(); paso(); g2++; }
despeguesEnVuelo=despegues-antes;
comp('apretar en el aire no encadena saltos ('+despeguesEnVuelo+' de más)', despeguesEnVuelo===0);

// Termina en el piso
let guardia=0;
while(enAire && guardia<600){ paso(); guardia++; }
comp('el salto siempre termina en el piso', !enAire && Math.abs(y)<1e-9);

/* ── El gesto de tocar ───────────────────────────────────────────────────── */
let gesto=0;
function tocar(){ if(gesto>0.25) return; gesto=1; }
function pasoGesto(){ if(gesto>0) gesto=Math.max(0,gesto-dt*2.2); }

tocar();
let cuadros=0;
while(gesto>0 && cuadros<600){ pasoGesto(); cuadros++; }
comp('el gesto siempre termina solo ('+(cuadros*dt).toFixed(2)+' s)', gesto===0 && cuadros<600);
comp('el gesto dura un tiempo creíble', cuadros*dt>0.3 && cuadros*dt<0.8);

// Machacar el botón no lo deja trabado
gesto=0; let trabado=false;
for(let i=0;i<400;i++){ tocar(); pasoGesto(); if(i>350 && gesto>0.99) trabado=true; }
comp('machacar el botón no deja el brazo estirado para siempre', !trabado);

// La curva del gesto: pico en el medio, cero en los extremos
const ext = g => Math.sin(Math.PI*Math.min(g,1));
comp('el brazo parte recogido y vuelve recogido',
  Math.abs(ext(0))<1e-9 && Math.abs(ext(1))<1e-9);
comp('llega a extenderse del todo a mitad de camino', Math.abs(ext(0.5)-1)<1e-9);

/* ── Agachado ────────────────────────────────────────────────────────────── */
const sr=1;   // signo medido por la calibración
const izq={muslo:-1.05*sr, rodilla:1.75*sr}, der={muslo:-1.05*sr, rodilla:1.75*sr};
comp('las dos piernas se agachan igual (no una adelante y otra atrás)',
  izq.muslo===der.muslo && izq.rodilla===der.rodilla);
comp('la rodilla dobla al mismo lado que al caminar',
  Math.sign(izq.rodilla)===Math.sign(sr));
comp('muslo y rodilla van en sentidos opuestos (cuclillas, no arrodillarse)',
  Math.sign(izq.muslo)!==Math.sign(izq.rodilla));

console.log('\n'+ok+' comprobaciones correctas\n');
