method Split(total: nat, count: nat) returns (base: nat, extras: nat)
  requires count > 0
  ensures extras < count
  ensures count * base + extras == total
{
  base := total / count;
  extras := total % count;
  assert total == (total / count) * count + total % count;
}
method Share(base: nat, extras: nat, count: nat, index: nat) returns (amount: nat)
  requires extras < count
  requires index < count
  ensures base <= amount <= base + 1
  ensures (amount == base + 1) <==> (index < extras)
{
  if index < extras {
    amount := base + 1;
  } else {
    amount := base;
  }
}

