export const op = (kind, id, a=0, b=1, n=1, ref=0) => ({kind,id,a,b,n,ref});
const isAccount = a => a === 0 || a === 1;
const zero = () => [0,0];
const sum = (a,b) => a.map((x,i)=>x+b[i]);
export function oracle(ops) {
  const accepted = [];
  const out = [];
  const balances = () => accepted.reduce((b,e)=>sum(b,e.delta),[10,0]);
  for (const x of ops) {
    let status = "rejected";
    if (accepted.some(e=>e.id===x.id)) status="duplicate";
    else {
      let delta = null;
      if (x.kind==="reverse") {
        const original=accepted.find(e=>e.id===x.ref && e.kind!=="reverse");
        if (original && !accepted.some(e=>e.kind==="reverse" && e.ref===x.ref))
          delta=original.delta.map(n=>-n);
      } else if (Number.isInteger(x.n) && x.n>0 && isAccount(x.a)) {
        if (x.kind==="deposit") { delta=zero(); delta[x.a]=x.n; }
        if (x.kind==="withdraw") { delta=zero(); delta[x.a]=-x.n; }
        if (x.kind==="transfer" && isAccount(x.b) && x.a!==x.b) {
          delta=zero(); delta[x.a]=-x.n; delta[x.b]=x.n;
        }
      }
      if (delta && sum(balances(),delta).every(n=>n>=0)) {
        accepted.push({...x,delta}); status="accepted";
      }
    }
    out.push([status,balances()]);
  }
  return out;
}

export function candidate(ops,fault="clean") {
  const balances=[10,0], seen=new Set(), records=new Map(), reversed=new Set();
  const out=[];
  for (const x of ops) {
    let status="rejected", delta=null;
    const bypass=(fault==="duplicate_"+x.kind);
    if (seen.has(x.id) && !bypass) status="duplicate";
    else {
      if (x.kind==="reverse") {
        const target=records.get(x.ref);
        if (target && (target.kind!=="reverse" || fault==="reverse_reversal")
          && (!reversed.has(x.ref) || fault==="reverse_twice")) {
          delta=target.delta.map(n=>fault==="reverse_sign"?n:-n);
          if (fault==="reverse_half") delta=delta.map(n=>Math.trunc(n/2));
        } else if (!target && fault==="reverse_unknown") delta=[0,0];
      } else {
        const validN=(Number.isInteger(x.n)||fault==="fraction") &&
          (x.n>0 || (fault==="zero"&&x.n===0) || (fault==="negative"&&x.n<0));
        const a=isAccount(x.a)?x.a:fault==="bad_source"?0:-1;
        const b=isAccount(x.b)?x.b:fault==="bad_destination"?1:-1;
        if (validN && a>=0) {
          delta=zero();
          if (x.kind==="deposit") delta[a]=x.n+(fault==="deposit_offbyone"?1:0);
          else if (x.kind==="withdraw") delta[a]=-x.n+(fault==="withdraw_offbyone"?1:0);
          else if (x.kind==="transfer" && b>=0 && (a!==b || fault==="self_transfer")) {
            if (fault!=="no_debit") delta[a]-=x.n;
            if (fault!=="no_credit") delta[b]+=x.n+(fault==="credit_extra"?1:fault==="credit_short"?-1:0);
          } else delta=null;
        }
      }
      if (delta) {
        const next=sum(balances,delta);
        const insufficient=next.some(n=>n<0) ||
          (fault==="reject_exact" && x.kind==="withdraw" && next[x.a]===0);
        const allow=(fault==="overdraw_"+x.kind);
        if (!insufficient || allow) {
          balances.splice(0,2,...next);
          seen.add(x.id);
          records.set(x.id,{kind:x.kind,delta});
          if (x.kind==="reverse") reversed.add(x.ref);
          status="accepted";
        }
      }
      if (status==="rejected" && fault==="reserve_rejected_id") seen.add(x.id);
    }
    out.push([status,[...balances]]);
  }
  return out;
}
export const examples=[
  [op("deposit",1,0,1,5)], [op("withdraw",1,0,1,2)],
  [op("transfer",1,0,1,3)], [op("transfer",1,1,0,1)],
  [op("withdraw",1,0,1,11)], [op("deposit",1,0,1,5),op("deposit",1,0,1,5)],
  [op("transfer",1,0,1,5),op("reverse",2,0,1,1,1)],
  [op("deposit",1,1,0,2),op("withdraw",2,1,0,1)],
  [op("withdraw",1,0,1,0)], [op("reverse",1,0,1,1,8)]
];
const d=(id=1,n=2)=>op("deposit",id,0,1,n);
const w=(id=1,n=2)=>op("withdraw",id,0,1,n);
const t=(id=1,n=2)=>op("transfer",id,0,1,n);
const r=(id=2,ref=1)=>op("reverse",id,0,1,1,ref);
export const witnesses={
 duplicate_deposit:[d(),d()], duplicate_withdraw:[w(),w()], duplicate_transfer:[t(),t()],
 duplicate_reverse:[t(),r(),t(3),op("reverse",2,0,1,1,3)],
 reject_exact:[w(1,10)], overdraw_withdraw:[w(1,11)], overdraw_transfer:[t(1,11)],
 zero:[d(1,0)], negative:[d(1,-1)], fraction:[d(1,0.5)],
 bad_source:[op("deposit",1,-1,1,2)], bad_destination:[op("transfer",1,0,2,2)],
 self_transfer:[op("transfer",1,0,0,2)], no_debit:[t()], no_credit:[t()],
 credit_extra:[t()], credit_short:[t()], deposit_offbyone:[d()], withdraw_offbyone:[w()],
 reverse_twice:[t(),r(),t(3),r(4)], reverse_sign:[d(),r()],
 reverse_half:[d(1,3),r()], reverse_unknown:[r()], reverse_reversal:[t(),r(),r(3,2)],
 reserve_rejected_id:[w(1,11),d(1)], overdraw_reverse:[d(1,5),w(2,15),r(3,1)]
};
// Choose 24 primary faults; two additional witnessed controls remain visible.
export const faults=Object.keys(witnesses).filter(k=>!["deposit_offbyone","withdraw_offbyone"].includes(k));
export const agrees=(ops,fault="clean")=>JSON.stringify(oracle(ops))===JSON.stringify(candidate(ops,fault));

