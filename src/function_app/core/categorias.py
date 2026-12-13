"""Categorias do usuário: validação, texto da lista e identificação segura nos botões.

A lista vive no cadastro (`users`) e vale para todos os meses. Lançamentos e orçamentos guardam o nome como texto,
então adicionar ou remover uma categoria nunca altera o histórico: só decide o que dá para usar daqui para frente.
"""
import hashlib

MAX_NOME = 25  # cabe no cartão e no resumo
PROTEGIDA = "Outros"  # sempre existe: é onde cai o que não tem categoria


def validar_nome(nome: str) -> tuple[str | None, str | None]:
    """(nome limpo, None) se vale; (None, motivo) se não."""
    limpo = " ".join(nome.split())
    if not limpo:
        return None, "o nome está vazio"
    if len(limpo) > MAX_NOME:
        return None, f"o nome passa de {MAX_NOME} caracteres"
    if ":" in limpo:
        return None, "o nome não pode ter dois-pontos"
    return limpo, None


def achar(categorias: list[str], nome: str) -> str | None:
    return next((c for c in categorias if c.lower() == nome.strip().lower()), None)


def chave(nome: str) -> str:
    """Identifica a categoria no callback_data do Telegram (limite de 64 bytes; nomes com acento estourariam)."""
    return hashlib.sha1(nome.lower().encode()).hexdigest()[:12]


def achar_por_chave(categorias: list[str], valor: str) -> str | None:
    return next((c for c in categorias if chave(c) == valor), None)


def texto_lista(categorias: list[str]) -> str:
    linhas = "\n".join(f"• {c}" for c in categorias)
    return (f"Suas categorias ({len(categorias)}):\n{linhas}\n\n"
            "Para criar, escreva por exemplo: criar categoria Pets. Para excluir: excluir categoria Presentes.\n"
            "O histórico não muda: lançamentos antigos mantêm o nome que tinham.")
