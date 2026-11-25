from app.processing import process_text


texto = """
Python é uma linguagem de programação.
Python é muito utilizada em sistemas distribuídos.
"""


print("=" * 40)

print("TESTE 1 — CONTAGEM DE PALAVRAS")
print(process_text(texto, "word_count"))

print("\nTESTE 2 — PALAVRAS FREQUENTES")
print(process_text(texto, "frequent_words"))

print("\nTESTE 3 — MAIÚSCULAS")
print(process_text(texto, "uppercase"))

print("\nTESTE 4 — ESTATÍSTICAS")
print(process_text(texto, "text_stats"))

print("=" * 40)