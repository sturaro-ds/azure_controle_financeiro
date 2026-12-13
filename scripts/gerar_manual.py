"""Gera as imagens do carrossel /manual em src/function_app/core/manual/ (rode de novo ao mudar o texto dos slides).

    uv run python scripts/gerar_manual.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "function_app"))

from core import manual  # noqa: E402

manual.PASTA.mkdir(exist_ok=True)
for antigo in manual.PASTA.glob("slide_*.png"):  # evita sobrar imagem de um slide removido
    antigo.unlink()
for i in range(len(manual.SLIDES)):
    png = manual.gerar_slide(i)
    manual.caminho(i).write_bytes(png)
    print(f"slide {i + 1}: {len(png) // 1024} KB")
