const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const load=name=>require(require.resolve(name,{paths:[path.resolve(__dirname,'../frontend')]}));
const file=path.resolve(__dirname,'../frontend/src/app.ts');
const suffix=`
export function _setup(){repo='/local';sourceInfo={};get('project').value='board.kicad_pro';get('base-ref').value='HEAD';get('head-ref').value='HEAD';selectJob=async()=>{};}
export function _rows(){return get('commit-list').children;}
export async function _load(append=false){await loadCommits(append);}
export async function _generate(){await generate();}
export function _history(input){jobs=[{id:'one',input,status:'ready',created:'2026-12-01'}];renderHistory();return get('history-list').children;}
export function _result(data){manifest=data;renderFileControls=()=>{};renderComponents=()=>{};renderGraphics=()=>{};selectFile=()=>{};renderResult();}
`;
const code=load('@babel/core').transformSync(fs.readFileSync(file,'utf8')+suffix,{filename:file,plugins:[load('@babel/plugin-transform-typescript'),load('@babel/plugin-transform-modules-commonjs')]}).code;
const nodes=new Map();
function node(){return {value:'',checked:false,hidden:false,disabled:false,textContent:'',children:[],listeners:{},classList:{toggle(){}},append(...items){this.children.push(...items);},replaceChildren(...items){this.children=items;},setAttribute(name,value){this[name]=value;},addEventListener(name,action){this.listeners[name]=action;}};}
const ctx={exports:{},console,URLSearchParams,Set,Map,setTimeout,clearTimeout,localStorage:{getItem:()=>'',setItem(){}},window:{}};
vm.runInNewContext(code,ctx);
ctx.document={getElementById(id){if(!nodes.has(id))nodes.set(id,node());return nodes.get(id);},createElement:()=>node(),querySelectorAll:()=>[]};
const api=ctx.exports;
const working={sha:'WORKTREE',subject:'Working tree (uncommitted changes)',message:'Saved on disk. Save in KiCad first.',author:'Local files',date:''};
const commit={sha:'a'.repeat(40),subject:'Initial',message:'Initial',author:'Test',date:'2026-12-01'};
function respond(data){ctx.fetch=async()=>({ok:true,json:async()=>data});}
(async()=>{
  api._setup();
  respond({commits:[commit],more:true,working_tree:working});await api._load();
  let rows=api._rows();
  assert.equal(rows.length,2,'working tree is pinned above commits');
  assert.equal(rows[0].children[0].children[0].textContent,working.subject);
  assert.match(rows[0].title,/Save in KiCad/);
  const choices=rows[0].children[1].children;
  choices[1].listeners.change();assert.equal(nodes.get('head-ref').value,'WORKTREE','New radio selects saved files');
  choices[0].listeners.change();assert.equal(nodes.get('base-ref').value,'WORKTREE','Old radio also selects saved files');
  const calls=[];
  ctx.fetch=async(url,options)=>{calls.push({url,options});return {ok:true,json:async()=>({id:'job',input:JSON.parse(options.body),status:'queued',created:'2026-12-01'})};};
  await api._generate();
  assert.equal(JSON.parse(calls[0].options.body).head,'WORKTREE');
  assert.equal(JSON.parse(calls[0].options.body).base,'WORKTREE');
  ctx.fetch=async url=>{calls.push({url});return {ok:true,json:async()=>({commits:[{...commit,sha:'b'.repeat(40)}],more:false,working_tree:working})};};
  await api._load(true);rows=api._rows();
  assert.equal(rows.length,3,'appending commits never duplicates pinned row');
  assert.equal(new URLSearchParams(calls.at(-1).url.split('?')[1]).get('offset'),'1','offset counts commits only');
  respond({commits:[],more:false,working_tree:working});await api._load();
  assert.equal(api._rows()[0].children[0].children[0].textContent,working.subject,'working tree stays visible with no matching commits');
  respond({commits:[commit],more:false,working_tree:null});await api._load();
  assert.equal(api._rows().length,1,'remote response clears working tree option');
  assert.equal(api._rows()[0].children[0].children[0].textContent,'Initial');
  const history=api._history({repo:'/local',project:'board.kicad_pro',base:commit.sha,head:'WORKTREE'});
  assert.match(history[0].children[0].children[2].textContent,/Working tree/,'saved comparisons have readable working tree labels');
  api._result({repo:'/local',project:'board.kicad_pro',base:commit.sha,head:'WORKTREE',files:[],components:{sch:[],pcb:[]},revisions:{base:commit,head:{...working,date:'2026-12-01',message:'Snapshot SHA-256: abc\nHEAD: def'}}});
  assert.equal(nodes.get('result-head').textContent,working.subject);
  assert.match(nodes.get('result-head').title,/Snapshot SHA-256: abc/);
  console.log('PASS: working tree selection, request payloads, pinned pagination and saved labels');
})().catch(error=>{console.error(error);process.exitCode=1;});
