from __future__ import annotations

from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus" / "ipcompass-official"
OUTPUT = CORPUS / f"IPCompass官方知识库_{date.today().isoformat()}.md"


def main() -> None:
    sources = sorted(CORPUS.glob("[0-9][1-8]_*.md"))
    header = [
        "# IPCompass 官方知识库",
        "",
        f"- 汇编日期：{date.today().isoformat()}",
        "- 内容范围：中国知识产权法律法规、司法解释、典型案例与业务指引",
        "- 使用说明：回答时必须标明文件名称、条文或案例名称、官方链接及效力状态。",
        "- 风险提示：本知识库用于信息检索和研究辅助，不替代执业律师针对具体事实出具的法律意见。",
        "",
    ]
    sections = [path.read_text(encoding="utf-8").strip() for path in sources]
    OUTPUT.write_text("\n".join(header) + "\n\n---\n\n".join(sections) + "\n", encoding="utf-8")
    print(f"created {OUTPUT} ({OUTPUT.stat().st_size} bytes, {len(sources)} sources)")


if __name__ == "__main__":
    main()
