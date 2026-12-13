"""Desenha o mascote do Stu Intelligence Budget (um cofrinho inteligente) em vetor e salva um PNG redondo.

Uso: uv run python scripts/gerar_mascote.py   ->  src/function_app/core/assets/stu.png (600 x 600, fundo transparente)
Também serve de foto de perfil do bot (BotFather > /setuserpic).
"""
from pathlib import Path

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, PathPatch, Polygon, Rectangle, Wedge
from matplotlib.path import Path as MPath

SAIDA = Path(__file__).resolve().parents[1] / "src" / "function_app" / "core" / "assets" / "stu.png"

FUNDO_A, FUNDO_B = "#0a84ff", "#5e5ce6"
ROSA, ROSA_ESCURO, ROSA_CLARO = "#ff9eb5", "#f0708f", "#ffc4d3"
TINTA = "#1c1c1e"
OURO, OURO_ESCURO = "#ffd60a", "#e0a800"


def main() -> None:
    fig = Figure(figsize=(6, 6), dpi=100)
    fig.patch.set_alpha(0)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.set_aspect("equal"); ax.axis("off")

    # fundo redondo com degradê
    grad = np.linspace(0, 1, 256)[:, None] * np.ones((1, 256))
    from matplotlib.colors import LinearSegmentedColormap
    img = ax.imshow(grad, extent=(0, 100, 0, 100), cmap=LinearSegmentedColormap.from_list("g", [FUNDO_B, FUNDO_A]),
                    origin="upper", zorder=0)
    img.set_clip_path(Circle((50, 50), 50, transform=ax.transData))

    def pe(patch, z): patch.set_zorder(z); ax.add_patch(patch); return patch

    # moedas de fundo (brilho)
    for x, y, r in [(16, 78, 5), (86, 24, 4), (80, 84, 3)]:
        pe(Circle((x, y), r, fc="#ffffff", ec="none", alpha=0.18), 1)

    # patas
    for x in (30, 58):
        pe(FancyBboxPatch((x - 5.5, 13), 11, 18, boxstyle="round,pad=0,rounding_size=4.5", fc=ROSA_ESCURO, ec=TINTA, lw=2.4), 2)
    # rabinho enrolado
    t = np.linspace(0, 1, 60)
    r = 6 * (1 - t * 0.75)
    pe(PathPatch(MPath(np.c_[17 - r * np.sin(t * 11) * 0.9 - 2, 49 + r * np.cos(t * 11) * 0.9 + 4 * t]), fc="none", ec=TINTA, lw=2.6,
                 capstyle="round"), 2)
    # corpo
    pe(Ellipse((47, 44), 64, 52, fc=ROSA, ec=TINTA, lw=2.8), 3)
    pe(Wedge((47, 44), 24, 205, 335, width=6, fc=ROSA_CLARO, ec="none", alpha=0.6), 3.1)  # luz na barriga
    # orelha (por cima do corpo)
    orelha = MPath([(49, 65), (50, 78), (57, 82), (59, 80), (63, 72), (62, 65), (49, 65)],
                   [MPath.MOVETO, MPath.CURVE3, MPath.CURVE3, MPath.CURVE3, MPath.CURVE3, MPath.LINETO, MPath.CLOSEPOLY])
    pe(PathPatch(orelha, fc=ROSA_ESCURO, ec=TINTA, lw=2.6, joinstyle="round"), 2.9)
    pe(Ellipse((56.5, 69), 4, 6, angle=-12, fc=ROSA, ec="none"), 2.95)
    # fenda + moeda entrando
    pe(Ellipse((35, 68.8), 13, 3.6, fc=TINTA, ec="none"), 3.2)
    pe(Circle((35, 83), 8, fc=OURO, ec=TINTA, lw=2.4), 2.4)
    pe(Circle((35, 83), 5.2, fc="none", ec=OURO_ESCURO, lw=1.4), 2.5)
    ax.text(35, 83, "$", ha="center", va="center", fontsize=16, fontweight="bold", color=OURO_ESCURO, zorder=2.6)
    # focinho
    pe(Ellipse((79, 42), 19, 16, fc=ROSA_ESCURO, ec=TINTA, lw=2.6), 4)
    for dy in (-3.3, 3.3):
        pe(Ellipse((82, 42 + dy), 2.6, 4.2, fc=TINTA, ec="none"), 5)
    # sorriso
    t = np.linspace(0, 1, 30)
    ax.plot(66 + 11 * t, 33.5 - 4.2 * np.sin(t * np.pi), color=TINTA, lw=2.6, solid_capstyle="round", zorder=5)
    # óculos: haste até a orelha, aro grosso, lente, olho
    ax.plot([52, 57], [56, 57.5], color=TINTA, lw=2.6, solid_capstyle="round", zorder=4.8)
    pe(Circle((65, 54), 9.4, fc="#ffffff", ec=TINTA, lw=3.2), 5)
    pe(Circle((67, 54), 4.2, fc=TINTA, ec="none"), 6)
    pe(Circle((68.6, 55.8), 1.4, fc="#ffffff", ec="none"), 7)
    ax.plot([60, 62.5], [58.5, 60], color="#ffffff", lw=2.2, alpha=0.9, solid_capstyle="round", zorder=6)  # reflexo
    # sobrancelha curiosa
    # bochecha
    pe(Ellipse((55, 36), 7.5, 4.6, fc="#ff6f91", ec="none", alpha=0.7), 4.5)
    # lâmpada da ideia
    pe(Circle((78, 76), 4.8, fc=OURO, ec=TINTA, lw=2.2), 2.4)
    pe(Rectangle((75.8, 69.4), 4.4, 3, fc="#c7c7cc", ec=TINTA, lw=1.8), 2.3)

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(SAIDA, dpi=100, transparent=True)
    print(SAIDA)


if __name__ == "__main__":
    main()
