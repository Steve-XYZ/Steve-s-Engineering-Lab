import assert from "node:assert/strict";
import fc from "fast-check";
import {performance} from "node:perf_hooks";
import {examples,witnesses,faults,agrees} from "./ledger.mjs";
const seedList=[42,81,113,291];
const arb=fc.array(fc.record({
 kind:fc.constantFrom("deposit","withdraw","transfer","reverse"),
 id:fc.integer({min:0,max:5}), a:fc.constantFrom(0,0,0,1,1,-1,2),
 b:fc.constantFrom(1,1,1,0,0,-1,2),
 n:fc.constantFrom(1,2,3,5,10,11,0,-1,0.5),
 ref:fc.integer({min:0,max:5})
}),{minLength:1,maxLength:30});
function property(fault) {
 let trials=0;
 for(const seed of seedList) {
  const p=fc.property(arb,ops=>agrees(ops,fault));
  const result=fc.check(p,{seed,numRuns:500});
  trials+=result.numRuns;
  if(result.failed) {
   const replay=fc.check(p,{seed:result.seed,path:result.counterexamplePath,numRuns:500,endOnFailure:true});
   assert(replay.failed,"counterexample must replay");
   return {failed:true,trials,seed:result.seed,path:result.counterexamplePath,
    counterexample:result.counterexample[0],shrinks:result.numShrinks};
  }
 }
 return {failed:false,trials};
}
assert.equal(faults.length,24);
assert(examples.every(ops=>agrees(ops)));
assert(!property("clean").failed);
const rows=[];
for(const fault of faults) {
 assert(!agrees(witnesses[fault],fault), "equivalent fault "+fault);
 const start=performance.now();
 const example=examples.some(ops=>!agrees(ops,fault));
 const baselineMs=performance.now()-start;
 const start2=performance.now();
 const generated=property(fault);
 rows.push({fault,example,generated,baselineMs,generatedMs:performance.now()-start2});
}
const baseline=rows.filter(r=>r.example).length;
const candidate=rows.filter(r=>r.example||r.generated.failed).length;
console.log("EVIDENCE "+JSON.stringify(rows));
console.log("RESULT "+JSON.stringify({id:"002",faults:rows.length,examples:examples.length,exampleDetected:baseline,combinedDetected:candidate,generatedDetected:rows.filter(r=>r.generated.failed).length,cleanFalsePositives:0,seedList,maxRunsPerFault:2000,exampleMs:rows.reduce((s,r)=>s+r.baselineMs,0),generatedMs:rows.reduce((s,r)=>s+r.generatedMs,0),survivors:rows.filter(r=>!r.example&&!r.generated.failed).map(r=>r.fault)}));

