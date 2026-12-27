# What a Manyworlds certificate means

## Contract

For a fixed exported model and an ordered list of uniquely identified complete traces with their linked logs, let $f(X)$ select the service of highest integer score. The smallest service index breaks ties. The input order determines only presentation and which of several equally good witnesses is returned.

* **flip** returns a set $D$ with $f(X\setminus D)\ne f(X)$ and proves that every smaller deletion set preserves the answer.
* **stable** proves preservation for every subset of size zero through the requested budget $b$, capped at the number of traces.
* **unresolved** reports the depth actually proved when the remaining search would exceed its allowed work. This is a one-sided result. It makes no claim about the open depths.

An invalid or mixed trace, duplicate trace ID, malformed supported field or invalid weight file is an input error. Deleting everything is allowed. All scores then equal zero and the first service wins by definition. The benchmark counts empty evidence as failure. A certificate concerns the model, under a precise deletion operation. It cannot certify that the diagnosed service caused the incident or that the telemetry is complete.

## Scoring

For each trace $i$ and service $c$ the finite-domain network gives an integer $v_{ic}$ between 0 and 4095. A service absent from the trace has vote zero. Service-local timing, status, log severity and peer context come exclusively from that trace, with fixed duration cutoffs learned on the reference window. There is no incident-wide normalization. No trace identifier, position, absolute clock, injection log or service-specific prior enters the network.

The score is the sum of the largest $r$ votes in a column, padded with zeros. Write $T_r(v)$ for this sum and let $w$ be the full winner. Service scores cannot increase under deletion. The architecture is nonlinear across observations because a previously ignored vote can replace a deleted vote.

## One cheap test

Sort $w$'s votes in decreasing order $a_1,\ldots,a_n$, with a zero tail. After any $t$ or fewer deletions its $j$-th surviving vote is at least $a_{j+t}$. Its lowest possible score is therefore

$$F(t)=\sum_{j=1}^r a_{j+t}.$$

Dropping the first $t$ attains that score. Every other service is bounded above by its full score. For each rival $c$, a gap $S_c-F(t)$ of at most $-1$ if $c<w$, or at most zero if $c>w$, closes the comparison. This argument is sufficient even for overlapping evidence. A failed bound alone proves nothing. The auditor tries the leading deletion prefix at the first open depth. If that actually flips the winner the preceding bound proves minimum size.

## General search by joining paths

Consider maximizing $S_c(X\setminus D)-S_w(X\setminus D)$ for one rival and $|D|\le b$. Any deleted trace outside the first $r+b$ **positive** votes of $w$ can be restored. It cannot raise the surviving winner score above its current value, since the prefix either already has $r$ survivors ahead of it or the restored vote is zero. The rival score can only improve on restoration. Thus it is enough to delete within that prefix when optimizing over **at most** the budget. No such assertion for every exact cardinality outside the prefix is needed.

Scan the active prefix in $w$ order. In a state $(i,d,j)$, the first $i$ votes have been handled, $d$ removed, and $j$ of $r$ rival slots filled. Store the largest partial rival-minus-winner gap and its deletion mask.

1. Initialize $(0,0,j)$ with the best sum of $j$ rival votes outside the prefix, padded with zeros. All of those observations survive.
2. Delete the next trace and increase $d$, or keep it and subtract its $w$ vote when $i-d<r$.
3. When keeping it, optionally add its $c$ vote and fill one rival slot. A state with $j=r$ cannot add another.

All incoming paths to one state have exactly the same legal suffixes and identical future increments for each suffix. Keeping only the greatest gap preserves the maximum. The best terminal gap at $(p,d,r)$, where $p$ is prefix length, uses the strongest $r$ surviving rival votes because their slots are freely chosen. Take prefix maxima over $d$ for at-most results. The first depth where any rival prevails gives a globally minimum mask. The algorithm checks the actual resulting winning service. It may be a third service.

After sorting, each open rival needs $O((r+b)(b+1)(r+1))$ state transitions and two layers of $O((b+1)(r+1))$ states. The reference implementation also carries integer witness masks up to $r+b$ bits. A conservative per-rival transition reservation is checked before allocating the search. The default is two million. The limit controls this dynamic program only, not parsing, sorting, the cheap test, or wall time.

## Pairs have a smaller exact representation

For one service set $T=a_{r+1}$, $U=a_{r+2}$, $h=T-U$, and let $A$ contain the first $r+1$ original positions in sorted order. Write $\ell_i=\max(0,v_i-T)$. The score loss on removing distinct traces $i,j$ is

$$\ell_i+\ell_j+h\,\mathbf{1}[i\in A \land j\in A].$$

If at most one removed trace is in $A$, at most one replacement is needed and $T$ suffices. If both are in $A$, the top $r$ survivors include $U$ in place of the second use of $T$. This also covers deleting the first backup itself. At a tie across the cutoff $T=U$, the correction vanishes. Ties inside the prefix do not change the identity.

For each rival sort traces conceptually into four groups by membership in $A_w$ and $A_c$. Pairwise interaction now depends only on the two groups. For a fixed pair of groups, the two largest compatible singleton advantages $\ell^w_i-\ell^c_i$ maximize the margin. One representative per group in a streaming scan, or the top two per group offline, suffice. There are only ten unordered group pairs. This gives linear work per rival after preparing the columns. The native benchmark charges the same partial sorting to all algorithms. Its batch comparator also uses the exact pair formula and cached votes.

For a case where the correction is essential take $r=1$, winner votes $(10,10,1)$ and rival votes $(0,0,9)$. Every singleton costs the winner zero. Removing the first two costs nine. This constructed unit test is distinct from the measured charge incident.

## How the checker avoids trusting the search

The independent checker reconstructs and validates the raw input and exported model. It verifies the requested budget, hashes, full label, scores, lower bound, tight rival gaps and any witness. For an open comparison it uses

$$T_r(v)=\min_{h\ge0}\left(rh+\sum_i\max(0,v_i-h)\right).$$

The expression is piecewise linear and minimized at the $r$-th largest surviving vote, with zero padding. Under at most $t$ deletions that value is among original ranks $r$ through $r+t$. Negating the minimum makes this a maximum over thresholds and legal deletions. At each threshold process **all** observations in rival order. At position $i$ only the deletion count $d$ is needed. A kept trace contributes its rival vote if $i-d<r$ and always costs the winner excess above $h$. Deleting skips both. Maximize over terminal counts and thresholds. This neither restricts deletions to the winner prefix nor reuses the auditor's state transitions.

The checker validates a claimed lower bound on an unresolved result. It does not attempt to attest the runtime history or prove a resource limit was exhausted. A certificate is specific to the supplied weights and observations. Change either and the binding fails. Hashes ensure consistency given a trusted release or source, not authenticity of arbitrary files. The proofs above are mathematical arguments with executable independent replay and differential tests. No proof-assistant or hardware verification is claimed.

## A lossless retention theorem

Let $L$ contain $w$ and every rival capable of tying or beating $F(b)$ under the tie rule. For each $c\in L$ retain the traces with the first $r+b$ positive votes. Keep their union $R$. After at most $b$ deletions, all $c\in L$ have exactly the same scores on $R$ as on the full data, by the order-statistic argument. Every other service only loses evidence and could not have beaten the surviving original winner even before retention. Thus for every $|D|\le b$,

$$f(X\setminus D)=f(R\setminus (D\cap R)).$$

This preserves all outcomes and the minimum radius through $b$. Including every service preserves every score. It is a sufficient archive, with no claim of minimum bytes. If a hard byte ceiling forces the archive to discard required evidence, the retention API explicitly returns unresolved for equivalence. Auditing the reduced stream is still valid in its own right.

The result depends on deletion-local features, nonnegative votes, immutable calibration and the same classifier. A different downstream investigation can need telemetry that this model ignores. Always preserve independently required records.
