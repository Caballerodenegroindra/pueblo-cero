/* Replica la siembra y comprueba lo que se puede medir sin navegador: que
   ninguna planta caiga en el agua ni encima del pueblo, que haya variedad de
   especies, variantes y tamaños, y que las cuentas cierren. */

let semilla = 20260821;
function azar(){ semilla=(semilla*1103515245+12345)&0x7fffffff; return semilla/0x7fffffff; }
function entre(a,b){ return a+azar()*(b-a); }

const RADIO_PUEBLO=36, NIVEL_AGUA=-1.15;
const LAGUNAS=[{x:-58,z:22,r:17},{x:48,z:-52,r:14}];
function alturaEn(x,z){
  const d=Math.hypot(x,z); if(d<RADIO_PUEBLO) return 0;
  let h=Math.sin(x*0.045)*1.5+Math.cos(z*0.038)*1.7+Math.sin((x+z)*0.021)*2.4;
  for(const l of LAGUNAS){const dl=Math.hypot(x-l.x,z-l.z); if(dl<l.r){const t=1-dl/l.r; h-=(t*t)*5.5;}}
  const m=Math.min((d-RADIO_PUEBLO)/14,1); return h*m*m;
}
function prohibido(x,z){
  if(Math.hypot(x,z)<34) return true;
  for(const l of LAGUNAS) if(Math.hypot(x-l.x,z-l.z)<l.r+3) return true;
  return false;
}

const SIEMBRA=[];
let puestos=0,intentos=0;
while(puestos<130 && intentos<3000){
  intentos++;
  const a=azar()*Math.PI*2, r=34+Math.pow(azar(),0.7)*78;
  const x=Math.cos(a)*r, z=Math.sin(a)*r;
  if(prohibido(x,z)) continue;
  const y=alturaEn(x,z); if(y<NIVEL_AGUA+0.4) continue;
  const dado=azar();
  const escala = dado<0.18?entre(0.6,0.85):dado<0.82?entre(0.9,1.25):entre(1.4,1.9);
  const t=azar();
  const especie = t<0.42?'arboles':(t<0.72?'pinos':'abedules');
  SIEMBRA.push({x,z,y,escala,especie,giro:azar()*Math.PI*2,variante:Math.floor(azar()*5)});
  puestos++;
}
let extras=0,i2=0;
while(extras<110 && i2<3000){
  i2++;
  const a=azar()*Math.PI*2, r=30+azar()*85;
  const x=Math.cos(a)*r, z=Math.sin(a)*r;
  if(Math.hypot(x,z)<32) continue;
  let dentro=false;
  for(const l of LAGUNAS) if(Math.hypot(x-l.x,z-l.z)<l.r+1.5){dentro=true;break;}
  if(dentro) continue;
  const y=alturaEn(x,z); if(y<NIVEL_AGUA+0.3) continue;
  SIEMBRA.push({x,z,y,escala:entre(0.7,1.4),especie:azar()<0.62?'arbustos':'rocas',
                giro:azar()*Math.PI*2,variante:Math.floor(azar()*5)});
  extras++;
}

let ok=0; const comp=(n,c)=>{console.log((c?'  OK  ':'  MAL ')+n); c?ok++:process.exitCode=1;};
console.log('\nSiembra del bosque\n');

comp('se plantaron las 240 previstas ('+SIEMBRA.length+')', SIEMBRA.length===240);
comp('ninguna dentro del agua', SIEMBRA.every(p=>p.y>=NIVEL_AGUA));
comp('ningún árbol encima del pueblo',
  SIEMBRA.filter(p=>['arboles','pinos','abedules'].includes(p.especie)).every(p=>Math.hypot(p.x,p.z)>=34));
comp('ninguna planta encima del Centro', SIEMBRA.every(p=>Math.hypot(p.x,p.z)>=32));

// Ninguna dentro del radio de una laguna
let enLaguna=0;
for(const p of SIEMBRA) for(const l of LAGUNAS)
  if(Math.hypot(p.x-l.x,p.z-l.z)<l.r) enLaguna++;
comp('ninguna dentro de una laguna ('+enLaguna+')', enLaguna===0);

const cuenta={};
for(const p of SIEMBRA) cuenta[p.especie]=(cuenta[p.especie]||0)+1;
console.log('    reparto:', JSON.stringify(cuenta));
comp('hay las cinco especies', Object.keys(cuenta).length===5);
comp('ninguna especie domina de más', Math.max(...Object.values(cuenta))<SIEMBRA.length*0.5);

// Las 5 variantes de cada archivo tienen que usarse
const variantesUsadas=new Set(SIEMBRA.map(p=>p.variante));
comp('se usan las 5 variantes de cada modelo', variantesUsadas.size===5);

const escalas=SIEMBRA.map(p=>p.escala);
comp('hay tamaños chicos y grandes ('+Math.min(...escalas).toFixed(2)+' a '+Math.max(...escalas).toFixed(2)+')',
  Math.min(...escalas)<0.9 && Math.max(...escalas)>1.4);

// Los giros deben estar repartidos, no todos iguales
const giros=SIEMBRA.map(p=>p.giro);
comp('los giros están repartidos', Math.max(...giros)-Math.min(...giros) > 5);

console.log('\n'+ok+' comprobaciones correctas\n');
