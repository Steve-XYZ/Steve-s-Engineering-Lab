import assert from "node:assert/strict";
import {mkdtempSync, mkdirSync,writeFileSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {fileURLToPath} from "node:url";
import {spawnSync} from "node:child_process";
const bin=fileURLToPath(new URL("../../node_modules/.bin/depcruise",import.meta.url));
const config={forbidden:[
 {name:"domain-isolation",severity:"error",from:{path:"^src/domain/"},to:{path:"^src/(app|infra)/"}},
 {name:"app-port",severity:"error",from:{path:"^src/app/"},to:{path:"^src/infra/"}},
 {name:"no-cycle",severity:"error",from:{},to:{circular:true}},
 {name:"resolved",severity:"error",from:{},to:{couldNotResolve:true}}
],options:{doNotFollow:{path:"node_modules"}}};
const base={
 "src/domain/money.mjs":"export const zero = 0;",
 "src/app/service.mjs":"import {zero} from '../domain/money.mjs'; export const value = zero;",
 "src/infra/store.mjs":"export const store = 1;",
 "src/main.mjs":"import {value} from './app/service.mjs'; import {store} from './infra/store.mjs'; export const boot = value + store;"
};
const cases=[
 ["clean",{},null],
 ["domain_infra",{"src/domain/money.mjs":"import '../infra/store.mjs'; export const zero=0;"}, "domain-isolation"],
 ["domain_app",{"src/domain/money.mjs":"import '../app/service.mjs'; export const zero=0;"}, "domain-isolation"],
 ["app_infra",{"src/app/service.mjs":"import '../infra/store.mjs'; export const value=0;"}, "app-port"],
 ["cycle",{"src/infra/store.mjs":"import './other.mjs'; export const store=1;","src/infra/other.mjs":"import './store.mjs';"},"no-cycle"],
 ["missing",{"src/app/service.mjs":"import './missing.mjs'; export const value=0;"},"resolved"]
];
const result=[];
for(const [name,changes,rule] of cases) {
 const dir=mkdtempSync(join(tmpdir(),"lab005-"));
 try {
  const files={...base,...changes};
  for(const [path,code] of Object.entries(files)) {
   mkdirSync(join(dir,path,".."),{recursive:true});writeFileSync(join(dir,path),code);
   assert.equal(spawnSync(process.execPath,["--check",join(dir,path)]).status,0);
  }
  writeFileSync(join(dir,"config.cjs"),"module.exports="+JSON.stringify(config));
  const p=spawnSync(bin,["--config","config.cjs","--output-type","json","src"],{cwd:dir,encoding:"utf8",maxBuffer:1024*1024});
  const j=JSON.parse(p.stdout);
  const names=j.summary.violations.map(x=>x.rule.name);
  // JSON is an evidence reporter, not a build gate. The err reporter returns
  // the number of errors; a case can violate more than one rule.
  assert.equal(p.status,0,"JSON report failed");
  const gate=spawnSync(bin,["--config","config.cjs","--output-type","err","src"],{cwd:dir,encoding:"utf8",maxBuffer:1024*1024});
  const errors=j.summary.violations.filter(v=>v.rule.severity==="error").length;
  assert.equal(gate.status,Math.min(errors,255),gate.stdout+" "+gate.stderr);
  if(rule) {assert(names.includes(rule),name+" expected "+rule);assert(errors>0);}
  else {assert.equal(errors,0);assert.equal(names.length,0);}
  result.push({name,expected:rule,observed:names,gateExit:gate.status});
 } finally {rmSync(dir,{recursive:true,force:true});}
}
console.log("RESULT "+JSON.stringify({id:"005",faults:cases.length-1,syntaxDetected:0,rulesDetected:result.filter(r=>r.expected&&r.observed.includes(r.expected)).length,cleanFalsePositives:0,cases:result}));

