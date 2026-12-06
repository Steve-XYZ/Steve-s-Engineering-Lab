import Std

set_option autoImplicit false

namespace Model

structure Stock where
  available : Nat
  held : Nat
  shipped : Nat
  deriving Repr, DecidableEq

inductive Move where
  | reserve (n : Nat)
  | release (n : Nat)
  | ship (n : Nat)

def total (s : Stock) : Nat := s.available + s.held + s.shipped

def move (s : Stock) (c : Move) : Stock :=
  match c with
  | .reserve n =>
    if n ≤ s.available then ⟨s.available - n, s.held + n, s.shipped⟩ else s
  | .release n =>
    if n ≤ s.held then ⟨s.available + n, s.held - n, s.shipped⟩ else s
  | .ship n =>
    if n ≤ s.held then ⟨s.available, s.held - n, s.shipped + n⟩ else s

theorem move_conservation (s : Stock) (c : Move) : total (move s c) = total s := by
  cases c <;> simp only [move] <;> split <;> simp_all [total] <;> omega

inductive Order where
  | absent
  | held (n : Nat)
  | shipped (n : Nat)
  | released (n : Nat)
  deriving Repr, DecidableEq

inductive Action where
  | reserve
  | ship
  | release
  deriving Repr

structure Request where
  tenant : Nat
  order : Nat
  action : Action
  qty : Nat

structure Tenant where
  stock : Stock
  orders : Nat → Order

def initial (n : Nat) : Tenant := ⟨⟨n,0,0⟩, fun _ => .absent⟩

def decision (t : Tenant) (r : Request) : Option (Move × Order) :=
  match r.action, t.orders r.order with
  | .reserve, .absent =>
      if 0 < r.qty ∧ r.qty ≤ t.stock.available then some (.reserve r.qty, .held r.qty) else none
  | .ship, .held n =>
      if n = r.qty ∧ n ≤ t.stock.held then some (.ship n, .shipped n) else none
  | .release, .held n =>
      if n = r.qty ∧ n ≤ t.stock.held then some (.release n, .released n) else none
  | _, _ => none

def applyTenant (t : Tenant) (r : Request) : Tenant :=
  match decision t r with
  | none => t
  | some (m,o) => ⟨move t.stock m, fun id => if id = r.order then o else t.orders id⟩

theorem tenant_conservation (t : Tenant) (r : Request) :
    total (applyTenant t r).stock = total t.stock := by
  unfold applyTenant
  split
  · rfl
  · exact move_conservation _ _

theorem unrelated_order (t : Tenant) (r : Request) (id : Nat) (h : id ≠ r.order) :
    (applyTenant t r).orders id = t.orders id := by
  unfold applyTenant
  split <;> simp [h]

abbrev World := Nat → Tenant

def apply (s : World) (r : Request) : World :=
  fun tenant => if tenant = r.tenant then applyTenant (s tenant) r else s tenant

theorem tenant_frame (s : World) (r : Request) (id : Nat) (h : id ≠ r.tenant) :
    apply s r id = s id := by
  simp [apply, h]

theorem world_conservation (s : World) (r : Request) (id : Nat) :
    total (apply s r id).stock = total (s id).stock := by
  unfold apply
  split
  · exact tenant_conservation _ _
  · rfl

def run (s : World) : List Request → World
  | [] => s
  | r :: rs => run (apply s r) rs

theorem history_conservation (s : World) (rs : List Request) (id : Nat) :
    total (run s rs id).stock = total (s id).stock := by
  induction rs generalizing s with
  | nil => rfl
  | cons r rs ih =>
    simp only [run]
    rw [ih, world_conservation]

theorem duplicate_reserve (t : Tenant) (r : Request) (n : Nat)
    (ha : r.action = .reserve) (ho : t.orders r.order = .held n) :
    applyTenant t r = t := by
  simp [applyTenant, decision, ha, ho]

theorem shipped_terminal (t : Tenant) (r : Request) (n : Nat)
    (ho : t.orders r.order = .shipped n) : applyTenant t r = t := by
  cases ha : r.action <;> simp [applyTenant, decision, ha, ho]

theorem released_terminal (t : Tenant) (r : Request) (n : Nat)
    (ho : t.orders r.order = .released n) : applyTenant t r = t := by
  cases ha : r.action <;> simp [applyTenant, decision, ha, ho]

#print axioms history_conservation
#print axioms tenant_frame
#print axioms unrelated_order
#print axioms duplicate_reserve
#print axioms shipped_terminal
#print axioms released_terminal

def parseNat (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw (IO.userError s!"invalid natural: {s}")

def parse (line : String) : IO Request := do
  match line.splitOn "," with
  | [tenant, id, action, qty] =>
    let a ← match action with
      | "reserve" => pure Action.reserve
      | "ship" => pure Action.ship
      | "release" => pure Action.release
      | _ => throw (IO.userError "invalid action")
    return ⟨← parseNat tenant, ← parseNat id, a, ← parseNat qty⟩
  | _ => throw (IO.userError s!"invalid row: {line}")

def orderText (o : Order) : String :=
  match o with
  | .absent => "absent,0"
  | .held n => s!"held,{n}"
  | .shipped n => s!"shipped,{n}"
  | .released n => s!"released,{n}"

def main (args : List String) : IO Unit := do
  let [path] := args | throw (IO.userError "usage: lean --run Model.lean journal.csv")
  let lines ← IO.FS.lines path
  let mut world : World := fun t => initial (if t == 0 then 5 else 7)
  let mut keys : List (Nat × Nat) := []
  for line in lines do
    let r ← parse line
    if r.tenant > 1 then throw (IO.userError "unknown tenant")
    world := apply world r
    if !(keys.contains (r.tenant,r.order)) then keys := (r.tenant,r.order) :: keys
  for tenant in [0,1] do
    let s := (world tenant).stock
    IO.println s!"STOCK,{tenant},{s.available},{s.held},{s.shipped}"
  for (tenant,id) in keys do
    IO.println s!"ORDER,{tenant},{id},{orderText ((world tenant).orders id)}"

end Model

def main (args : List String) : IO Unit := Model.main args
