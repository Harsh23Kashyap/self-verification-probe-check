# Gap: what the probing paper shows and what it leaves open

Paper: Zhang, Chen, Pan, Zhao, Panda, Li, He, "Reasoning Models Know When They're Right: Probing Hidden States for Self-Verification", COLM 2025, arXiv 2504.05419v1.

## Demonstrated

- One chain of thought per problem is sampled from each reasoning model (DeepSeek-R1-Distill Qwen 1.5B, 7B, 32B, Llama 8B, 70B, QwQ-32B). The trace is split at paragraphs that contain one of seven re-check keywords; Gemini 2.0 Flash names the intermediate answer of each chunk and judges it against the reference answer; chunks with no answer are merged forward.
- A two-layer probe (16 hidden units for R1-Distill-Qwen-1.5B on MATH) reads the last-layer hidden state at the end of each merged chunk and predicts whether that chunk's answer is right.
- In distribution, every probe reaches ROC-AUC above 0.7 and ECE below 0.1 (Section 4.2). For R1-Distill-Qwen-1.5B trained on MATH and tested on MATH-500: ROC-AUC 0.908 (Figure 2, read from the vector figure), ECE 0.04 and Brier 0.12 (Table 1), accuracy 0.84 (Table 9), on 495 test problems and 4,089 test chunks (Table 4).
- Assumptions behind these numbers: labels from one LLM judge with no agreement check; every metric pools chunks from all test problems; one sampled trace per problem; one probe seed; no intervals.
- The paper uses the probe for early exit: stop a trace at the first chunk whose score passes a threshold (Figure 5, Llama 8B on MATH, about 24% fewer tokens at threshold 0.85). Early exit compares chunks of the same trace.

## Reproducible here

- Released: the code (no license, kept private), the sampled traces for 6 models and 9 splits, and 24 trained probes. Not released: chunk labels and hidden states.
- On this laptop (Apple M4 Pro, 48 GB, MPS, no CUDA): R1-Distill-Qwen-1.5B in bfloat16 fits easily; the released MATH probe can be scored on hidden states extracted here from the released MATH-500 traces. Labels have to be re-made with a local judge (qwen2.5 7B instruct, 4-bit, through Ollama) plus the math-verify checker, because Gemini is a paid API.
- Not reproducible exactly: the authors' 4-bit NF4 model needs CUDA (bitsandbytes), their padded-batch features depend on batch layout, and their Gemini labels are not released. The reproduction is therefore a released-probe replay on re-made labels and re-extracted features, not an exact re-scoring.

## Weakness

- Pooled metrics cannot tell two abilities apart: ranking chunks of easy problems above chunks of hard problems, and ranking the right chunk above the wrong chunk inside one trace. With 82% of MATH-500 traces ending correct (411 of 500 in the released traces), much of a pooled AUC can come from the first.
- Early exit inside a trace that holds both right and wrong chunks needs the second ability. (Erratum, 12 Dec 2026: the earlier wording said early exit needs it in general; in traces that are right or wrong throughout, a score that tracks the trace is enough.) A score that mostly recognizes easy problems would stop easy traces early and hard traces late without knowing which chunk is right.
- The paper reports neither a question-only baseline nor a within-trace AUC.
- A second, smaller weakness found in the code: the released extraction pads batches on the right with no attention mask and reads position -1, so the stored feature for most chunks is the state at a trailing pad token. The probe was trained on those features.
  - Erratum, 12 Dec 2026 (fix round 2): this sentence is wrong. AMENDMENT-6 found that this model's tokenizer pads on the left (class default of `LlamaTokenizerFast` in transformers 4.56.2), so position -1 is the prompt's own last token, preceded by pad tokens that every real token attends to because there is no attention mask. The rebuilt padded layout leaves both within-trace AUCs within 0.014 of the last-real-token values, with no difference detected (FINDINGS.md).

## Prior work

- Bulut, "It's the Problem, Not the Path", arXiv 2609.03436v1 (Sep 2026), shows that a trace-blind difficulty proxy reaches pooled AUROC 0.873 on 192K DeepSeek-R1 generations, and that a reconstructed early-window probe at pooled 0.849 is at chance within problem (0.496). It names this paper directly: "Zhang et al. [45] probe intermediate-answer positions and their data contain within-trace label variance; our claim there is a falsifiable prediction: adding a question-only baseline and a within-problem evaluation will substantially shrink the reported gaps." It does not run that test.
- "Rethinking Reasoning Paths as Phase-Structured Trajectories", arXiv 2609.36461 (Sep 2026), finds across-question AUROC overstates within-question AUROC for final-answer probes over several sampled trajectories per question (average BBH 0.72 to 0.52). It studies final correctness of whole trajectories, not intermediate answers inside one trace.
- Yuan et al., arXiv 2605.09502 (May 2026), compare correct and wrong traces of the same problem for an error probe (5 traces each for 50 problems).
- None of these evaluates the released probe of this paper on its own released traces within a trace.

## Outcomes

- Useful: within-trace AUC of the released probe, with a problem-cluster 95% interval, set against the pooled AUC on the same chunks and against label-free and question-only controls. Either direction is informative: a within-trace AUC well above 0.5 supports early exit; one near 0.5 says the pooled number is mostly problem difficulty. (Erratum, 13 Dec 2026 (fix round 3): with one sampled trace per problem, difficulty is not identified; read "problem difficulty" here as between-trace (trace-constant) signal. The tie margin below is locally hash-sealed, not pre-registered anywhere public.)
- Tie: pooled and within-trace AUC differ by less than the pre-registered margin (0.05), with the interval for the difference inside the margin.
- Failure: too few traces with both a right and a wrong chunk to resolve the within-trace AUC (interval half-width above 0.10), or labels too noisy to trust (judge and checker disagree on more than a third of audited chunks). Either is reported as inconclusive, not as a finding.
