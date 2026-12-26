# Model transfer on the same 96 source files

26 December 2026 UTC. Added during the first run, after inspecting the
synthetic warm-up and before inspecting any study answers. The patch and
editor checks are known. The second model is the newer, smaller
[Qwen3-4B-Instruct-2507 in 4-bit MLX format](https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit/tree/50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b).
It uses instruction mode without a separate thinking budget.

Use exactly the same 96 files, same three arms, same order, original
prompt, model-specific chat template, greedy decoding and 32-token limit.
Preserve all length failures. Score both the strict JSON and single-fence
formats and run the same display-table translation. Compare corrected
versus original strictly as the primary question for this replication.
Report the compact comparison even if it loses. This is a paired model
check on the same material, from a related model family. Do not pool
files twice or infer independence of the two systems. No external
registration. No changes to the original primary analysis.

Use [fetch_replication.py](fetch_replication.py) in place of
`fetch_model.py` with its own destination. Run the same `live.py`,
`audit_prompts.py`, `score.py` and `tolerant.py` with the separate model
path and result file.
