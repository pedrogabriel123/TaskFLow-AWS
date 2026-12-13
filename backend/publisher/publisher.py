
import logging
import time

from app.config import ConfiguracoesAWS
from app.database import (
    init_db,
    listar_eventos_pendentes,
    marcar_evento_publicado,
    registrar_falha_publicacao,
)
from messaging.queue_interface import InterfaceFila
from messaging.sqs_queue import SQSQueue


logger = logging.getLogger(__name__)


class Publicador:
    def __init__(
        self,
        fila: InterfaceFila,
        intervalo_verificacao: int = 5,
        tamanho_lote: int = 10,
    ):
        if intervalo_verificacao < 1:
            raise ValueError("O intervalo deve ser de pelo menos 1 segundo.")

        if not 1 <= tamanho_lote <= 100:
            raise ValueError("O tamanho do lote deve estar entre 1 e 100.")

        self.fila = fila
        self.intervalo_verificacao = intervalo_verificacao
        self.tamanho_lote = tamanho_lote

    def publicar_eventos_pendentes(self) -> None:
        eventos = listar_eventos_pendentes(self.tamanho_lote)

        for evento in eventos:
            event_id = evento["event_id"]

           
            # Primeira etapa: publicar no SQS.
            try:
                id_mensagem = self.fila.publicar_mensagem(
                    corpo=evento["payload"],
                    event_id=event_id,
                    task_id=evento["task_id"]
                )

            except Exception as erro:
                logger.exception(
                    "Falha ao publicar o evento %s no SQS.",
                    event_id,
                )

                try:
                    registrar_falha_publicacao(event_id, erro)

                except Exception:
                    logger.exception(
                        "Não foi possível registrar a falha do evento %s.",
                        event_id,
                    )

                continue


            # Segunda etapa: registrar a publicação no SQLite.
            try:
                marcado = marcar_evento_publicado(event_id)

                if marcado:
                    logger.info(
                        "Evento %s publicado. Mensagem SQS: %s",
                        event_id,
                        id_mensagem,
                    )
                else:
                    logger.warning(
                        "Evento %s foi enviado, mas não foi marcado "
                        "como publicado no Outbox.",
                        event_id,
                    )

            except Exception:
                logger.exception(
                    "Mensagem enviada ao SQS, mas houve falha ao "
                    "atualizar o evento %s no Outbox.",
                    event_id,
                )

    def executar(self) -> None:
        logger.info("Publisher iniciado.")

        while True:
            try:
                self.publicar_eventos_pendentes()
            except Exception:
                logger.exception(
                    "Erro inesperado durante a execução do Publisher."
                )

            time.sleep(self.intervalo_verificacao)


def main() -> None:
    init_db()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    configuracoes = ConfiguracoesAWS.carregar()

    fila = SQSQueue(
        fila_url=configuracoes.fila_url,
        regiao_aws=configuracoes.regiao,
        tipo_fila=configuracoes.tipo_fila
    )
    
    logger.info(
        "Modalidade SQS: %s",
        configuracoes.tipo_fila.upper()
    )

    publicador = Publicador(fila=fila)
    publicador.executar()


if __name__ == "__main__":
    main()
