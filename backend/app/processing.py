import re
from collections import Counter


def word_count(text: str) -> str:
    words = re.findall(r"\b\w+\b", text)
    return str(len(words))


def frequent_words(text: str) -> str:
    words = re.findall(r"\b\w+\b", text.lower())

    frequencies = Counter(words)
    most_common = frequencies.most_common(10)

    if not most_common:
        return "Nenhuma palavra encontrada."

    result = []

    for word, count in most_common:
        result.append(f"{word}: {count}")

    return "\n".join(result)


def uppercase(text: str) -> str:
    return text.upper()


def text_stats(text: str) -> str:
    words = re.findall(r"\b\w+\b", text)
    characters = len(text)
    characters_without_spaces = len(
        re.sub(r"\s", "", text)
    )
    lines = len(text.splitlines())

    return (
        f"Palavras: {len(words)}\n"
        f"Caracteres: {characters}\n"
        f"Caracteres sem espaços: {characters_without_spaces}\n"
        f"Linhas: {lines}"
    )


def process_text(text: str, operation: str) -> str:
    operations = {
        "word_count": word_count,
        "frequent_words": frequent_words,
        "uppercase": uppercase,
        "text_stats": text_stats,
    }

    if operation not in operations:
        raise ValueError(
            f"Operação desconhecida: {operation}"
        )

    return operations[operation](text)