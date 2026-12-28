import Std

/-!
A threshold proof of cardinality minimality for one target at a time.
Each rival contributes one list per channel. With disjoint ownership,
the sum of channel deletion counts is a lower bound on the number of removed
records. A priority bit is one if the rival wins a tie against the target.
-/

namespace Manyworlds.Target

abbrev Desc (xs : List Nat) := xs.Pairwise (fun x y => y ≤ x)
def value (r : Nat) (xs : List Nat) := (xs.take r).sum

theorem head_bound {a : Nat} {xs : List Nat} (h : Desc (a :: xs))
    (d : Nat) (length : d ≤ xs.length) :
    ∃ b, b ≤ a ∧ (a :: xs).drop d = b :: xs.drop d := by
  have hd : d < (a :: xs).length := by simp; omega
  refine ⟨(a :: xs)[d], ?_, ?_⟩
  · have member := List.getElem_mem hd
    rcases List.mem_cons.mp member with eq | tail
    · exact Nat.le_of_eq eq
    · exact (List.pairwise_cons.mp h).1 _ tail
  · rw [List.drop_eq_getElem_cons hd, List.drop_succ_cons]

/-- The d strongest deletions minimize the surviving top-r sum. -/
theorem floor {ys xs : List Nat} (sub : ys.Sublist xs) (sorted : Desc xs) (r : Nat) :
    value r (xs.drop (xs.length - ys.length)) ≤ value r ys := by
  induction sub generalizing r with
  | slnil => simp [value]
  | @cons ys xs a trail ih =>
    have len := trail.length_le
    have tail := (List.pairwise_cons.mp sorted).2
    have step : (a :: xs).length - ys.length = (xs.length - ys.length) + 1 := by
      simp only [List.length_cons]
      omega
    rw [step, List.drop_succ_cons]
    exact ih tail r
  | @cons_cons ys xs a trail ih =>
    have tail := (List.pairwise_cons.mp sorted).2
    obtain ⟨b, bound, eq⟩ := head_bound sorted (xs.length - ys.length) (by omega)
    have same : (a :: xs).length - (a :: ys).length = xs.length - ys.length := by simp
    rw [same, eq]
    cases r with
    | zero => simp [value]
    | succ r =>
      have smaller := ih tail r
      simp only [value,List.take_succ_cons,List.sum_cons] at *
      omega

theorem prepend {a : Nat} {xs : List Nat} (h : Desc (a :: xs)) (r : Nat) :
    value r xs ≤ value r (a :: xs) := by
  induction r generalizing a xs with
  | zero => simp [value]
  | succ r smaller =>
    cases xs with
    | nil => simp [value]
    | cons b bs =>
      have bounds := List.pairwise_cons.mp h
      have ab := bounds.1 b (by simp)
      have step := smaller bounds.2
      simp only [value,List.take_succ_cons,List.sum_cons] at *
      omega

theorem no_gain {ys xs : List Nat} (sub : ys.Sublist xs) (sorted : Desc xs) (r : Nat) :
    value r ys ≤ value r xs := by
  induction sub generalizing r with
  | slnil => simp
  | cons a trail ih =>
    exact Nat.le_trans (ih (List.pairwise_cons.mp sorted).2 r) (prepend sorted r)
  | cons_cons a trail ih =>
    cases r with
    | zero => simp [value]
    | succ r =>
      have s := ih (List.pairwise_cons.mp sorted).2 r
      simp only [value,List.take_succ_cons,List.sum_cons] at *
      omega

structure Rival where
  initial : List Nat
  remainder : List Nat
  toll : Nat
  bias : Nat

def Valid (r target : Nat) (q : Rival) : Prop :=
  Desc q.initial ∧ q.remainder.Sublist q.initial ∧ q.toll ≤ q.initial.length ∧
  value r (q.initial.drop q.toll) + q.bias ≤ target ∧
  ∀ j < q.toll, target < value r (q.initial.drop j) + q.bias

def removed (q : Rival) := q.initial.length - q.remainder.length

theorem least_channel {q : Rival} {r target actual : Nat} (good : Valid r target q)
    (weaker : actual ≤ target) (wins : value r q.remainder + q.bias ≤ actual) :
    q.toll ≤ removed q := by
  obtain ⟨sorted, sub, _, _, least⟩ := good
  have bound := floor sub sorted r
  unfold removed
  apply Nat.le_of_not_lt
  intro falseCost
  have bad := least (q.initial.length - q.remainder.length) falseCost
  omega

/-- Given a target-score upper bound and independent channels, add up the
least prefix sizes. The chosen prefixes win at the original target score,
and no alternative win, even after weakening the target, costs less. -/
theorem least_target {r target actual : Nat} (qs : List Rival)
    (valid : ∀ q ∈ qs, Valid r target q)
    (weaker : actual ≤ target)
    (wins : ∀ q ∈ qs, value r q.remainder + q.bias ≤ actual) :
    (∀ q ∈ qs, value r (q.initial.drop q.toll) + q.bias ≤ target) ∧
    (qs.map Rival.toll).sum ≤ (qs.map removed).sum := by
  constructor
  · intro q mem
    exact (valid q mem).2.2.2.1
  · induction qs with
    | nil => simp
    | cons a tail ih =>
      have first := least_channel (valid a (by simp)) weaker (wins a (by simp))
      have rest := ih (fun q h => valid q (by simp [h])) (fun q h => wins q (by simp [h]))
      simp only [List.map_cons,List.sum_cons]
      exact Nat.add_le_add first rest

/-- The actual winning channel of the target is a sublist of one
of its original channels. No choice of deletions can raise its score. -/
theorem minimum {r target : Nat} {ys xs : List Nat}
    (sorted : Desc xs) (sub : ys.Sublist xs) (upper : value r xs ≤ target)
    (qs : List Rival) (valid : ∀ q ∈ qs, Valid r target q)
    (wins : ∀ q ∈ qs, value r q.remainder + q.bias ≤ value r ys) :
    (qs.map Rival.toll).sum ≤ (qs.map removed).sum :=
  (least_target qs valid (Nat.le_trans (no_gain sub sorted r) upper) wins).2

#print axioms minimum
#print axioms floor
#print axioms least_target
end Manyworlds.Target
