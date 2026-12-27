# Model card

**Manyworlds v1** ranks the service responsible for a single injected incident in the Relay store. It emits six integer scores. It can also certify sensitivity of that ranking to whole-trace deletions. It is a task-specific discriminative model, with no text generation or external API.

## Files

| Artifact | Purpose |
|---|---|
| [joint.json](joint.json) | Deployed, verification-aware rank-7 model. The complete inference weights, service order and reference cutoffs. |
| [matched.json](matched.json) | Rank-7 accuracy-only control |
| [best_erm.json](best_erm.json) | Rank-12 control chosen for development accuracy |
| [networks.json.gz](networks.json.gz) | Gzipped, plain JSON float32 parameters for each of the three seeds in each model |
| [development.json](development.json) | Objective traces, validation metrics and final selection from six configurations |

Each deployed table contains 4,608 learned values plus the zero entry for an absent service. The table **is the deployed decision function**. It is small enough to audit in the standard library. Its model fingerprint is SHA-256 of the canonical JSON object, which differs from a digest of the pretty-printed file. The [freeze](../data/freeze.json) lists the file digests.

During the original training run the networks were compiled directly to the tables. The released floating parameters come from rerunning the frozen recipe. We verified that the retrieved networks compile to the same integers in all three pre-test artifacts. Only the compiled behavior was frozen before the test. Float-level identity with the original unsaved training state cannot be established.

## Input and decision

The service order is basket, catalog, charge, dispatch, quote and stock. The smallest index wins an exact tie. The gateway supplies context. An observation includes the complete trace and its linked logs. The target is the injected **service**, not the fault kind. There is no healthy or multiple-root class. An all-zero table of evidence produces basket by convention. Empty evidence is scored as failure.

Within each observation, for each service, the encoder builds discrete features from the maximum local span duration, status, most severe linked log, highest peer duration bin, any peer alarm and gateway error. The 23 duration cutoffs per service come from the initial reference window. Only local relative time is used. A label, injection flag, trace ID, absolute clock or incident index is never passed to the network. New service names require an appropriate candidate set and reference distribution. The metric transfer experiment changes the feature adapter and is outside the native model's validation.

Each seed trains a shared multilayer perceptron with 8 inputs, hidden widths 32 and 16, SiLU hidden layers, a scalar softplus output and 833 parameters. The input vector expands the log class into two indicators and adds the local-minus-peer bin difference. For the six features the domain has 24 × 8 × 2 × 3 × 2 × 2 combinations. Evaluate the network over this finite grid, cap at 4095/256, average the three networks, multiply by 256, round to nearest with ties to even and force the absent entry to zero. All decisions after export use integer arithmetic. The score for a service is the sum of its seven strongest surviving votes in the selected model.

## Training and limits

[The trainer](../experiments/train.py) uses three seeds (17, 43, 101), AdamW, 40 epochs, batches of 90, learning rate 0.012 reduced by four at epoch 31, gradient clipping to 5 and weight decay 0.003. It fits ranks 4, 7 and 12 with classification loss alone and with [a verification-aware penalty](../docs/research.md). The choice of model uses development accuracy, correct stability, a penalty for wrong stable predictions, dynamic-program transitions and rank. Training is CPU-only with one Torch thread. No pretrained weights were used.

The [report](../docs/results.md) evaluates 384 later incidents. Top-1 was 355/384. Of 285 stable answers, one was wrong. Accuracy-only training at the same rank got two more cases right. This release supports investigating narrow verification questions. It does not establish calibrated confidence, production coverage or physical causality. Do not automatically remediate incidents or discard evidence solely because of a stable output. Calibration changes, SDK or topology changes, context-sensitive normalization, log-only deletions and class additions require new validation.

Original weights and inference code use [MIT](../LICENSE).
