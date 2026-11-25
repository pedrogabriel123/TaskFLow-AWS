import time

from app.database import claim_next_queued_task, update_task, recover_stale_tasks
from app.processing import process_text


POLL_INTERVAL = 2

RECOVERY_INTERVAL = 10  # Intervalo em segundos para verificar tarefas abandonadas.
STALE_TASK_SECONDS = 60  # Tempo em segundos para considerar uma tarefa como abandonada.

def process_task(task):
    task_id = task["id"]

    print(f"\n[WORKER] Processando tarefa: {task_id}")

    try:
        result = process_text(
            task["input_text"],
            task["operation"]
        )

        update_task(
            task_id,
            status="completed",
            result=result
        )

        print(f"[WORKER] Tarefa concluída: {task_id}")

    except Exception as error:
        update_task(
            task_id,
            status="failed",
            result=str(error)
        )

        print(f"[WORKER] Falha na tarefa: {task_id}")
        print(f"[WORKER] Erro: {error}")


def run_worker():
    print("[WORKER] Worker iniciado!")
    print("[WORKER] Aguardando tarefas...")

    ultima_verificacao = 0

    while True:
        
        agora = time.monotonic()

        # Verifica periodicamente tarefas abandonadas.
        if agora - ultima_verificacao >= RECOVERY_INTERVAL:
            recuperadas = recover_stale_tasks(
                stale_after_seconds=STALE_TASK_SECONDS
            )

            if recuperadas > 0:
                print(
                    f"[WORKER] {recuperadas} tarefa(s) recuperada(s)."
                )

            ultima_verificacao = agora
        
        # Tenta consumir uma mensagem da fila caso exista.
        task = claim_next_queued_task()

        if task is None:
            time.sleep(POLL_INTERVAL)
            continue

        process_task(task)


if __name__ == "__main__":
    try:
        run_worker()

    except KeyboardInterrupt:
        print("\n[WORKER] Encerrado pelo usuário.")