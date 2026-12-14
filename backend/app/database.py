import os
import sqlite3
import uuid
import json

from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path



# Localização padrão do banco durante o desenvolvimento.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_DIR_LOCAL = PROJECT_ROOT / "database"

# Permite definir um caminho externo para o banco na implantação.
DATABASE_PATH = Path(
    os.getenv(
        "TASKFLOW_DATABASE_PATH",
        str(DATABASE_DIR_LOCAL / "tasks.db")
    )
).expanduser()

DATABASE_DIR = DATABASE_PATH.parent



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
                status TEXT NOT NULL CHECK(
                    status IN ('pending', 'processing', 'completed', 'failed')
                ),
                result TEXT,
                execution_token TEXT,
                processing_started_at TEXT,
                lease_expires_at TEXT,
                attempt_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        
        """Cria a tabela outbox para armazenar eventos de tarefas"""
        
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


def iniciar_execucao(
    task_id: str,
    execution_token: str,
    lease_seconds: int = 120
):
    """
    Tenta assumir uma tarefa para processamento.

    Uma tarefa pode ser assumida quando:
    - Está pendente; ou
    - Está em processamento, mas sua lease expirou.

    Retorna a tarefa atualizada ou None se ela não existir.
    """

    if lease_seconds <= 0:
        raise ValueError("A duração da lease deve ser positiva.")

    agora = datetime.now(timezone.utc)
    agora_iso = agora.isoformat(timespec="microseconds")
    expiracao_iso = (
        agora + timedelta(seconds=lease_seconds)
    ).isoformat(timespec="microseconds")

    with get_connection() as connection:

        connection.execute("""
            UPDATE tasks
            SET
                status = 'processing',
                execution_token = ?,
                processing_started_at = ?,
                lease_expires_at = ?,
                attempt_count = attempt_count + 1,
                updated_at = ?
            WHERE id = ?
              AND (
                    status = 'pending'
                    OR (
                        status = 'processing'
                        AND (
                            lease_expires_at IS NULL
                            OR lease_expires_at <= ?
                        )
                    )
              )
        """, (
            execution_token,
            agora_iso,
            expiracao_iso,
            agora_iso,
            task_id,
            agora_iso
        ))

        tarefa = connection.execute("""
            SELECT *
            FROM tasks
            WHERE id = ?
        """, (task_id,)).fetchone()

    if tarefa is None:
        return None

    return dict(tarefa)


def renovar_lease(
    task_id: str,
    execution_token: str,
    lease_seconds: int = 120
) -> bool:
    """
    Renova a autorização de uma execução ainda válida.
    """

    if lease_seconds <= 0:
        raise ValueError("A duração da lease deve ser positiva.")

    agora = datetime.now(timezone.utc)
    agora_iso = agora.isoformat(timespec="microseconds")
    nova_expiracao = (
        agora + timedelta(seconds=lease_seconds)
    ).isoformat(timespec="microseconds")

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE tasks
            SET
                lease_expires_at = ?,
                updated_at = ?
            WHERE id = ?
              AND status = 'processing'
              AND execution_token = ?
              AND lease_expires_at > ?
        """, (
            nova_expiracao,
            agora_iso,
            task_id,
            execution_token,
            agora_iso
        ))

        return cursor.rowcount == 1


def concluir_tarefa(
    task_id: str,
    execution_token: str,
    result: str
) -> bool:
    """
    Conclui uma tarefa somente se o token ainda estiver autorizado.
    """

    agora = datetime.now(timezone.utc).isoformat(
        timespec="microseconds"
    )

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE tasks
            SET
                status = 'completed',
                result = ?,
                execution_token = NULL,
                processing_started_at = NULL,
                lease_expires_at = NULL,
                updated_at = ?
            WHERE id = ?
              AND status = 'processing'
              AND execution_token = ?
              AND lease_expires_at > ?
        """, (
            result,
            agora,
            task_id,
            execution_token,
            agora
        ))

        return cursor.rowcount == 1


def falhar_tarefa(
    task_id: str,
    execution_token: str,
    erro: str
) -> bool:
    """
    Registra uma falha definitiva da tarefa.

    Somente a execução autorizada pode registrar a falha.
    """

    agora = datetime.now(timezone.utc).isoformat(
        timespec="microseconds"
    )

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE tasks
            SET
                status = 'failed',
                result = ?,
                execution_token = NULL,
                processing_started_at = NULL,
                lease_expires_at = NULL,
                updated_at = ?
            WHERE id = ?
              AND status = 'processing'
              AND execution_token = ?
              AND lease_expires_at > ?
        """, (
            erro,
            agora,
            task_id,
            execution_token,
            agora
        ))

        return cursor.rowcount == 1



def liberar_execucao(
    task_id: str,
    execution_token: str
) -> bool:
    """
    Libera uma execução após uma falha transitória.

    Somente a execução que ainda possui uma lease válida
    pode liberar a tarefa para uma nova tentativa.
    """

    agora = datetime.now(timezone.utc).isoformat(
        timespec="microseconds"
    )

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE tasks
            SET
                status = 'pending',
                execution_token = NULL,
                processing_started_at = NULL,
                lease_expires_at = NULL,
                updated_at = ?
            WHERE id = ?
              AND status = 'processing'
              AND execution_token = ?
              AND lease_expires_at > ?
        """, (
            agora,
            task_id,
            execution_token,
            agora
        ))

        return cursor.rowcount == 1
    

def verificar_conexao() -> bool:
    """
    Verifica se o banco SQLite está acessível.

    Retorna True quando a conexão e a consulta são realizadas
    com sucesso. Exceções são propagadas para a camada chamadora.
    """

    with get_connection() as connection:
        connection.execute("SELECT 1").fetchone()

    return True



