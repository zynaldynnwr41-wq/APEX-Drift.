() => {
 const check=(v,name)=>{if(!v)throw Error(name)};
 const run=n=>{for(let i=0;i<n;i++)update(physicsStep)};
 function startAt(speed,weather='sun'){
  mode=3;autoShift=true;
  $('weather').value=weather;nextRace();cells=[];
  car.vx=speed*track[0].tx;car.vz=speed*track[0].tz;
 }
 function brakeDistance(weather){
  startAt(100/3.6,weather);
  keys.add('KeyS');
  let meters=0;
  for(let i=0;i<600&&speedKmh()>0;i++){
   meters+=Math.hypot(car.vx,car.vz)*physicsStep;run(1);
  }
  check(!speedKmh()&&!drive.reverseHold,'braking to a halt');
  run(24);check(!speedKmh(),'reverse interlock');
  run(80);check(car.vx*track[0].tx+car.vz*track[0].tz<0,'reverse');
  return meters;
 }
 const dry=brakeDistance('sun'),wet=brakeDistance('rain');
 check(dry>25&&dry<45&&wet>dry*1.1,'wet grip');
 startAt(0);keys.add('KeyW');run(288);
 const base=speedKmh();
 check(base>40&&drive.gear===2,'automatic upshift');
 check(Math.abs(Math.hypot(cam.x-car.x,cam.z-car.z)-CHASE_DISTANCE)<1e-6,'chase distance');
 startAt(0);charge=2;keys.add('KeyW');keys.add('KeyJ');run(144);
 check(firing&&Math.abs(charge-1)<.001,'nitro consumption');
 keys.add('KeyS');run(1);
 check(!firing&&Math.abs(charge-1)<.001,'nitro brake interlock');
 keys.delete('KeyS');run(145);
 check(!firing&&charge===0&&speedKmh()>base+10,'nitro exhaustion');
 startAt(24);drive.gear=3;shiftBy(-1);
 check(!autoShift&&drive.gear===3,'reject over-rev');
 shiftBy(1);shiftBy(1);check(drive.gear===4,'shift lockout');
 startAt(26);keys.add('KeyD');keys.add('Space');run(90);
 check(drive.skid>.15&&streak>0,'drift entry');
 keys.clear();run(150);
 check(!drive.skid&&total>0&&drive.hand<.01,'drift recovery');
 const mid=remotePose([{x:0,z:0,m:0,yaw:3.1,at:0},{x:2,z:0,m:2,yaw:-3.1,at:50}],25);
 check(Math.abs(mid.yaw)>3&&mid.x===1,'shortest yaw interpolation');
 check(remotePose([{x:1,z:0,vx:50,vz:0,at:0}],500).x===5.5,'bounded prediction');

 // Use partial steering as well as a digital key on both sides, across track themes.
 let contacts=0;
 for(const circuit of [0,2,3,5,8]){
  setCircuit(circuit);
  for(const side of [-1,1])for(const index of [0,Math.floor(N*.35),Math.floor(N*.6)]){
   for(const angle of [0,.16,.48,1.56])for(const strength of [.25,1]){
    resetCar(index);
    const p=track[index],v=angle===1.56?0:19;
    car.x+=side*11.4*p.nx;car.z+=side*11.4*p.nz;car.yaw+=angle*side;
    car.vx=v*Math.sin(car.yaw);car.vz=v*Math.cos(car.yaw);
    wheelSteer=strength*side;keys.add('KeyW');
    let escaped=false;
    for(let i=0;i<576;i++){
     run(1);const d=closest(car.x,car.z).dist;
     check(d<railOffset,'guardrail penetration');
     if(d<half-.15){escaped=true;break}
    }
    check(escaped,`stuck: ${circuit},${side},${index},${angle},${strength}`);contacts++;
   }
  }
 }
 setCircuit(0);startAt(0);
 // Backing over the timing line and returning cannot earn a lap.
 countProgress({i:N-1,t:.5,dist:0});countProgress({i:0,t:.5,dist:0});
 check(progress===0&&lap===1,'lap accounting');
 mode=2;nextRace();lights=0;elapsed=71;
 for(let i=1;i<=N;i++)countProgress({i:i%N,t:0,dist:0});
 check(state==='finish'&&profile.best[0]===71,'timed finish');
 showMenu();
 return {dry,wet,base,contacts};
}
