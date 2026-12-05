import {Schema,Either} from "effect";
type Loose={status:string;receipt?:string;reason?:string};
type Strict=
 | {status:"pending";receipt?:never;reason?:never}
 | {status:"completed";receipt:string;reason?:never}
 | {status:"failed";reason:string;receipt?:never};
const loose:Loose[]=[{status:"unknown"},{status:"completed"},{status:"failed"},
 {status:"pending",receipt:"r"},{status:"completed",receipt:"r",reason:"e"},{status:"failed",reason:"e",receipt:"r"}];
if(false as boolean) {
 // @ts-expect-error unknown state
 const a:Strict={status:"unknown"};
 // @ts-expect-error missing receipt
 const b:Strict={status:"completed"};
 // @ts-expect-error missing reason
 const c:Strict={status:"failed"};
 // @ts-expect-error pending receipt
 const d:Strict={status:"pending",receipt:"r"};
 // @ts-expect-error contradictory completed state
 const e:Strict={status:"completed",receipt:"r",reason:"e"};
 // @ts-expect-error contradictory failure state
 const f:Strict={status:"failed",reason:"e",receipt:"r"};
 void [a,b,c,d,e,f];
}
const valid:Strict[]=[{status:"pending"},{status:"completed",receipt:"r"},{status:"failed",reason:"e"}];
const nonEmpty=Schema.String.pipe(Schema.minLength(1));
const Payment=Schema.Union(
 Schema.Struct({status:Schema.Literal("pending")}),
 Schema.Struct({status:Schema.Literal("completed"),receipt:nonEmpty}),
 Schema.Struct({status:Schema.Literal("failed"),reason:nonEmpty})
);
const decode=Schema.decodeUnknownEither(Payment,{onExcessProperty:"error"});
const invalid:unknown[]=[...loose,{status:"completed",receipt:""},{status:"failed",reason:""},
 {status:"completed",receipt:42},{status:"pending",extra:true},{status:"failed",reason:null},null];
function baseline(x:unknown) {
 if(!x||typeof x!=="object"||!("status" in x)||typeof x.status!=="string")return false;
 return (!("receipt" in x)||typeof x.receipt==="string")&&(!("reason" in x)||typeof x.reason==="string");
}
const baselineRejected=invalid.filter(x=>!baseline(x)).length;
const schemaRejected=invalid.filter(x=>Either.isLeft(decode(x))).length;
if(valid.some(x=>Either.isLeft(decode(x)))||schemaRejected!==invalid.length)throw Error("schema contract failed");
console.log("RESULT "+JSON.stringify({id:"004",staticNegativeCases:loose.length,validRuntime:valid.length,invalidRuntime:invalid.length,baselineRejected,schemaRejected,cleanFalsePositives:0}));

