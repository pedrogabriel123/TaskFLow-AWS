
import json
import logging
import threading
import uuid

from datetime import datetime, timezone

from app.config import ConfiguracoesAWS
from app.database import (
    init_db,
    get_task,
    iniciar_execucao,
    renovar_lease,
    concluir_tarefa,
    falhar_tarefa,
    liberar_execucao
)
from app.processing import process_text
from messaging.sqs_queue import SQSQueue


# ============================================================
# Configurações operacionais do Worker
# ============================================================

DURACAO_LEASE = 120
INTERVALO_HEARTBEAT = 30
TEMPO_ESPERA_SQS = 20
TEMPO_VISIBILIDADE_INICIAL = DURACAO_LEASE


# ============================================================
# Configuração dos registros de execução
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | "
        "%(levelname)s | "
        "%(threadName)s | "
        "%(message)s"
    )
)

logger = logging.getLogger("taskflow.worker")


# ============================================================
# Heartbeat
# ============================================================

def executar_heartbeat(
    task_id: str,
    execution_token: str,
    receipt_handle: str,
    parar: threading.Event,
    propriedade_perdida: threading.Event
):
    """
    Renova periodicamente a lease no SQLite e a visibilidade
    da mensagem no SQS.

    Se a lease não puder ser renovada, a execução deixa de
    ser considerada proprietária da tarefa.
    """

    while not parar.wait(INTERVALO_HEARTBEAT):

        try:
            lease_renovada = renovar_lease(
                task_id,
                execution_token,
                lease_seconds=DURACAO_LEASE
            )

            if not lease_renovada:
                logger.warning(
                    "A execução perdeu a autorização da tarefa %s.",
                    task_id
                )

                propriedade_perdida.set()
                return

        except Exception:
            logger.exception(
                "Erro ao renovar a lease da tarefa %s.",
                task_id
            )

            propriedade_perdida.set()
            return

        try:
            fila.alterar_visibilidade(
                receipt_handle,
                DURACAO_LEASE
            )

        except Exception:
            # A lease continua protegendo a tarefa no SQLite.
            # Tentaremos renovar a visibilidade novamente
            # no próximo ciclo do heartbeat.
            logger.exception(
                "Erro ao renovar a visibilidade da mensagem "
                "da tarefa %s.",
                task_id
            )


# ============================================================
# Controle auxiliar de execução
# ============================================================

def interromper_heartbeat(
    parar: threading.Event,
    thread_heartbeat: threading.Thread
):
    """
    Solicita a interrupção do heartbeat e aguarda sua thread.
    """

    parar.set()
    thread_heartbeat.join()


def excluir_mensagem(receipt_handle: str):
    """
    Exclui uma mensagem após a confirmação de que seu
    processamento não precisa mais ser repetido.
    """

    fila.excluir_mensagem(receipt_handle)


def adiar_mensagem(
    receipt_handle: str,
    lease_expires_at: str
):
    """
    Adia uma mensagem cuja tarefa já está sob processamento
    autorizado por outra execução.
    """

    expiracao = datetime.fromisoformat(lease_expires_at)

    agora = datetime.now(timezone.utc)

    segundos_restantes = (
        expiracao - agora
    ).total_seconds()

    tempo_visibilidade = max(
        1,
        min(
            int(segundos_restantes) + 1,
            DURACAO_LEASE
        )
    )

    fila.alterar_visibilidade(
        receipt_handle,
        tempo_visibilidade
    )


# ============================================================
# Processamento de mensagens
# ============================================================

def processar_mensagem(mensagem):
    """
    Processa uma mensagem recebida do SQS.

    O resultado somente é persistido se a execução continuar
    autorizada pelo token e pela lease.
    """

    receipt_handle = mensagem.recibo

    # --------------------------------------------------------
    # 1. Interpretar o evento recebido
    # --------------------------------------------------------

    evento = json.loads(mensagem.corpo)

    event_id = evento.get("event_id")
    event_type = evento.get("event_type")
    task_id = evento.get("task_id")

    if not all((event_id, event_type, task_id)):
        raise ValueError("Mensagem sem os campos obrigatórios.")

    if event_type != "task.created":
        raise ValueError(
            f"Tipo de evento desconhecido: {event_type}"
        )

    logger.info(
        "Evento recebido: %s | Tarefa: %s",
        event_id,
        task_id
    )

    # --------------------------------------------------------
    # 2. Consultar a tarefa
    # --------------------------------------------------------

    tarefa = get_task(task_id)

    if tarefa is None:
        raise ValueError(
            f"A tarefa {task_id} não existe no banco de dados."
        )

    # --------------------------------------------------------
    # 3. Verificar se a tarefa já terminou
    # --------------------------------------------------------

    if tarefa["status"] in ("completed", "failed"):

        logger.info(
            "Tarefa %s já está em estado terminal: %s.",
            task_id,
            tarefa["status"]
        )

        excluir_mensagem(receipt_handle)
        return

    # --------------------------------------------------------
    # 4. Tentar assumir a execução
    # --------------------------------------------------------

    execution_token = str(uuid.uuid4())

    tarefa = iniciar_execucao(
        task_id,
        execution_token,
        lease_seconds=DURACAO_LEASE
    )

    if tarefa is None:
        raise ValueError(
            f"A tarefa {task_id} desapareceu do banco de dados."
        )

    # O token retornado precisa ser o token desta execução.
    if tarefa["execution_token"] != execution_token:

        if tarefa["status"] in ("completed", "failed"):

            logger.info(
                "Tarefa %s terminou durante a tentativa de aquisição.",
                task_id
            )

            excluir_mensagem(receipt_handle)
            return

        if (
            tarefa["status"] == "processing"
            and tarefa["lease_expires_at"] is not None
        ):

            logger.info(
                "Tarefa %s já está sendo processada por outra execução.",
                task_id
            )

            adiar_mensagem(
                receipt_handle,
                tarefa["lease_expires_at"]
            )

            return

        raise RuntimeError(
            f"Não foi possível assumir a tarefa {task_id}."
        )

    logger.info(
        "Execução assumida: tarefa %s | tentativa %s.",
        task_id,
        tarefa["attempt_count"]
    )

    # --------------------------------------------------------
    # 5. Iniciar o heartbeat
    # --------------------------------------------------------

    parar_heartbeat = threading.Event()
    propriedade_perdida = threading.Event()

    thread_heartbeat = threading.Thread(
        target=executar_heartbeat,
        args=(
            task_id,
            execution_token,
            receipt_handle,
            parar_heartbeat,
            propriedade_perdida
        ),
        name=f"heartbeat-{task_id[:8]}",
        daemon=True
    )

    thread_heartbeat.start()

    # --------------------------------------------------------
    # 6. Executar a operação solicitada
    # --------------------------------------------------------

    try:

        resultado = process_text(
            tarefa["input_text"],
            tarefa["operation"]
        )

    except ValueError as erro:

        interromper_heartbeat(
            parar_heartbeat,
            thread_heartbeat
        )

        if propriedade_perdida.is_set():
            logger.warning(
                "Falha ignorada: a execução perdeu a autorização "
                "da tarefa %s.",
                task_id
            )
            return

        # Erro definitivo da operação.
        falha_registrada = falhar_tarefa(
            task_id,
            execution_token,
            str(erro)
        )

        if falha_registrada:

            logger.error(
                "Tarefa %s encerrada com falha definitiva: %s",
                task_id,
                erro
            )

            excluir_mensagem(receipt_handle)

        else:
            logger.warning(
                "Não foi possível registrar a falha da tarefa %s.",
                task_id
            )

        return

    except Exception:

        interromper_heartbeat(
            parar_heartbeat,
            thread_heartbeat
        )

        if propriedade_perdida.is_set():
            logger.warning(
                "Execução interrompida após perda da autorização: %s.",
                task_id
            )
            return

        # Falha inesperada: não excluir a mensagem.
        # A tarefa volta a ficar pendente e o SQS poderá
        # entregar a mensagem novamente.
        liberacao_realizada = liberar_execucao(
            task_id,
            execution_token
        )

        if liberacao_realizada:
            logger.exception(
                "Falha transitória durante o processamento da tarefa %s.",
                task_id
            )
        else:
            logger.warning(
                "Não foi possível liberar a tarefa %s.",
                task_id
            )

        return

    # --------------------------------------------------------
    # 7. Encerrar o heartbeat antes da persistência final
    # --------------------------------------------------------

    interromper_heartbeat(
        parar_heartbeat,
        thread_heartbeat
    )

    if propriedade_perdida.is_set():
        logger.warning(
            "Resultado descartado: execução perdeu a autorização "
            "da tarefa %s.",
            task_id
        )
        return

    # --------------------------------------------------------
    # 8. Persistir o resultado
    # --------------------------------------------------------

    conclusao_realizada = concluir_tarefa(
        task_id,
        execution_token,
        resultado
    )

    if not conclusao_realizada:

        logger.warning(
            "Não foi possível concluir a tarefa %s. "
            "A mensagem será preservada para nova entrega.",
            task_id
        )

        return

    logger.info(
        "Tarefa %s concluída com sucesso.",
        task_id
    )

    # --------------------------------------------------------
    # 9. Excluir a mensagem do SQS
    # --------------------------------------------------------

    excluir_mensagem(receipt_handle)

    logger.info(
        "Mensagem da tarefa %s excluída do SQS.",
        task_id
    )


# ============================================================
# Inicialização do Worker
# ============================================================

def iniciar_worker():
    """
    Inicializa o consumidor e mantém o Worker em execução.
    """
    init_db()

    while True:

        try:

            mensagens = fila.receber_mensagens(
                quantidade_maxima=1,
                tempo_espera=TEMPO_ESPERA_SQS,
                tempo_visibilidade=TEMPO_VISIBILIDADE_INICIAL
            )

            for mensagem in mensagens:

                try:
                    processar_mensagem(mensagem)

                except Exception:
                    logger.exception(
                        "Erro ao processar mensagem %s. "
                        "A mensagem não será excluída.",
                        mensagem.id_mensagem
                    )

        except KeyboardInterrupt:

            logger.info("Encerramento solicitado pelo operador.")
            break

        except Exception:

            logger.exception(
                "Erro na comunicação com o SQS. "
                "Nova tentativa em 5 segundos."
            )

            threading.Event().wait(5)


# ============================================================
# Ponto de entrada
# ============================================================

if __name__ == "__main__":

    configuracoes = ConfiguracoesAWS.carregar()

    fila = SQSQueue(
        fila_url=configuracoes.fila_url,
        regiao_aws=configuracoes.regiao,
        tipo_fila=configuracoes.tipo_fila
    )

    logger.info("Worker iniciado.")
    logger.info("Região AWS: %s", configuracoes.regiao)
    logger.info("Modalidade SQS: %s", configuracoes.tipo_fila.upper())

    iniciar_worker()
