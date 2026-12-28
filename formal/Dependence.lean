import Std

/-!
A certificate supplies a feasible mixture and a list of signed prices on
observable features. An indicator for each possible deletion count and an
indicator for each deleted trace are the features in the application.

Use a common denominator for two rational laws. Prices and rewards are scaled
to integers. This proves weak duality and attainment for arbitrary finite
support. It does not assume that the algorithm proposing a solution is correct.
-/
namespace Manyworlds.Dependence

variable {Ω Key : Type}

abbrev Law (Ω : Type) := List (Ω × Nat)

def total (p : Law Ω) (v : Ω → Int) : Int :=
  (p.map fun a => (a.2 : Int) * v a.1).sum

def value (f : Key → Ω → Int) : List (Key × Int) → Ω → Int
  | [], _ => 0
  | (k,c) :: rest, w => c * f k w + value f rest w

theorem monotone (p : Law Ω) (v u : Ω → Int) (bound : ∀ w, v w ≤ u w) :
    total p v ≤ total p u := by
  induction p with
  | nil => exact Int.le_refl _
  | cons a tail ih =>
    simp only [total, List.map_cons, List.sum_cons] at *
    exact Int.add_le_add (Int.mul_le_mul_of_nonneg_left (bound a.1) (Int.natCast_nonneg _)) ih

theorem linear (p : Law Ω) (v u : Ω → Int) (c : Int) :
    total p (fun w => c * v w + u w) = c * total p v + total p u := by
  induction p with
  | nil => simp [total]
  | cons a tail ih =>
    simp only [total, List.map_cons, List.sum_cons] at *
    rw [ih, Int.mul_add, Int.mul_add, Int.mul_left_comm]
    omega

theorem same_price (p q : Law Ω) (f : Key → Ω → Int) (prices : List (Key × Int))
    (same : ∀ k, total p (f k) = total q (f k)) :
    total p (value f prices) = total q (value f prices) := by
  induction prices with
  | nil =>
    have zero (x : Law Ω) : total x (value f []) = 0 := by
      induction x with
      | nil => rfl
      | cons a t ih =>
        simp only [total, List.map_cons, List.sum_cons] at *
        rw [ih, value]
        simp
    exact (zero p).trans (zero q).symm
  | cons pair rest ih =>
    rcases pair with ⟨k, c⟩
    change total p (fun w => c * f k w + value f rest w) =
           total q (fun w => c * f k w + value f rest w)
    rw [linear, linear, same k, ih]

theorem tight (p : Law Ω) (v u : Ω → Int)
    (matches_support : ∀ a ∈ p, v a.1 = u a.1) : total p v = total p u := by
  unfold total
  congr 1
  apply List.map_congr_left
  intro a h
  rw [matches_support a h]

/-- A pointwise upper bound tight on the witness is an attained optimum.
Use the negative indicator as reward to certify the other endpoint. -/
theorem attained (witness competitor : Law Ω) (f : Key → Ω → Int)
    (prices : List (Key × Int)) (reward : Ω → Int)
    (same : ∀ k, total competitor (f k) = total witness (f k))
    (majorizes : ∀ w, reward w ≤ value f prices w)
    (equal_on_support : ∀ a ∈ witness, reward a.1 = value f prices a.1) :
    total competitor reward ≤ total witness reward := by
  calc
    _ ≤ total competitor (value f prices) := monotone _ _ _ majorizes
    _ = total witness (value f prices) := same_price _ _ _ _ same
    _ = _ := (tight _ _ _ equal_on_support).symm

#print axioms attained
end Manyworlds.Dependence
