import json
import pathlib

from aivtuber.qna.package import package_qna


def test_qna_to_sharegpt_and_chatml(tmp_path):
    qna_path = tmp_path / "qna/links.jsonl"
    qna_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {"q": "안녕?", "a": "안녕하세요!"},
        {
            "messages": [
                {"role": "user", "content": "이름이 뭐야?"},
                {"role": "assistant", "content": "버튜버봇입니다"},
            ]
        },
    ]
    with qna_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    result_sharegpt = package_qna(str(qna_path), str(tmp_path / "sft"), fmt="sharegpt")
    assert pathlib.Path(result_sharegpt["train"]).exists()

    result_chatml = package_qna(str(qna_path), str(tmp_path / "sft2"), fmt="chatml")
    assert pathlib.Path(result_chatml["train"]).exists()
