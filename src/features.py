"""Last-layer hidden states at the end of each chunk prefix.

For chunk i the input is the prompt plus merged chunks 1..i joined by blank lines and a
trailing blank line, written in the same raw format as the authors' representation
script (two literal begin-of-sentence strings before the user tag; the tokenizer adds a
third). The feature is the final-norm output at the last real token of that input.
One causal forward pass over the longest prefix gives every shorter prefix's state,
provided each prefix tokenizes to a prefix of the longest; prefixes that do not are
run on their own.
"""
import numpy as np

BOS = "<｜begin▁of▁sentence｜>"
INSTRUCTION = "\nPlease reason step by step, and put your final answer within \\boxed{}."


def prompt_text(question):
    return BOS + BOS + "<｜User｜>" + question + INSTRUCTION + "<｜Assistant｜><think>\n"


def prefix_texts(question, merged_chunks):
    head = prompt_text(question)
    return [head + "\n\n".join(merged_chunks[: i + 1]) + "\n\n" for i in range(len(merged_chunks))]


def plan_positions(token_lists):
    """Return (longest index, positions read from it, indices that need their own pass)."""
    longest = max(range(len(token_lists)), key=lambda i: len(token_lists[i]))
    ref = token_lists[longest]
    positions, separate = {}, []
    for i, toks in enumerate(token_lists):
        if len(toks) <= len(ref) and ref[: len(toks)] == toks:
            positions[i] = len(toks) - 1
        else:
            separate.append(i)
    return longest, positions, separate


class Extractor:
    def __init__(self, model_dir, device="mps", dtype="bfloat16", block=1024):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(model_dir)
        full = AutoModelForCausalLM.from_pretrained(model_dir, torch_dtype=getattr(torch, dtype), attn_implementation="sdpa")
        self.model = full.model.to(device).eval()
        self.device = device
        self.block = block

    def encode(self, text):
        return self.tok(text, add_special_tokens=True)["input_ids"]

    def states_at(self, ids, positions):
        """Final-norm hidden states at the given positions of one sequence, processed in blocks."""
        torch = self.torch
        from transformers import DynamicCache

        want = sorted(set(positions))
        out = {}
        cache = DynamicCache()
        with torch.no_grad():
            for start in range(0, max(want) + 1, self.block):
                chunk = torch.tensor([ids[start:start + self.block]], device=self.device)
                res = self.model(input_ids=chunk, past_key_values=cache, use_cache=True,
                                 cache_position=torch.arange(start, start + chunk.shape[1], device=self.device))
                cache = res.past_key_values
                h = res.last_hidden_state[0]
                for p in want:
                    if start <= p < start + chunk.shape[1]:
                        out[p] = h[p - start].float().cpu().numpy()
        del cache
        if self.device == "mps":
            torch.mps.empty_cache()
        return np.stack([out[p] for p in positions])

    def trace_features(self, question, merged_chunks):
        """Returns (chunk features [k, d], question-only feature [d], token lengths, n_separate)."""
        texts = prefix_texts(question, merged_chunks)
        q_ids = self.encode(prompt_text(question))
        lists = [self.encode(t) for t in texts]
        longest, positions, separate = plan_positions(lists + [q_ids])
        ref = (lists + [q_ids])[longest]
        idx = sorted(positions)
        feats = dict(zip(idx, self.states_at(ref, [positions[i] for i in idx])))
        for i in separate:
            seq = (lists + [q_ids])[i]
            feats[i] = self.states_at(seq, [len(seq) - 1])[0]
        k = len(lists)
        return np.stack([feats[i] for i in range(k)]), feats[k], [len(x) for x in lists], len(separate)
