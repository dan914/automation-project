from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="LoRA fine-tuning template (PEFT).")
    parser.add_argument("--model", default="openai-community/gpt2")
    parser.add_argument("--train-file", default="sft/train.jsonl")
    parser.add_argument("--val-file", default="sft/val.jsonl")
    parser.add_argument("--output", default="runs/lora")
    parser.add_argument("--r", type=int, default=8)
    parser.add_argument("--alpha", type=int, default=16)
    parser.add_argument("--dropout", type=float, default=0.05)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--per-device-batch-size", type=int, default=1)
    parser.add_argument("--lr", type=float, default=5e-5)
    parser.add_argument("--max-steps", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def _conversation_to_text(record: dict[str, Any]) -> str:
    if "conversations" in record:
        text = ""
        for turn in record["conversations"]:
            if turn.get("from") == "human":
                text += "<|user|>\n" + (turn.get("value") or "") + "\n<|assistant|>"
            else:
                text += "\n" + (turn.get("value") or "") + "\n<|endofturn|>"
        return text
    if "messages" in record:
        text = ""
        for message in record["messages"]:
            if message.get("role") == "user":
                text += "<|user|>\n" + (message.get("content") or "") + "\n<|assistant|>"
            else:
                text += "\n" + (message.get("content") or "") + "\n<|endofturn|>"
        return text
    return record.get("text", "")


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.dry_run:
        print({"status": "dry_run_ok", "args": vars(args)})
        return

    try:
        from datasets import load_dataset
        from peft import LoraConfig, TaskType, get_peft_model
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            Trainer,
            TrainingArguments,
        )
    except Exception:  # pragma: no cover - optional deps
        print("HF/PEFT not available, exiting early.", file=sys.stderr)
        print({"status": "deps_missing", "args": vars(args)})
        return

    dataset = load_dataset(
        "json", data_files={"train": args.train_file, "validation": args.val_file}
    )
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    def _tokenize(record: dict[str, Any]) -> dict[str, Any]:
        text = _conversation_to_text(record)
        encoded = tokenizer(text, truncation=True, max_length=1024, padding="max_length")
        encoded["labels"] = encoded["input_ids"].copy()
        return encoded

    tokenized = dataset.map(_tokenize, remove_columns=dataset["train"].column_names)
    base_model = AutoModelForCausalLM.from_pretrained(args.model)
    lora_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=args.r,
        lora_alpha=args.alpha,
        lora_dropout=args.dropout,
        target_modules=["c_attn", "q_proj", "k_proj", "v_proj"],
    )
    model = get_peft_model(base_model, lora_config)

    training_args = TrainingArguments(
        output_dir=args.output,
        per_device_train_batch_size=args.per_device_batch_size,
        per_device_eval_batch_size=args.per_device_batch_size,
        num_train_epochs=args.epochs,
        learning_rate=args.lr,
        max_steps=args.max_steps,
        logging_steps=1,
        evaluation_strategy="steps",
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["validation"],
    )
    trainer.train()
    metrics = trainer.evaluate()

    output_dir = pathlib.Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print({"status": "done", "metrics": metrics})


if __name__ == "__main__":
    main()
