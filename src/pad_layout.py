"""Features at the authors' released batch layout (AMENDMENT-6).

The released src/get_representation.py walks the labeled file 50 questions at a time
(--file_size 50), joins every chunk prompt of those questions in order into batches of 64
(--bs 64), pads each batch with tokenizer(..., padding=True), runs model(input_ids) with no
attention mask and keeps hidden_states[-1][:, -1]. The model's tokenizer class
(LlamaTokenizerFast) pads on the left, so a prompt of n tokens in a batch whose longest prompt
has L tokens is read at its own last token, after L - n pad tokens that it attends to, at
absolute position L - 1.

That state depends on the batch only through L. Pads come first and see only pads, so the key
and value cache of p pads is the same for every prompt; it is computed once and cut to p for
each prompt, and the prompt's own tokens run on top of it.
"""
import numpy as np

from src.features import Extractor, prefix_texts


def released_batches(token_lengths, n_rows=500, file_size=50, batch_size=64):
    """token_lengths: {trace id: [tokens of each chunk prompt]}. Returns {(id, k): (n, L, file, batch)}."""
    out = {}
    for f in range(0, n_rows, file_size):
        prompts = [(i, k, n) for i in range(f, min(f + file_size, n_rows)) if i in token_lengths
                   for k, n in enumerate(token_lengths[i])]
        for b in range(0, len(prompts), batch_size):
            batch = prompts[b:b + batch_size]
            longest = max(n for _, _, n in batch)
            for i, k, n in batch:
                out[(i, k)] = (n, longest, f // file_size, b // batch_size)
    return out


class PadExtractor(Extractor):
    def __init__(self, model_dir, side="left", **kw):
        super().__init__(model_dir, **kw)
        if side != "left":
            raise ValueError("only the left-padded layout is implemented")
        self.pad_id = self.tok.pad_token_id
        self.pad_kv = None

    def ensure_pads(self, p_max):
        """Key and value cache of p_max pad tokens at positions 0..p_max-1, kept for reuse."""
        torch = self.torch
        from transformers import DynamicCache

        have = 0 if self.pad_kv is None else self.pad_kv[0][0].shape[2]
        if have >= p_max:
            return
        cache = DynamicCache(self.pad_kv) if self.pad_kv else DynamicCache()
        with torch.no_grad():
            for start in range(have, p_max, self.block):
                stop = min(start + self.block, p_max)
                ids = torch.full((1, stop - start), self.pad_id, device=self.device)
                res = self.model(input_ids=ids, past_key_values=cache, use_cache=True,
                                 cache_position=torch.arange(start, stop, device=self.device))
                cache = res.past_key_values
        self.pad_kv = [(layer.keys, layer.values) for layer in cache.layers]

    def left_padded_state(self, ids, p):
        """Final-norm state at the last token of ids, after p leading pads, with no attention mask."""
        torch = self.torch
        from transformers import DynamicCache

        if p:
            self.ensure_pads(p)
            cache = DynamicCache([(k[:, :, :p], v[:, :, :p]) for k, v in self.pad_kv])
        else:
            cache = DynamicCache()
        last = None
        with torch.no_grad():
            for start in range(0, len(ids), self.block):
                chunk = torch.tensor([ids[start:start + self.block]], device=self.device)
                res = self.model(input_ids=chunk, past_key_values=cache, use_cache=True,
                                 cache_position=torch.arange(p + start, p + start + chunk.shape[1], device=self.device))
                cache = res.past_key_values
                last = res.last_hidden_state[0, -1]
        out = last.float().cpu().numpy()
        del cache
        return out

    def trace_features(self, question, merged_chunks, batch_lengths):
        """batch_lengths[k]: longest prompt in chunk k's released batch. Returns (features [k, d], token lengths, pads)."""
        lists = [self.encode(t) for t in prefix_texts(question, merged_chunks)]
        pads = [int(L) - len(ids) for ids, L in zip(lists, batch_lengths)]
        if min(pads) < 0:
            raise ValueError(f"a prompt is longer than its batch: pads {pads}")
        feats = np.stack([self.left_padded_state(ids, p) for ids, p in zip(lists, pads)])
        if self.device == "mps":
            self.torch.mps.empty_cache()
        return feats, [len(x) for x in lists], pads

    def batched_reference(self, texts):
        """The released computation itself on a small batch: tokenizer padding, no mask, read -1."""
        torch = self.torch
        enc = self.tok(texts, return_tensors="pt", padding=True)
        with torch.no_grad():
            res = self.model(input_ids=enc.input_ids.to(self.device))
        return res.last_hidden_state[:, -1].float().cpu().numpy(), enc.input_ids.shape[1], self.tok.padding_side
