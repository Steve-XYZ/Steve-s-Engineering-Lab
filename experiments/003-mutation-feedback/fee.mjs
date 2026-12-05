export function quote(amount,tier,balance) {
 if (!Number.isInteger(amount) || amount<1 || amount>1000) return null;
 if (!Number.isInteger(balance) || balance<0) return null;
 if (tier!=="standard" && tier!=="premium") return null;
 const fee=Math.min(10,Math.floor(amount*(tier==="premium"?2:5)/100));
 if (amount+fee>balance) return null;
 return {fee,total:amount+fee};
}

