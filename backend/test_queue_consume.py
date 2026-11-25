from app.database import (
    claim_next_queued_task,
    get_connection
)


print("Tentando consumir uma mensagem da fila...")

task = claim_next_queued_task()

if task is None:
    print("Nenhuma tarefa disponível na fila.")
else:
    print("\nTarefa reivindicada:")
    print(f"ID: {task['id']}")
    print(f"Operação: {task['operation']}")
    print(f"Status: {task['status']}")

    with get_connection() as connection:
        message = connection.execute("""
            SELECT *
            FROM task_queue
            WHERE task_id = ?
        """, (task["id"],)).fetchone()

    if task["status"] == "processing" and message is None:
        print("\nMensagem consumida com sucesso!")
        print("Tarefa marcada como processing.")
        print("Mensagem removida da fila.")
    else:
        print("\nATENÇÃO: resultado inesperado.")