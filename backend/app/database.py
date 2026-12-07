
import sqlite3
import uuid
import json

from contextlib import contextmanager
from datetime import datetime, timezone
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
    Cria a tabelas tasks e outbox caso ainda não existam.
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
            CREATE TABLE IF NOT EXISTS outbox (
                event_id TEXT PRIMARY KEY,

                task_id TEXT NOT NULL,

                event_type TEXT NOT NULL,

                payload TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'published')),

                attempt_count INTEGER NOT NULL DEFAULT 0,

                last_error TEXT,

                created_at TEXT NOT NULL,

                published_at TEXT,

                FOREIGN KEY(task_id)
                    REFERENCES tasks(id)
                    ON DELETE RESTRICT
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_outbox_status_created
            ON outbox(status, created_at)
        """)



def create_task(input_text, operation):
    """
    Cria uma tarefa e seu evento Outbox na mesma transação.
    """

    task_id = str(uuid.uuid4())
    event_id = str(uuid.uuid4())

    now = datetime.now(timezone.utc).isoformat()

    payload = json.dumps({
        "event_id": event_id,
        "event_type": "task.created",
        "task_id": task_id
    }, ensure_ascii=False)

    with get_connection() as connection:

        # 1. Registra a tarefa.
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

        # 2. Registra o evento Outbox.
        connection.execute("""
            INSERT INTO outbox (
                event_id,
                task_id,
                event_type,
                payload,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            event_id,
            task_id,
            "task.created",
            payload,
            "pending",
            now
        ))

        # 3. Recupera a tarefa criada.
        task = connection.execute("""
            SELECT *
            FROM tasks
            WHERE id = ?
        """, (task_id,)).fetchone()

        return dict(task)

def listar_eventos_pendentes(limite=10):
    """
    Retorna os eventos que aguardam publicação.
    """

    if not 1 <= limite <= 100:
        raise ValueError(
            "O limite deve estar entre 1 e 100."
        )

    with get_connection() as connection:

        eventos = connection.execute("""
            SELECT *
            FROM outbox
            WHERE status = 'pending'
            ORDER BY created_at ASC, event_id ASC
            LIMIT ?
        """, (limite,)).fetchall()

    return [dict(evento) for evento in eventos]

def marcar_evento_publicado(event_id):
    """
    Marca um evento como publicado no SQS.
    """

    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE outbox
            SET
                status = 'published',
                published_at = ?,
                last_error = NULL
            WHERE event_id = ?
              AND status = 'pending'
        """, (
            now,
            event_id
        ))

        return cursor.rowcount == 1
    
def registrar_falha_publicacao(event_id, erro):
    """
    Registra uma falha e incrementa as tentativas de publicação.
    """

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE outbox
            SET
                attempt_count = attempt_count + 1,
                last_error = ?
            WHERE event_id = ?
              AND status = 'pending'
        """, (
            str(erro),
            event_id
        ))

        return cursor.rowcount == 1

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
