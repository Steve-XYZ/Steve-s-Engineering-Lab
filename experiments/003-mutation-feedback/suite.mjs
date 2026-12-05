import assert from "node:assert/strict";
import fc from "fast-check";
export function spec(a,t,b) {
 if (!Number.isInteger(a)||a<1||a>1000||!Number.isInteger(b)||b<0||!["standard","premium"].includes(t)) return null;
 const f=Math.min(10,Math.floor(a/(t==="premium"?50:20)));
 return a+f<=b?{fee:f,total:a+f}:null;
}
const examples=[[100,"standard",200],[100,"premium",200],[100,"standard",90],[0,"standard",200],[100,"unknown",200]];
const boundaries=[[1,"standard",1],[20,"standard",21],[199,"standard",208],[200,"standard",210],[201,"standard",211],[1000,"premium",1010],[1001,"standard",2000],[0.5,"standard",10],[-1,"premium",10],[20,"standard",20],[20,"standard",21],[50,"premium",51],[19,"standard",19],[20,"standard",-1],[20,"standard",22.5]];
export function suite(quote,mode) {
 for(const args of mode==="example"?examples:[...examples,...boundaries]) assert.deepEqual(quote(...args),spec(...args));
 if(mode==="property") fc.assert(fc.property(fc.oneof(fc.integer({min:-10,max:1100}),fc.double({noNaN:true,min:0,max:1100})),fc.constantFrom("standard","premium","unknown"),fc.integer({min:-5,max:1200}),(a,t,b)=>assert.deepEqual(quote(a,t,b),spec(a,t,b))),{seed:42,numRuns:300});
}

