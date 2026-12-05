import Std
set_option autoImplicit false
namespace Access

inductive Principal where
  | admin (tenant : Nat)
  | member (tenant : Nat)

abbrev State := Nat → Nat → Bool

structure Request where
  tenant : Nat
  user : Nat
  grant : Bool

def allowed (p : Principal) (r : Request) : Bool :=
  match p with
  | .admin t => decide (t = r.tenant)
  | .member _ => false

def apply (s : State) (p : Principal) (r : Request) : State :=
  if allowed p r then
    fun t u => if t = r.tenant ∧ u = r.user then r.grant else s t u
  else s

theorem admin_frame (s : State) (a : Nat) (r : Request) (t u : Nat)
    (h : t ≠ a) : apply s (.admin a) r t u = s t u := by
  by_cases ha : a = r.tenant
  · have ht : t ≠ r.tenant := by omega
    simp [apply, allowed, ha, ht]
  · simp [apply, allowed, ha]

theorem user_frame (s : State) (p : Principal) (r : Request) (t u : Nat)
    (h : u ≠ r.user) : apply s p r t u = s t u := by
  unfold apply
  split <;> simp [h]

theorem member_noop (s : State) (a : Nat) (r : Request) :
    apply s (.member a) r = s := by
  simp [apply, allowed]

theorem admin_can_grant_or_revoke (s : State) (r : Request) :
    apply s (.admin r.tenant) r r.tenant r.user = r.grant := by
  simp [apply, allowed]

def run (s : State) (p : Principal) : List Request → State
  | [] => s
  | r :: rs => run (apply s p r) p rs

theorem admin_history_frame (s : State) (a : Nat) (rs : List Request)
    (t u : Nat) (h : t ≠ a) : run s (.admin a) rs t u = s t u := by
  induction rs generalizing s with
  | nil => rfl
  | cons r rs ih =>
    simp only [run]
    rw [ih, admin_frame s a r t u h]

theorem member_history_noop (s : State) (a : Nat) (rs : List Request) :
    run s (.member a) rs = s := by
  induction rs generalizing s with
  | nil => rfl
  | cons r rs ih =>
    simp only [run]
    rw [ih, member_noop]

#print axioms admin_history_frame
#print axioms member_history_noop
#print axioms user_frame
#print axioms admin_can_grant_or_revoke
end Access

