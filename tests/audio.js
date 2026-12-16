async () => {
 // Render the actual Web Audio effects graph without speakers or the engine mix.
 async function measure(kind){
  const ac=new OfflineAudioContext(2,44100,22050);
  const fx=raceSound(ac);
  $('crowdLevel').value=kind==='crowd'?'1':'0';
  if(kind==='crowd')soundPreviewUntil=2;
  drive.brakeSlip=kind==='brake'?.9:0;
  drive.skid=kind==='drift'?.8:0;
  fx(kind!=='crowd');
  const data=(await ac.startRendering()).getChannelData(0);
  let energy=0;
  for(const sample of data)energy+=sample*sample;
  return Math.sqrt(energy/data.length);
 }
 const previous=$('crowdLevel').value;
 const levels={};
 try{
  neutral();lights=0;
  for(const kind of ['idle','brake','drift','crowd'])levels[kind]=await measure(kind);
  if(levels.idle>1e-6||!['brake','drift','crowd'].every(k=>levels[k]>1e-5&&levels[k]<.5)){
   throw Error('Unexpected effects levels '+JSON.stringify(levels));
  }
  return levels;
 }finally{
  $('crowdLevel').value=previous;soundPreviewUntil=0;master=null;neutral();
 }
}
