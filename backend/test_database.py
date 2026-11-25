
import tempfile
from pathlib import Path

from app import database


# Utiliza um banco temporário para não alterar
# os dados reais do projeto durante os testes.
with tempfile.TemporaryDirectory() as temp_dir:

    temp_path = Path(temp_dir)

    database.DATABASE_DIR = temp_path
    database.DATABASE_PATH = temp_path / "test_tasks.db"

    # 1. Inicializa o banco
    database.init_db()

    print("1. Banco de dados criado!")

    # 2. Registra uma tarefa
    task = database.create_task(
        input_text="Olá mundo! Este é um teste.",
        operation="word_count"
    )

    print("\n2. Tarefa criada:")
    print(task)

    # 3. Confere o estado inicial
    assert task["status"] == "pending"

    # 4. Atualiza a tarefa
    updated_task = database.update_task(
        task_id=task["id"],
        status="completed",
        result="6"
    )

    print("\n3. Tarefa atualizada:")
    print(updated_task)

    # 5. Consulta a tarefa
    retrieved_task = database.get_task(task["id"])

    assert retrieved_task["status"] == "completed"
    assert retrieved_task["result"] == "6"

    print("\n4. Consulta individual realizada!")

    # 6. Lista todas as tarefas
    tasks = database.list_tasks()

    print("\n5. Tarefas registradas:")
    print(tasks)

    assert len(tasks) == 1

    print("\nTODOS OS TESTES FORAM CONCLUÍDOS COM SUCESSO!")
