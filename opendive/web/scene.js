// Original pixel landscape, generated once using a fixed seed.
export function landscape(canvas) {
  const c = canvas.getContext('2d'), w = 640, h = 400, horizon = 249, sunX = 389;
  let seed = 7919;
  const rnd = () => ((seed = seed * 16807 % 2147483647) - 1) / 2147483646;
  const rand = (a,b) => a + (b-a)*rnd();
  const rect = (x,y,width,height,color) => {
    c.fillStyle = color;
    c.fillRect(Math.round(x),Math.round(y),Math.round(width),Math.round(height));
  };
  function line(x1,y1,x2,y2,thick,color) {
    const n = Math.ceil(Math.max(Math.abs(y2-y1),Math.abs(x2-x1)));
    for (let i=0;i<=n;i++) rect(x1+(x2-x1)*i/n,y1+(y2-y1)*i/n,thick,thick,color);
  }
  function gradient(y1,y2,stops) {
    const g = c.createLinearGradient(0,y1,0,y2);
    stops.forEach((s,i) => g.addColorStop(i/(stops.length-1),s));
    return g;
  }
  function disk(x,y,r,color) {
    for(let v=-r;v<=r;v++){
      const a = Math.sqrt(r*r-v*v);
      rect(x-a,y+v,a*2+1,1,color);
    }
  }
  function glow(x,y,r,color) {
    const g=c.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,color); g.addColorStop(1,color.slice(0,7)+'00');
    rect(x-r,y-r,2*r,2*r,g);
  }
  rect(0,0,w,horizon,gradient(0,horizon,['#3444a4','#6967d7','#ab80db','#fe98ac','#ffbe85','#ffdf96']));
  glow(sunX,186,175,'#ffbc7270');
  for(let i=0;i<250;i++){
    const x=rand(0,w), y=rand(0,124);
    c.globalAlpha=rand(.18,.96)*(1-y/145);
    rect(x,y,1,1,'#fff7e1');
    if(i%15===0){rect(x-1,y,3,1,'white');rect(x,y-1,1,3,'white');}
  }
  c.globalAlpha=1;
  function cloud(x,y,len,height,tone,light) {
    let humps=[];
    for(let j=0;j<16;j++) humps.push([rnd(),rand(.1,1),rand(.025,.16)]);
    for(let i=0;i<len;i++){
      const f=i/len, fade=Math.sin(Math.PI*f);
      const val=Math.max(...humps.map(([p,a,r])=>a*Math.sqrt(Math.max(0,1-((f-p)/r)**2))));
      const b = Math.round(height*(.06+Math.pow(fade,.65)*(.35+val*.65))*.25);
      const t = Math.round(height*(.11+val*.85)*fade+Math.sin(i*.4)*.55);
      rect(x+i,y-t,1,t+b,tone);
      if (t+b>1) rect(x+i,y+b-1,1,1,light);
    }
    for(let i=0;i<22;i++){
      const u = rand(-.15,1.05);
      rect(x+len*u,y+rand(.23,.5)*height,rand(4,len*.19),1,i%3?light:tone);
    }
  }
  cloud(-68,62,252,36,'#7162cc','#c386ef');
  cloud(441,53,258,36,'#685bc6','#bd81eb');
  cloud(503,82,176,23,'#9669cf','#ef98cc');
  cloud(161,96,114,11,'#d68cde','#ffb1c7');
  cloud(-15,115,175,25,'#a66ad1','#ff9cca');
  cloud(402,116,90,7,'#e98ac2','#ffcbad');
  cloud(495,144,185,21,'#d77cba','#ffadac');
  cloud(213,145,98,7,'#ffacaf','#ffcfad');
  glow(sunX,173,86,'#ffcc70bc');
  disk(sunX,173,28,'#fff1b6');
  disk(sunX,172,26,'#fff9d6');
  for(let i=0;i<24;i++) rect(rand(254,440),rand(175,204),rand(5,54),1,'#ffad8977');
  for(const [x,y,s] of [[285,94,4],[300,101,3],[314,93,2],[275,108,2],[443,130,3],[453,125,2]]){
    line(x-s,y-2,x,y,1,'#583889');line(x,y,x+s,y-2,1,'#583889');
  }
  function profile(points,noise){
    let j=0, last=0, vals=[];
    for(let x=0;x<w;x++){
      if(x>points[j+1][0]) j++;
      const [x0,y0]=points[j], [x1,y1]=points[j+1];
      last=last*.84+rand(-noise,noise);
      vals[x]=Math.round(y0+(y1-y0)*(x-x0)/(x1-x0)+last);
    }
    return vals;
  }
  function peaks(points,noise,tone,edge,base=horizon) {
    const ys=profile(points,noise);
    for(let x=0;x<w;x++) {
      rect(x,ys[x],1,base-ys[x],tone);
      if(edge){
        const dir=x<sunX?1:-1;
        const slope=ys[Math.max(0,Math.min(w-1,x+dir*6))]-ys[x];
        if(slope>0){
          const len=rand(1,3)*slope;
          line(x,ys[x],x-dir*len*.47,ys[x]+len,1,edge);
        }
      }
    }
    return ys;
  }
  peaks([[0,140],[160,173],[224,160],[261,198],[308,172],[358,207],[388,195],[406,205],[463,175],[516,201],[640,156]],1.35,'#db779f','#ffb69a');
  peaks([[0,151],[85,176],[156,144],[175,159],[190,155],[258,203],[295,192],[345,220],[419,213],[490,174],[502,180],[572,123],[640,159]],1.45,gradient(150,250,['#8851a6','#c86a9c']),'#f490aa');
  peaks([[0,132],[32,118],[119,183],[141,170],[234,218],[297,205],[373,235],[457,207],[506,211],[578,168],[640,160]],1.05,gradient(155,249,['#6242a1','#a760ac']),'#bc70bb');
  peaks([[0,173],[80,192],[149,205],[197,219],[259,218],[327,241],[416,236],[454,230],[542,209],[640,198]],.88,'#884d9b','#b066a9');
  rect(0,horizon,w,h-horizon,gradient(horizon,382,['#ffc292','#e489b8','#9468bd','#4954a2','#223471']));
  glow(sunX,261,114,'#ffcd8399');
  for(let i=0;i<1600;i++){
    const d=rnd(), y=horizon+137*d;
    rect(rand(0,w),y,rand(1,4+d*19),1,i%2?'#672d8d2a':'#ffc5e22b');
  }
  for(let i=0;i<310;i++){
    const d=rnd(), width=8+d*77;
    c.globalAlpha=rand(.4,1)*(1-d*.88);
    rect(sunX+(rnd()-rnd())*width-6,horizon+1+d*97,rand(2,18),1.4,i%3?'#fff2b2':'#ffbb9e');
  }
  c.globalAlpha=1;
  function pine(x,y,height,color,edge=null) {
    const t=y-height, size=height*.16;
    rect(x,t,Math.max(1,height/32),height,color);
    for(let i=0;i<height*.92;i++) {
      const f=i/height, feather=1-Math.abs((f*8)%1-.35);
      const r=f*size*(feather*.65+.5);
      const a=r*rand(.72,1.38), b=r*rand(.72,1.38);
      rect(x-a,t+i,a+b+1,1,color);
      if(edge&&rnd()>.57)rect(x+(x<sunX?b:-a),t+i,rand(1,3),1,edge);
    }
  }
  function shore(left,width,y,slope,trees,color,shine) {
    let drift=0;
    for(let i=0;i<width;i++){
      const x=left?i:w-1-i, f=1-i/width;
      drift=drift*.89+rand(-1,1);
      const top=y-Math.max(1,slope*Math.pow(f,1.15)+drift);
      rect(x,top,1,y-top,color);
      if(rnd()<.52) pine(x,top+1,trees*rand(.2,1)*Math.pow(f,.55),color,shine);
      if(i%3===0)rect(x,y+rnd()*9*f,rand(2,14),1,color+'80');
    }
  }
  shore(true,350,256,51,13,'#5b408e');
  shore(false,197,262,62,20,'#583989');
  shore(false,154,290,63,34,'#392c70');
  shore(true,306,286,52,27,'#3a2c77');
  shore(true,263,308,49,38,'#282361');
  // Lookout on the near ridge
  const dark='#1a1849', light='#ea7593';
  for(let i=0;i<3;i++){
    const y=202+i*22;
    line(153-i*2,y,185+i*2,y+22,2,dark);
    line(184+i*2,y,152-i*2,y+22,2,dark);
    rect(151-i*2,y+22,37+i*4,3,dark);
  }
  line(155,200,146,280,4,dark);line(181,200,191,280,4,dark);
  line(186,201,195,279,1,light);
  rect(140,199,60,5,dark); rect(148,173,44,27,dark);
  rect(149,176,41,12,'#fd9065');
  for(let x=150;x<192;x+=7) {
    rect(x,176,2,13,dark);rect(x+2,178,4,7,x>162?'#ffdf87':'#ff9756');
  }
  glow(179,183,27,'#ff764343');
  rect(142,170,56,4,dark);
  for(let i=0;i<12;i++)rect(143+i*2,171-i,54-i*4,1,dark);
  line(170,159,198,170,1,light);
  rect(154,150,2,18,dark);rect(153,148,3,2,'#ff997a');
  rect(139,191,62,1,dark);
  for(let x=140;x<=200;x+=6)rect(x,191,1,9,dark);
  line(0,150,70,169,1,dark);line(70,169,146,186,1,dark);
  line(0,154,72,172,1,dark);line(72,172,146,187,1,dark);
  rect(68,161,3,60,dark);rect(63,165,14,3,dark);
  shore(false,117,332,67,60,'#1e1b51','#443077');
  for(const [x,y,v] of [[14,308,210],[42,299,149],[85,288,94],[124,288,57],[620,352,204],[575,342,116],[535,339,68]]){
    pine(x,y,v,dark,'#50317a');
  }
  const foreground=peaks([[0,242],[57,268],[111,251],[173,264],[214,287],[250,298],[316,342],[409,371],[524,327],[582,316],[640,261]],1.9,'#161741',null,h);
  for(let x=0;x<w;x+=3){
    const y=foreground[x];
    if(x<137||x>202)pine(x,y+6,rand(6,35),dark,'#422976');
  }
  for(let i=0;i<180;i++) {
    const x=Math.floor(rand(0,640)), y=foreground[x]+rand(3,90);
    rect(x,y,rand(1,4),1,'#47317a');
    if(i%8==0){glow(x,y,6,'#ffbb6350');rect(x,y,1.5,1.5,'#ffb880');}
  }
}
