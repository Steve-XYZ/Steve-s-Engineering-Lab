import Std

set_option autoImplicit false

namespace Inventory

structure Stock where
  available : Nat
  reserved : Nat
  shipped : Nat
  deriving Repr, DecidableEq

inductive Command where
  | reserve (n : Nat)
  | cancel (n : Nat)
  | ship (n : Nat)
  deriving Repr

def total (s : Stock) : Nat := s.available + s.reserved + s.shipped

def step (s : Stock) (c : Command) : Stock :=
  match c with
  | .reserve n =>
    if n ≤ s.available then
      ⟨s.available - n, s.reserved + n, s.shipped⟩
    else s
  | .cancel n =>
    if n ≤ s.reserved then
      ⟨s.available + n, s.reserved - n, s.shipped⟩
    else s
  | .ship n =>
    if n ≤ s.reserved then
      ⟨s.available, s.reserved - n, s.shipped + n⟩
    else s

theorem step_conservation (s : Stock) (c : Command) :
    total (step s c) = total s := by
  cases c <;> simp only [step] <;> split <;> simp_all [total] <;> omega

def run (s : Stock) : List Command → Stock
  | [] => s
  | c :: cs => run (step s c) cs

theorem history_conservation (s : Stock) (cs : List Command) :
    total (run s cs) = total s := by
  induction cs generalizing s with
  | nil => rfl
  | cons c cs ih =>
    simp only [run]
    rw [ih, step_conservation]

theorem rejects_reservation (s : Stock) (n : Nat) (h : s.available < n) :
    step s (.reserve n) = s := by
  simp [step, show ¬ n ≤ s.available from by omega]

theorem rejects_shipping (s : Stock) (n : Nat) (h : s.reserved < n) :
    step s (.ship n) = s := by
  simp [step, show ¬ n ≤ s.reserved from by omega]

theorem rejects_cancellation (s : Stock) (n : Nat) (h : s.reserved < n) :
    step s (.cancel n) = s := by
  simp [step, show ¬ n ≤ s.reserved from by omega]

#print axioms history_conservation
#print axioms rejects_reservation
#print axioms rejects_shipping
#print axioms rejects_cancellation

end Inventory

