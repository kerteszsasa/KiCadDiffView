const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const load=name=>require(require.resolve(name,{paths:[path.resolve(__dirname,'../frontend')]}));
const file=path.resolve(__dirname,'../frontend/src/app.ts');
const suffix=`
export function _setup(kind='sch'){
  tab=kind;mode='overlay';selectedFiles={sch:'sch',pcb:'pcb'};pageId='main';visibleLayers=new Set(['F.Cu']);
  manifest={id:'test',repo:'/local',project:'board.kicad_pro',base:'old',head:'new',created:'',components:{sch:[],pcb:[]},files:[
    {id:'sch',type:'sch',name:'Board',path:'board.kicad_sch',canvas:[0,0,100,100],pages:[{id:'main',name:'Main',before:'old.svg',after:'new.svg',colored:'diff.svg',changed:true}]},
    {id:'pcb',type:'pcb',name:'Board',path:'board.kicad_pcb',canvas:[0,0,100,100],layers:[{id:'F.Cu',name:'F.Cu',before:'old-pcb.svg',after:'new-pcb.svg',colored:'diff-pcb.svg',changed:true}]}
  ]};get('result').hidden=false;renderComponents=()=>{};renderGraphics();
}
export function _bind(){bind();}
export function _clear(){manifest=null;renderGraphics();}
`;
const code=load('@babel/core').transformSync(fs.readFileSync(file,'utf8')+suffix,{filename:file,plugins:[load('@babel/plugin-transform-typescript'),load('@babel/plugin-transform-modules-commonjs')]}).code;
const nodes=new Map(),frames=new Map(),documentEvents=new Map();let now=0,nextFrame=0;
function node(tag='div'){
  return {tag,value:'',checked:false,hidden:false,textContent:'',className:'',style:{},dataset:{},children:[],listeners:{},clientWidth:600,clientHeight:400,
    classList:{toggle(){},add(){},remove(){}},
    append(...items){this.children.push(...items);},replaceChildren(...items){this.children=items;},setAttribute(name,value){this[name]=value;},
    addEventListener(name,action){this.listeners[name]=action;},querySelector(selector){return all(this).find(item=>matches(item,selector));}};
}
function all(root){return root.children.flatMap(child=>[child,...all(child)]);}
function matches(item,selector){
  if(selector==='[data-mode]')return !!item.dataset.mode;
  if(selector==='[data-tab]')return !!item.dataset.tab;
  if(selector==='[data-overlay-side]')return !!item.dataset.overlaySide;
  return selector.startsWith('.')&&item.className.split(' ').includes(selector.slice(1));
}
const modeButtons=['overlay','side','swipe','colored'].map(mode=>{const n=node('button');n.dataset.mode=mode;return n;});
const tabButtons=['sch','pcb','components'].map(tab=>{const n=node('button');n.dataset.tab=tab;return n;});
const ctx={exports:{},console,URLSearchParams,Set,Map,setTimeout,clearTimeout,performance:{now:()=>now},
  requestAnimationFrame(action){const id=nextFrame++;frames.set(id,action);return id;},cancelAnimationFrame(id){frames.delete(id);},
  window:{addEventListener(){}},localStorage:{getItem:()=>'',setItem(){}}};
vm.runInNewContext(code,ctx);
ctx.document={hidden:false,
  getElementById(id){if(!nodes.has(id))nodes.set(id,node());return nodes.get(id);},createElement:tag=>node(tag),
  querySelectorAll(selector){return [...nodes.values()].flatMap(root=>[root,...all(root)]).concat(modeButtons,tabButtons).filter(item=>matches(item,selector));},
  addEventListener(name,action){documentEvents.set(name,action);}};
const api=ctx.exports;
const control=id=>ctx.document.getElementById(id);
const images=()=>all(control('viewer')).filter(item=>item.tag==='img');
function fire(id,event){assert.equal(typeof control(id).listeners[event],'function',`${id} has a ${event} handler`);control(id).listeners[event]();}
function toggle(enabled){control('blend-auto').checked=enabled;fire('blend-auto','change');}
function toggleSwipe(enabled){control('swipe-auto').checked=enabled;fire('swipe-auto','change');}
function chooseMode(mode){modeButtons.find(n=>n.dataset.mode===mode).listeners.click();}
function tick(time){now=time;const pending=[...frames.values()];frames.clear();pending.forEach(action=>action(time));}
function close(actual,expected){assert.ok(Math.abs(Number(actual)-expected)<.00001,`${actual} should equal ${expected}`);}

api._bind();control('blend').value='0';api._setup();
assert.equal(control('blend-auto').checked,false,'Auto starts unchecked');
const originals=images();assert.equal(originals.length,2);
toggle(true);assert.equal(frames.size,1);
tick(125);assert.equal(control('blend').value,'25');assert.equal(control('blend-value').textContent,'25%');
close(originals[0].style.opacity,.75);close(originals[1].style.opacity,.25);
tick(500);assert.equal(control('blend').value,'100','one full traversal takes 500 ms');
tick(750);assert.equal(control('blend').value,'50','animation reverses');
tick(1000);assert.equal(control('blend').value,'0','round trip takes 1000 ms');
tick(3250);assert.equal(control('blend').value,'50','delayed frames use elapsed time');
assert.equal(images()[0],originals[0],'animation retains image nodes');assert.equal(images()[1],originals[1]);
toggle(false);assert.equal(frames.size,0);assert.equal(control('blend').value,'50','stop preserves position');

control('blend').value='40';toggle(true);toggle(true);assert.equal(frames.size,1,'only one loop runs');
tick(3550);assert.equal(control('blend').value,'100','starts at current position without jumping');
control('blend').value='20';fire('blend','input');
assert.equal(frames.size,0);assert.equal(control('blend-auto').checked,false,'manual movement stops Auto');
assert.equal(control('blend-value').textContent,'20%');close(images()[1].style.opacity,.2);
assert.equal(images()[0],originals[0],'manual changes also retain images');

api._setup('pcb');control('blend').value='0';toggle(true);tick(3800);
close(images()[0].style.opacity,.325);close(images()[1].style.opacity,.325);
modeButtons.find(n=>n.dataset.mode==='side').listeners.click();
assert.equal(frames.size,0);assert.equal(control('blend-auto').checked,false,'leaving Overlay stops Auto');
assert.equal(control('blend-control').hidden,true);
api._setup();toggle(true);tabButtons.find(n=>n.dataset.tab==='components').listeners.click();
assert.equal(frames.size,0);assert.equal(control('blend-auto').checked,false,'Components stops Auto');
api._setup();toggle(true);ctx.document.hidden=true;documentEvents.get('visibilitychange')();
assert.equal(frames.size,0);assert.equal(control('blend-auto').checked,false,'hidden document stops Auto');
ctx.document.hidden=false;toggle(true);api._clear();
assert.equal(frames.size,0);assert.equal(control('blend-auto').checked,false,'missing graphic stops Auto');

const html=fs.readFileSync(path.resolve(__dirname,'../frontend/index.html'),'utf8');
assert.match(html,/<output id="blend-value">[^<]*<\/output>\s*<label[^>]*>\s*<input(?=[^>]*id="blend-auto")(?=[^>]*type="checkbox")[^>]*>\s*Auto\s*<\/label>/,'Auto checkbox sits to the right of slider output');

api._setup();chooseMode('swipe');control('swipe').value='0';
const swipeImages=images(),swipeViewport=control('viewer').children[0];
toggleSwipe(true);assert.equal(frames.size,1);
tick(3925);assert.equal(control('swipe').value,'25');assert.equal(control('swipe-value').textContent,'25%');
assert.equal(swipeViewport.querySelector('.swipe-before').style.clipPath,'inset(0 75% 0 0)');
assert.equal(swipeViewport.querySelector('.swipe-after').style.clipPath,'inset(0 0 0 25%)');
assert.equal(swipeViewport.querySelector('.swipe-divider').style.left,'25%');
tick(4300);assert.equal(control('swipe').value,'100','Swipe traversal takes 500 ms');
tick(4550);assert.equal(control('swipe').value,'50','Swipe reverses');
tick(4800);assert.equal(control('swipe').value,'0','Swipe round trip takes 1000 ms');
tick(7050);assert.equal(control('swipe').value,'50','Swipe tolerates delayed frames');
assert.equal(images()[0],swipeImages[0]);assert.equal(images()[1],swipeImages[1]);
assert.equal(control('viewer').children[0],swipeViewport,'Swipe updates without rebuilding the viewer');
toggleSwipe(false);assert.equal(frames.size,0);assert.equal(control('swipe').value,'50');
toggleSwipe(true);control('swipe').value='30';fire('swipe','input');
assert.equal(frames.size,0);assert.equal(control('swipe-auto').checked,false,'manual Swipe stops Auto');
assert.equal(swipeViewport.querySelector('.swipe-divider').style.left,'30%');

api._setup('pcb');chooseMode('swipe');control('swipe').value='40';toggleSwipe(true);toggleSwipe(true);
assert.equal(frames.size,1,'Swipe cannot create duplicate loops');
tick(7350);assert.equal(control('swipe').value,'100','Swipe starts from current position');
images().forEach(image=>close(image.style.opacity,.65));
chooseMode('overlay');assert.equal(frames.size,0);assert.equal(control('swipe-auto').checked,false);
toggle(true);chooseMode('swipe');assert.equal(frames.size,0);assert.equal(control('blend-auto').checked,false,'switching between animated modes stops previous animation');
toggleSwipe(true);ctx.document.hidden=true;documentEvents.get('visibilitychange')();
assert.equal(frames.size,0);assert.equal(control('swipe-auto').checked,false);
ctx.document.hidden=false;toggleSwipe(true);tabButtons.find(n=>n.dataset.tab==='components').listeners.click();
assert.equal(frames.size,0);assert.equal(control('swipe-auto').checked,false);
api._setup();chooseMode('swipe');toggleSwipe(true);api._clear();
assert.equal(frames.size,0);assert.equal(control('swipe-auto').checked,false);
assert.match(html,/<output id="swipe-value">[^<]*<\/output>\s*<label[^>]*>\s*<input(?=[^>]*id="swipe-auto")(?=[^>]*type="checkbox")[^>]*>\s*Auto\s*<\/label>/,'Swipe Auto sits to the right of slider output');
console.log('PASS: Overlay and Swipe Auto timing, existing image updates, manual override and animation cleanup');
