from __future__ import annotations

import argparse
import pathlib
import sys


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DPO training template (TRL).")
    parser.add_argument("--model", default="openai-community/gpt2")
    parser.add_argument(
        "--prefs-file",
        default="sft/prefs.jsonl",
        help="JSONL with {'prompt','chosen','rejected'}",
    )
    parser.add_argument("--output", default="runs/dpo")
    parser.add_argument("--per-device-batch-size", type=int, default=1)
    parser.add_argument("--max-steps", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.dry_run:
        print({"status": "dry_run_ok", "args": vars(args)})
        return

    try:
        from datasets import load_dataset
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from trl import DPOConfig, DPOTrainer
    except Exception:  # pragma: no cover - optional deps
        print("TRL/Transformers not available, exiting early.", file=sys.stderr)
        print({"status": "deps_missing", "args": vars(args)})
        return

    dataset = load_dataset("json", data_files={"train": args.prefs_file})["train"]
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(args.model)
    config = DPOConfig(
        output_dir=args.output,
        per_device_train_batch_size=args.per_device_batch_size,
        logging_steps=1,
        max_steps=args.max_steps,
    )
    trainer = DPOTrainer(
        model=model,
        args=config,
        processing_class=tokenizer,
        train_dataset=dataset,
    )
    trainer.train()

    output_dir = pathlib.Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "done.txt").write_text("ok", encoding="utf-8")
    print({"status": "done"})


if __name__ == "__main__":
    main()
