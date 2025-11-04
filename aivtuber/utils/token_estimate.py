def approx_tokens(text: str) -> int:
    # Rough heuristic before tokenizer is finalized.
    return max(1, int(len(text) / 2.5))