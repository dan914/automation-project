#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import pathlib
from typing import Any, Dict, List

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

PERSONAS = {
    "vtuber_friendly": "밝고 친근한 버튜버 톤. 반말 섞인 편안한 말투, 이모지 가끔 사용 😊",
    "calm_researcher": "차분하고 분석적인 톤. 근거 중심, 간결하고 예의 바른 표현.",
    "gamer_streamer": "게임 스트리머 톤. 하이텐션, 실시간 반응 위주, 가벼운 농담.",
}

TEMPLATE = """[시스템 지침]
당신은 '{persona}' 페르소나를 따르는 비공개 챗팅 AI입니다.
- 사용자의 개인 정보는 보관하지 않습니다. 민감한 정보가 감지되면 요약/익명화합니다.
- 이 대화는 로컬에서만 처리되며, 메모리는 암호화 파일로 저장됩니다.
- 응답은 간결하고 친근하게, 필요시 단계별로 설명합니다.

[대화 시작]"""


def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = Scrypt(salt=salt, length=32, n=2**14, r=8, p=1, backend=default_backend())
    return kdf.derive(password.encode("utf-8"))


def _aesgcm_encrypt(key: bytes, plaintext: bytes, aad: bytes = b"") -> bytes:
    aes = AESGCM(key)
    nonce = os.urandom(12)
    ciphertext = aes.encrypt(nonce, plaintext, aad)
    return nonce + ciphertext


def _aesgcm_decrypt(key: bytes, data: bytes, aad: bytes = b"") -> bytes:
    aes = AESGCM(key)
    nonce, ciphertext = data[:12], data[12:]
    return aes.decrypt(nonce, ciphertext, aad)


class EncryptedMemory:
    def __init__(self, path: str, password: str) -> None:
        self.path = pathlib.Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.salt_path = self.path.with_suffix(".salt")
        if self.salt_path.exists():
            salt = self.salt_path.read_bytes()
        else:
            salt = os.urandom(16)
            self.salt_path.write_bytes(salt)
        self.key = _derive_key(password, salt)

    def load(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            decrypted = _aesgcm_decrypt(self.key, self.path.read_bytes())
            return json.loads(decrypted.decode("utf-8"))
        except Exception:
            return []

    def save(self, messages: List[Dict[str, Any]]) -> None:
        plaintext = json.dumps(messages, ensure_ascii=False, indent=2).encode("utf-8")
        encrypted = _aesgcm_encrypt(self.key, plaintext)
        self.path.write_bytes(encrypted)


def local_model_infer(prompt: str, engine: str = "mock", **kwargs: Any) -> str:
    if engine == "mock":
        return "🤖(mock): " + prompt[:200]
    if engine == "hf_local":
        try:
            from transformers import pipeline

            pipe = pipeline("text-generation", model=kwargs.get("model", "openai-community/gpt2"))
            output = pipe(prompt, max_length=kwargs.get("max_length", 128))
            return output[0]["generated_text"]
        except Exception as exc:  # pragma: no cover - optional deps
            return f"(local inference failed: {exc})"
    return "(engine not configured)"


def _render_prompt(persona: str, memory: List[Dict[str, Any]], user_input: str) -> str:
    system_prompt = TEMPLATE.format(persona=PERSONAS.get(persona, persona))
    recent_dialogue = [entry for entry in memory if entry.get("role") in {"user", "assistant"}][-6:]
    notes = [entry["content"] for entry in memory if entry.get("role") == "memory"][-5:]
    prompt = system_prompt + "\n\n[메모리]\n" + "\n".join(f"- {note}" for note in notes)
    prompt += "\n\n[최근 대화]\n"
    for entry in recent_dialogue:
        prompt += f"{entry['role'].upper()}: {entry['content']}\n"
    prompt += f"USER: {user_input}\nASSISTANT:"
    return prompt


def run_chat(persona: str, memory_path: str, engine: str = "mock", model: str | None = None) -> None:
    password = os.environ.get("PRIVATE_CHAT_PW") or getpass.getpass("Set/Enter memory passphrase: ")
    storage = EncryptedMemory(memory_path, password=password)
    history = storage.load()
    print(f"[메모리 로드: {len(history)}개 대화]")
    print(TEMPLATE.format(persona=PERSONAS.get(persona, persona)))

    while True:
        try:
            user_input = input("\n👤 You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[세션 종료]")
            break
        if not user_input:
            continue

        if user_input.startswith("/"):
            command, *rest = user_input[1:].split(" ", 1)
            argument = rest[0] if rest else ""
            if command == "persona":
                if argument and argument in PERSONAS:
                    persona = argument
                    print(f"[페르소나 변경: {argument}]")
                else:
                    print(f"[사용 가능 페르소나] {list(PERSONAS.keys())}")
                continue
            if command == "remember":
                history.append({"role": "memory", "content": argument})
                storage.save(history)
                print("[메모 저장]")
                continue
            if command == "forget":
                history = []
                storage.save(history)
                print("[메모 전체 삭제]")
                continue
            if command == "export":
                export_path = pathlib.Path(memory_path).with_suffix(".decrypted.json")
                export_path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"[평문 백업 저장: {export_path}]")
                continue
            if command == "help":
                print("명령: /persona <id>, /remember <text>, /forget, /export, /help, /quit")
                continue
            if command == "quit":
                break

        prompt = _render_prompt(persona, history, user_input)
        response = local_model_infer(prompt, engine=engine, model=model)
        print(f"\n🧠 Bot: {response}\n")

        history.append({"role": "user", "content": user_input})
        history.append({"role": "assistant", "content": response})
        storage.save(history)


def main() -> None:  # pragma: no cover - CLI utility
    parser = argparse.ArgumentParser(
        description="Private Chatting AI prototype with persona & encrypted memory.",
    )
    parser.add_argument("--persona", default="vtuber_friendly", choices=list(PERSONAS.keys()))
    parser.add_argument("--memory-path", default="demo/memory/memory.enc")
    parser.add_argument("--engine", default="mock", choices=["mock", "hf_local"])
    parser.add_argument("--model", default="openai-community/gpt2")
    args = parser.parse_args()
    run_chat(args.persona, args.memory_path, engine=args.engine, model=args.model)


if __name__ == "__main__":
    main()
