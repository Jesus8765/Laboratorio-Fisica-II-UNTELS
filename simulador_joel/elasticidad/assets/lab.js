/* Python entrega geometría y estados; JS controla presentación y reproducción. */
(() => {
  const data=JSON.parse(document.getElementById('lab-data').textContent);
  const graph=document.getElementById('machine'), slider=document.getElementById('load');
  const status=document.getElementById('status');
  const camera=structuredClone(data.figure.layout.scene.camera);
  let position=0, playing=false, generation=0, rendering=Promise.resolve();
  function labels(index) {
    for(const key of ['force','elongation','stress','strain','percentage'])
      document.getElementById(key).textContent=data.states[index][key];
    slider.value=index;
  }
  function failure(error) {
    playing=false;
    const alert=document.getElementById('error'); alert.hidden=false;
    alert.textContent='No se pudo dibujar la escena 3D. Comprueba WebGL o recarga el ensayo.';
    console.error(error);
  }
  function show(index) {
    rendering=rendering.then(async()=>{
      await Plotly.animate(graph,[String(index)],{mode:'immediate',frame:{duration:0,redraw:true},transition:{duration:0}});
      position=index; labels(index);
    }).catch(failure);
    return rendering;
  }
  async function play() {
    if(playing) return;
    playing=true;
    const token=++generation;
    await rendering;
    if(position===40) await show(0);
    if(token!==generation) return;
    status.textContent='Aplicando carga';
    while(playing && token===generation && position<40) {
      await show(position+1);
      await new Promise(resolve=>setTimeout(resolve,65));
    }
    if(token===generation && playing) {playing=false; status.textContent='Carga final alcanzada';}
  }
  function pause(){playing=false;generation++;status.textContent='En pausa';}
  Plotly.newPlot(graph,data.figure.data,{...data.figure.layout,height:undefined,autosize:true},
    {responsive:true,displayModeBar:false,scrollZoom:true}).then(async()=>{
      await Plotly.addFrames(graph,data.figure.frames);labels(0);
      document.getElementById('scale').textContent='Alargamiento visual ×'+data.amplification;
      document.getElementById('play').addEventListener('click',play);
      document.getElementById('pause').addEventListener('click',pause);
      document.getElementById('reset').addEventListener('click',async()=>{pause();await show(0);status.textContent='Preparado';});
      document.getElementById('camera').addEventListener('click',()=>Plotly.relayout(graph,{'scene.camera':structuredClone(camera)}).catch(failure));
      slider.addEventListener('input',()=>{pause();show(Number(slider.value));});
      window.addEventListener('pagehide',()=>{pause();Plotly.purge(graph);},{once:true});
    }).catch(failure);
})();
