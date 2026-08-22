/* Comprueba la física que agregué: salto, agua y pendiente. Todo con las
   mismas fórmulas del juego, sin navegador. */

const RADIO_PUEBLO = 36;
const LAGUNAS = [{x:-58,z:22,r:17},{x:48,z:-52,r:14}];
const NIVEL_AGUA = -1.15, PROFUNDIDAD_NADO = 1.1;
const GRAVEDAD = -24, IMPULSO = 8.2;

function alturaEn(x,z){
  const d=Math.hypot(x,z); if(d<RADIO_PUEBLO) return 0;
  let h=Math.sin(x*0.045)*1.5+Math.cos(z*0.038)*1.7+Math.sin((x+z)*0.021)*2.4;
  for(const l of LAGUNAS){const dl=Math.hypot(x-l.x,z-l.z); if(dl<l.r){const t=1-dl/l.r; h-=(t*t)*5.5;}}
  const m=Math.min((d-RADIO_PUEBLO)/14,1); return h*m*m;
}
function normal(x,z,d=0.9){
  const dx=alturaEn(x+d,z)-alturaEn(x-d,z), dz=alturaEn(x,z+d)-alturaEn(x,z-d);
  const v=[-dx,2*d,-dz], n=Math.hypot(...v); return v.map(c=>c/n);
}

let ok=0; const comp=(n,c)=>{console.log((c?'  OK  ':'  MAL ')+n); c?ok++:process.exitCode=1;};

console.log('\nFísica de Pueblo Cero\n');

/* ── Salto ───────────────────────────────────────────────────────────────── */
let y=0, v=IMPULSO, aire=true, t=0, alturaMax=0;
const dt=1/60;
while(aire && t<5){ v+=GRAVEDAD*dt; y+=v*dt; alturaMax=Math.max(alturaMax,y); if(y<=0){y=0;aire=false;} t+=dt; }
comp('el salto termina volviendo al piso', !aire && Math.abs(y)<1e-9);
comp('el salto dura un tiempo creíble ('+t.toFixed(2)+' s)', t>0.5 && t<1.2);
comp('la altura del salto es creíble ('+alturaMax.toFixed(2)+' m)', alturaMax>1.0 && alturaMax<1.8);

/* ── El agua ─────────────────────────────────────────────────────────────── */
const centro = LAGUNAS[0];
const fondoCentro = alturaEn(centro.x, centro.z);
comp('en el centro de la laguna se nada', (NIVEL_AGUA-fondoCentro) > PROFUNDIDAD_NADO);

// Caminando desde la orilla hacia el centro, la profundidad crece sin saltos
let previo=null, salto=0, huboVadeo=false, huboNado=false;
for(let d=centro.r+2; d>=0; d-=0.25){
  const x=centro.x+d, z=centro.z;
  const f=alturaEn(x,z), prof=NIVEL_AGUA-f;
  if(prof>0.05 && prof<=PROFUNDIDAD_NADO) huboVadeo=true;
  if(prof>PROFUNDIDAD_NADO) huboNado=true;
  if(previo!==null) salto=Math.max(salto, Math.abs(prof-previo));
  previo=prof;
}
comp('hay una zona donde se camina con agua (vadeo)', huboVadeo);
comp('y una zona más honda donde se nada', huboNado);
comp('la profundidad crece de a poco, sin escalones ('+salto.toFixed(3)+')', salto<0.35);

/* ── Pendiente ───────────────────────────────────────────────────────────── */
const nPlano = normal(0,0);
comp('en el pueblo el suelo es plano (normal hacia arriba)',
  Math.abs(nPlano[0])<1e-9 && Math.abs(nPlano[2])<1e-9 && Math.abs(nPlano[1]-1)<1e-9);

// En una ladera la normal se inclina, pero nunca al punto de tumbar al muñeco
let maxIncl=0, todasValidas=true;
for(let a=0;a<Math.PI*2;a+=0.1) for(let r=40;r<100;r+=5){
  const x=Math.cos(a)*r, z=Math.sin(a)*r;
  const n=normal(x,z);
  const ang=Math.acos(Math.min(1,n[1]));   // ángulo respecto de la vertical
  maxIncl=Math.max(maxIncl,ang);
  if(!isFinite(ang) || n[1]<=0) todasValidas=false;
}
comp('todas las normales son válidas y apuntan hacia arriba', todasValidas);
comp('la inclinación máxima es suave ('+Math.round(maxIncl*57)+'°)', maxIncl*57 < 40);
comp('pero el terreno sí se inclina de verdad', maxIncl*57 > 5);

console.log('\n'+ok+' comprobaciones correctas\n');
