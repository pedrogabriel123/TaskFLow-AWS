
import sqlite3
import uuid

from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path


# Localização do banco de dados
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_DIR = PROJECT_ROOT / "database"
DATABASE_PATH = DATABASE_DIR / "tasks.db"


# Estados permitidos para uma tarefa
TASK_STATUSES = (
    "pending",
    "processing",
    "completed",
    "failed"
)


@contextmanager
def get_connection():
    """
    Abre uma conexão com o SQLite e garante seu fechamento.
    """

    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def init_db():
    """
    Cria a tabela tasks e a tabela task_queue caso elas ainda não existam.
    """

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (

                id TEXT PRIMARY KEY,

                input_text TEXT NOT NULL,

                operation TEXT NOT NULL,

                status TEXT NOT NULL
                    CHECK (
                        status IN (
                            'pending',
                            'processing',
                            'completed',
                            'failed'
                        )
                    ),

                result TEXT,

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL

            )
        """)
        
        connection.execute("""
            CREATE TABLE IF NOT EXISTS task_queue (
                queue_id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL UNIQUE,
                queued_at TEXT NOT NULL,

                FOREIGN KEY (task_id)
                    REFERENCES tasks(id)
                    ON DELETE CASCADE
            )
        """)


def create_task(input_text, operation):
    task_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:

        # 1. Cria o registro principal da tarefa
        connection.execute("""
            INSERT INTO tasks (
                id,
                input_text,
                operation,
                status,
                result,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            task_id,
            input_text,
            operation,
            "pending",
            None,
            now,
            now
        ))

        # 2. Cria a mensagem correspondente na fila
        connection.execute("""
            INSERT INTO task_queue (
                task_id,
                queued_at
            )
            VALUES (?, ?)
        """, (
            task_id,
            now
        ))

        # 3. Recupera o registro criado
        task = connection.execute("""
            SELECT *
            FROM tasks
            WHERE id = ?
        """, (task_id,)).fetchone()

        return dict(task)


def get_task(task_id):
    """
    Busca uma tarefa pelo seu identificador.
    """

    with get_connection() as connection:

        task = connection.execute("""
            SELECT *
            FROM tasks
            WHERE id = ?
        """, (task_id,)).fetchone()

    if task is None:
        return None

    return dict(task)


def update_task(task_id, status, result=None):
    """
    Atualiza o estado e o resultado de uma tarefa.
    """

    if status not in TASK_STATUSES:
        raise ValueError("Estado de tarefa inválido.")

    current_time = datetime.now(
        timezone.utc
    ).isoformat()

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE tasks
            SET
                status = ?,
                result = ?,
                updated_at = ?
            WHERE id = ?
        """, (
            status,
            result,
            current_time,
            task_id
        ))

        if cursor.rowcount == 0:
            return None

    return get_task(task_id)


def list_tasks():
    """
    Retorna todas as tarefas, da mais recente para a mais antiga.
    """

    with get_connection() as connection:

        tasks = connection.execute("""
            SELECT *
            FROM tasks
            ORDER BY created_at DESC
        """).fetchall()

    return [dict(task) for task in tasks]
'''
def claim_next_task():
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        task = connection.execute("""
            SELECT *
            FROM tasks
            WHERE status = 'pending'
            ORDER BY created_at ASC
            LIMIT 1
        """).fetchone()

        if task is None:
            return None

        task_id = task["id"]

        now = datetime.now(timezone.utc).isoformat()

        connection.execute("""
            UPDATE tasks
            SET status = 'processing',
                updated_at = ?
            WHERE id = ?
              AND status = 'pending'
        """, (now, task_id))

        claimed_task = connection.execute("""
            SELECT *
            FROM tasks
            WHERE id = ?
        """, (task_id,)).fetchone()

        return dict(claimed_task)
'''    
def claim_next_queued_task():
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        message = connection.execute("""
            SELECT q.queue_id, q.task_id
            FROM task_queue AS q
            JOIN tasks AS t ON t.id = q.task_id
            WHERE t.status = 'pending'
            ORDER BY q.queue_id ASC
            LIMIT 1
        """).fetchone()

        if message is None:
            return None

        task_id = message["task_id"]
        now = datetime.now(timezone.utc).isoformat()

        updated = connection.execute("""
            UPDATE tasks
            SET status = 'processing',
                updated_at = ?
            WHERE id = ?
              AND status = 'pending'
        """, (now, task_id))

        if updated.rowcount != 1:
            return None

        connection.execute("""
            DELETE FROM task_queue
            WHERE queue_id = ?
        """, (message["queue_id"],))

        task = connection.execute("""
            SELECT *
            FROM tasks
            WHERE id = ?
        """, (task_id,)).fetchone()

        return dict(task)
    
def recover_stale_tasks(stale_after_seconds=60):
    """
    Recupera tarefas que permaneceram em processamento
    por mais tempo do que o limite estabelecido.
    """

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=stale_after_seconds)

    now_string = now.isoformat()
    cutoff_string = cutoff.isoformat()

    recovered_count = 0

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        stale_tasks = connection.execute("""
            SELECT id
            FROM tasks
            WHERE status = 'processing'
              AND updated_at < ?
        """, (cutoff_string,)).fetchall()

        for task in stale_tasks:
            task_id = task["id"]

            connection.execute("""
                UPDATE tasks
                SET status = 'pending',
                    updated_at = ?
                WHERE id = ?
                  AND status = 'processing'
            """, (now_string, task_id))

            connection.execute("""
                INSERT OR IGNORE INTO task_queue (
                    task_id,
                    queued_at
                )
                VALUES (?, ?)
            """, (task_id, now_string))

            recovered_count += 1

    return recovered_count