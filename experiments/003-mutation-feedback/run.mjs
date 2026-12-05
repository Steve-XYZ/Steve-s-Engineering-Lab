import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {readFileSync,rmSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {performance} from "node:perf_hooks";
import {quote} from "./fee.mjs";
import {suite} from "./suite.mjs";
const cwd=fileURLToPath(new URL(".",import.meta.url));
const bin=fileURLToPath(new URL("../../node_modules/.bin/stryker",import.meta.url));
const heldout={
 rejectExact:(a,t,b)=>{const q=quote(a,t,b);return q&&q.total===b?null:q},
 roundUp:(a,t,b)=>{const q=quote(a,t,b);return q&&a%(t==="premium"?50:20)!==0&&q.fee<10?{fee:q.fee+1,total:q.total+1}:q},
 missingCap:(a,t,b)=>{const q=quote(a,t,b);const f=Math.floor(a/(t==="premium"?50:20));return q?{fee:f,total:a+f}:q},
 acceptFractionalBalance:(a,t,b)=>quote(a,t,Math.floor(b)),
 rejectUpperBoundary:(a,t,b)=>a===1000?null:quote(a,t,b)
};
const arms=[];
for(const mode of ["example","boundary","property"]) {
 suite(quote,mode);
 const external=Object.entries(heldout).filter(([_,fn])=>{try{suite(fn,mode);return false}catch{return true}}).map(([name])=>name);
 rmSync(cwd+"reports",{force:true,recursive:true});
 const started=performance.now();
 const result=spawnSync(bin,["run","stryker.config.json"],{cwd,env:{...process.env,LAB_MODE:mode},encoding:"utf8",timeout:180000,maxBuffer:10*1024*1024});
 if(result.status!==0) throw Error((result.stdout||"")+(result.stderr||"")+(result.error||""));
 const report=JSON.parse(readFileSync(cwd+"reports/mutation.json","utf8"));
 const counts={};
 const mutants=Object.values(report.files).flatMap(f=>f.mutants);
 for(const m of mutants) counts[m.status]=(counts[m.status]||0)+1;
 assert(mutants.length>0);
 arms.push({mode,counts,mutants:mutants.length,externalDetected:external.length,external,ms:performance.now()-started});
 console.log("EVIDENCE "+JSON.stringify({mode,mutants:mutants.map(m=>({id:m.id,status:m.status,mutatorName:m.mutatorName,replacement:m.replacement,location:m.location}))}));
}
assert(arms[2].counts.Killed>=arms[0].counts.Killed);
console.log("RESULT "+JSON.stringify({id:"003",heldoutFaults:Object.keys(heldout).length,arms}));

