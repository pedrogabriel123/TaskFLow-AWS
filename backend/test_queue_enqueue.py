from app.database import create_task, get_connection


print("Criando tarefa e inserindo na fila...")

task = create_task(
    input_text="Esta tarefa foi criada e enfileirada pelo TaskFlow AWS.",
    operation="word_count"
)

print("\nTarefa criada:")
print(task)

with get_connection() as connection:

    message = connection.execute("""
        SELECT *
        FROM task_queue
        WHERE task_id = ?
    """, (task["id"],)).fetchone()

print("\nMensagem encontrada na fila:")

if message:
    print(dict(message))
    print("\nTESTE DE ENFILEIRAMENTO CONCLUÍDO COM SUCESSO!")
else:
    print("ERRO: mensagem não encontrada na fila.")