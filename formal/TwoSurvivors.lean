import Std

/-!
For one service, an observation contributes a nonnegative weight to a single
channel. Its score is the maximum sum of at most r weights from one channel.
We express that finite maximum by its threshold predicate, removing any need
to assume that the channels are numbered consistently or even have the same type.
-/

namespace Manyworlds

variable {ι α β : Type}

structure Ballots (ι α : Type) where
  weight : ι → Nat
  key : ι → α

def mass (w : ι → Nat) (xs : List ι) : Nat := (xs.map w).sum

def Coherent (m : Ballots ι α) (xs : List ι) : Prop :=
  ∀ i ∈ xs, ∀ j ∈ xs, 0 < m.weight i → 0 < m.weight j → m.key i = m.key j

def AtLeast (m : Ballots ι α) (r : Nat) (xs : List ι) (t : Nat) : Prop :=
  ∃ ys, ys.Sublist xs ∧ ys.length ≤ r ∧ Coherent m ys ∧ t ≤ mass m.weight ys

theorem mass_le (w : ι → Nat) {ys xs : List ι} (h : ys.Sublist xs) :
    mass w ys ≤ mass w xs := by
  induction h with
  | slnil => exact Nat.le_refl _
  | cons a _ ih =>
    simp only [mass, List.map_cons, List.sum_cons] at *
    omega
  | cons_cons a _ ih =>
    simp only [mass, List.map_cons, List.sum_cons] at *
    omega

theorem required (w : ι → Nat) {xs ys : List ι} (sub : ys.Sublist xs)
    (full : mass w xs ≤ mass w ys) (i : ι) (pos : 0 < w i) (h : i ∈ xs) : i ∈ ys := by
  induction sub with
  | slnil => exact h
  | cons a trail ih =>
    have le := mass_le w trail
    simp only [mass, List.map_cons, List.sum_cons] at le full
    rcases List.mem_cons.mp h with eq | mem
    · subst i
      omega
    · exact ih (by simp only [mass]; omega) mem
  | cons_cons a trail ih =>
    simp only [mass, List.map_cons, List.sum_cons] at full
    rcases List.mem_cons.mp h with eq | mem
    · exact List.mem_cons.mpr (.inl eq)
    · exact List.mem_cons.mpr (.inr (ih (by simp only [mass]; omega) mem))

theorem single (m : Ballots ι α) (r : Nat) (hr : 2 ≤ r) (i : ι) (k : Nat) :
    AtLeast m r [i] k ↔ k ≤ m.weight i := by
  constructor
  · rintro ⟨ys, sub, _, _, reaches⟩
    have bound := Nat.le_trans reaches (mass_le m.weight sub)
    simpa [mass] using bound
  · intro le
    refine ⟨[i], .refl _, by simp; omega, ?_, by simpa [mass]⟩
    intro x hx y hy _ _
    simp only [List.mem_singleton] at hx hy
    rw [hx, hy]

theorem pair (m : Ballots ι α) (r : Nat) (hr : 2 ≤ r) (i j : ι)
    (a : 0 < m.weight i) (b : 0 < m.weight j) :
    AtLeast m r [i,j] (m.weight i + m.weight j) ↔ m.key i = m.key j := by
  constructor
  · rintro ⟨ys, sub, _, same, reaches⟩
    have full : mass m.weight [i,j] ≤ mass m.weight ys := by simpa [mass] using reaches
    exact same i (required _ sub full i a (by simp)) j (required _ sub full j b (by simp)) a b
  · intro eq
    refine ⟨[i,j], .refl _, by simpa using hr, ?_, by simp [mass]⟩
    intro x hx y hy _ _
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hx hy
    rcases hx with h | h <;> rcases hy with g | g <;> rw [h,g] <;> simp [eq]

def Tests (a : Ballots ι α) (b : Ballots ι β) (r : Nat) : Prop :=
  (∀ i k, AtLeast a r [i] k ↔ AtLeast b r [i] k) ∧
  (∀ i j, i ≠ j → ∀ k, AtLeast a r [i,j] k ↔ AtLeast b r [i,j] k)

theorem transfer {a : Ballots ι α} {b : Ballots ι β} {r : Nat}
    (hr : 2 ≤ r) (check : Tests a b r)
    (xs : List ι) (k : Nat) : AtLeast a r xs k → AtLeast b r xs k := by
  have weights : a.weight = b.weight := by
    funext i
    have iff := fun t => ((single a r hr i t).symm.trans (check.1 i t)).trans (single b r hr i t)
    exact Nat.le_antisymm ((iff _).mp (Nat.le_refl _)) ((iff _).mpr (Nat.le_refl _))
  rintro ⟨ys, sub, length, same, reaches⟩
  refine ⟨ys, sub, length, ?_, by rw [← weights]; exact reaches⟩
  intro i hi j hj pi pj
  by_cases h : i = j
  · rw [h]
  apply (pair b r hr i j pi pj).mp
  apply (check.2 i j h _).mp
  rw [← weights] at pi pj ⊢
  exact (pair a r hr i j pi pj).mpr (same i hi j hj pi pj)

/-- Equality on all one- and two-survivor queries is necessary and sufficient
for equality of all threshold comparisons at arbitrary survivor sets. -/
theorem two_survivors (a : Ballots ι α) (b : Ballots ι β) {r : Nat} (hr : 2 ≤ r) :
    Tests a b r ↔ ∀ xs k, AtLeast a r xs k ↔ AtLeast b r xs k := by
  constructor
  · intro check xs k
    have reverse : Tests b a r :=
      ⟨fun i j => (check.1 i j).symm, fun i j h t => (check.2 i j h t).symm⟩
    exact ⟨transfer hr check xs k, transfer hr reverse xs k⟩
  · intro all
    exact ⟨fun i => all [i], fun i j _ => all [i,j]⟩

#print axioms two_survivors

end Manyworlds
