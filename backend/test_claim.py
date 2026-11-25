from app.database import claim_next_task


print("Buscando uma tarefa pendente...")

task = claim_next_task()

if task is None:
    print("Nenhuma tarefa pendente encontrada.")
else:
    print("\nTarefa reivindicada com sucesso!")
    print(f"ID: {task['id']}")
    print(f"Operação: {task['operation']}")
    print(f"Status: {task['status']}")
    print(f"Texto: {task['input_text'][:50]}")