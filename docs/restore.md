# A receipt for the bytes you keep

Imagine a service with two supporting traces worth four points each. One other trace gives a rival seven points. The full diagnosis is 8 to 7. Keeping just one four-point trace looks safe because the rival disappears. Restore the rival first, though, and the diagnosis changes.

Manyworlds 2 checks for that failure even when up to two traces may also be lost.

## Contract

Let X be the full set of observations and A the archive. Write S(c, Y) for the score of service c on observations Y, and L(Y) for the winning service. For each original deletion set D of size at most b and **every** intermediate set A ⊆ R ⊆ X, require

```text
w = L(X ∖ D)
L(R ∖ D) = w
S(w, X ∖ D) > 0  implies  S(w, R ∖ D) > 0
```

The second line preserves the decision. The third protects against an empty tie masquerading as positive evidence. The competing service and winning channel may change across deletions. Positive scores may change across restorations. The contract also covers a deletion of a trace the archive did not retain. Such a deletion has no effect until that trace is restored.

We minimize the **sum of the actual body lengths** of selected traces and linked logs under this contract. A smaller archive might preserve only the original label, preserve only some deletion outcomes, or require a specific order of restoration. The receipt makes no assertion about those weaker requirements. It also cannot guarantee that the diagnosis is true.

## Why the optimizer can skip most deletion sets

Fix a deletion prefix D. Let w currently win. Consider an extension F that removes only rows with zero votes for w. In the full input, w keeps its score and every other service can only lose points. The same holds for w's score inside every intermediate R. If D satisfies the contract then D ∪ F satisfies it too.

Otherwise at least one member of F supports w. Remove that trace first and repeat. This gives a complete search that visits only deletion prefixes obtained by removing a current winner's positive vote. The ordering of deletions has no semantic effect. A set reached by several paths needs testing once.

## The dangerous restorations

Fix a visited D, the winning service w and one challenger channel. Let W contain all traces that vote positively for w in any channel. Restoring every surviving trace outside W cannot help w. It can only help the challenger. Among restored traces in W, at most r are needed by this challenger, since its channel pools just its strongest r votes.

More formally, if any completion R after D makes this channel defeat w, keep the channel's strongest r shared contributors T, restore every available outside trace, and keep all required archive traces. The challenger retains its winning score or improves. The incumbent receives no additional support. Thus a violating completion can always be witnessed in this form. Conversely each form is an allowed completion. A shared vote behind r stronger outside votes cannot be necessary. Equal votes may be ordered deterministically.

For each remaining T the optimizer records a constraint. Let H be the challenger channel's score on all surviving traces outside W together with T. Then

```text
S(w, (A ∖ D) ∪ T) ≥ H + 1  if the challenger has tie priority
S(w, (A ∖ D) ∪ T) ≥ H      otherwise
```

All T here already exclude D. Shared traces the archive contributes to the challenger do not cause a gap in the proof. If they matter, the set of shared contributors in the actual winning top r is itself tested as T. When the original winner had a positive score we also require score at least one in the archive. These inequalities are monotone in A and together characterize the stated contract.

## Find a small solution and prove its price

The [optimizer](../manyworlds/v2/archive.py) starts with a feasible archive. For each possible winner and channel it keeps the first r + b positive votes. Even after b deletions every surviving top-r score for these services can be formed from those prefixes. Restoring arbitrary rows cannot bring any challenger above its full score in the same deletion world.

A reverse pass tries deleting expensive traces. Exact search then starts from the empty archive. On a failed inequality, every feasible extension must add a positive contributor to at least one channel able to meet the threshold. Branch on the first such addition, excluding earlier choices to avoid repeating sets. For each channel, count how many of the strongest available additions are needed. The price of that many cheapest eligible additions is a lower bound. Take the minimum over viable channels and prune a branch that cannot improve the incumbent.

Search limits control resource use. The default caps are 50,000 search nodes and 100,000 generated terms. The optimizer accepts budgets zero, one and two. Above 128 traces it returns the feasible score projection. If a limit interrupts optimization it keeps a certified feasible archive and sets `optimal` to false. The retention claim and the price claim remain separate.

## Independent lower bound

The [standalone checker](../check_archive.py) uses neither the optimizer nor its constraints. It enumerates every original singleton and pair, scores with the separate reference decoder, and checks adverse completions directly. To certify minimum bytes, it produces a family of **actual counterexamples**. Each consists of two disjoint bit masks.

* D is an original deletion with at most b set bits.
* E is a set of omissions. On X ∖ (D ∪ E) the winner differs from the one on X ∖ D or its required positive support disappears.

If a proposed archive avoids E altogether, then X ∖ E is an intermediate restoration of it. Deleting D breaks the contract. Every valid archive must therefore hit E. This argument uses no monotonicity of the predicted label.

The checker verifies each counterexample, then recomputes the cheapest way to hit the recorded family. Pick any unmet E, branch on each trace in E, pay that trace's byte price and remove the sets it intersects. Memoization joins identical remaining families. The result is a **lower bound** even when the family contains only a fraction of possible counterexamples. When it equals the price of a feasible archive, no cheaper archive exists.

A bit at zero-based position i identifies original trace i. The input and weights are bound by SHA-256 of canonical JSON. The checker requires the intended budget from the caller. Performance counters are descriptive. Only the claims actually recomputed by the checker are validated.

## What this costs

The independent receipt can be larger than its archive. It is evidence for the experiment and can be verified at collection time. Keeping a receipt is optional. The telemetry comparisons price the bodies alone and disclose receipt overhead separately. Verification of the original claim requires access to the original input. An archive alone cannot attest to what was omitted.

A hard storage ceiling may be infeasible for the requested depth. The capped selector reduces the certified depth explicitly and can spend leftover bytes on extra traces because arbitrary partial restoration is safe. A null depth means even agreement on the undeleted diagnosis was not certified. Stability of a newly reduced input is a different claim.
