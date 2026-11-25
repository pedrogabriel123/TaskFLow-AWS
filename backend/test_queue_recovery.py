from app.database import (
    recover_stale_tasks,
    get_connection
)

print("Iniciando teste de recuperação de tarefas...")

# Consulta as tarefas que estão em processamento.
with get_connection() as connection:
    processing_tasks = connection.execute("""
        SELECT id, status, updated_at
        FROM tasks
        WHERE status = 'processing'
    """).fetchall()

print(f"\nTarefas em processamento encontradas: {len(processing_tasks)}")

for task in processing_tasks:
    print(f"ID: {task['id']}")
    print(f"Status: {task['status']}")
    print(f"Última atualização: {task['updated_at']}")

# Utilizamos 5 segundos para facilitar o teste.
recovered_count = recover_stale_tasks(stale_after_seconds=5)

print(f"\nTarefas recuperadas: {recovered_count}")

# Verifica novamente os registros.
with get_connection() as connection:
    pending_tasks = connection.execute("""
        SELECT t.id, t.status, q.queue_id
        FROM tasks AS t
        LEFT JOIN task_queue AS q
            ON q.task_id = t.id
        WHERE t.status = 'pending'
          AND q.queue_id IS NOT NULL
    """).fetchall()

print("\nTarefas pendentes com mensagem na fila:")

for task in pending_tasks:
    print(f"ID: {task['id']} | Status: {task['status']}")

if recovered_count > 0:
    print("\nRECUPERAÇÃO EXECUTADA COM SUCESSO!")
else:
    print("\nNenhuma tarefa abandonada precisava ser recuperada.")