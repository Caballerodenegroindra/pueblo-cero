/* Comprueba la lógica de calidad: que los niveles vayan de menos a más carga,
   que el contador promedie bien y que los ajustes guardados se validen. */
let ok=0; const comp=(n,c)=>{console.log((c?'  OK  ':'  MAL ')+n); c?ok++:process.exitCode=1;};
console.log('\nCalidad y rendimiento\n');

const CALIDADES=[
  {nombre:'Baja', sombras:false, pixeles:1.0, niebla:[30,80]},
  {nombre:'Media',sombras:true,  pixeles:1.5, niebla:[55,150]},
  {nombre:'Alta', sombras:true,  pixeles:2.0, niebla:[80,220]}
];

comp('los niveles suben en resolución', CALIDADES.every((c,i)=>i===0||c.pixeles>CALIDADES[i-1].pixeles));
comp('los niveles suben en distancia de visión', CALIDADES.every((c,i)=>i===0||c.niebla[1]>CALIDADES[i-1].niebla[1]));
comp('la calidad baja apaga las sombras', CALIDADES[0].sombras===false);
comp('la niebla siempre empieza antes de terminar', CALIDADES.every(c=>c.niebla[0]<c.niebla[1]));

// Carga aproximada: píxeles al cuadrado por distancia. Debe crecer.
const carga = CALIDADES.map(c=>c.pixeles*c.pixeles*c.niebla[1]*(c.sombras?2:1));
comp('cada nivel cuesta más que el anterior ('+carga.map(x=>Math.round(x)).join(' < ')+')',
  carga[0]<carga[1] && carga[1]<carga[2]);
comp('bajar de media a baja alivia a menos de la mitad', carga[0] < carga[1]*0.5);

/* ── Contador de cuadros ─────────────────────────────────────────────────── */
let cuadros=0, desde=0, fps=0, avisos=0, calidad=1, avisado=false;
function contar(ahora){
  cuadros++;
  if(ahora-desde<1000) return;
  fps=Math.round(cuadros*1000/(ahora-desde));
  cuadros=0; desde=ahora;
  if(!avisado && fps<22 && calidad>0){ avisado=true; avisos++; }
}
// 60 cuadros en un segundo exacto
for(let i=1;i<=60;i++) contar(i*(1000/60));
comp('mide 60 fps correctamente ('+fps+')', fps===60);
comp('no avisa cuando va bien', avisos===0);

// Ahora a 12 fps
cuadros=0; desde=1000; avisado=false;
for(let i=1;i<=12;i++) contar(1000+i*(1000/12));
comp('detecta cuando va lento ('+fps+' fps)', fps===12);
comp('avisa una sola vez', avisos===1);

// Y no vuelve a avisar aunque siga lento
for(let i=1;i<=24;i++) contar(2000+i*(1000/12));
comp('no repite el aviso', avisos===1);

/* ── Ajustes guardados ───────────────────────────────────────────────────── */
const val=q=>isFinite(q)?Math.max(0,Math.min(2,q)):1;
comp('un nivel guardado válido se respeta', val(0)===0 && val(2)===2);
comp('un valor corrupto vuelve al medio', val(NaN)===1);
comp('un valor fuera de rango se acota', val(99)===2 && val(-5)===0);

console.log('\n'+ok+' comprobaciones correctas\n');
