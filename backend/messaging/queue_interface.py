
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class MensagemRecebida:
    """
    Representa uma mensagem recebida do sistema de mensageria.

    O recibo identifica a entrega específica da mensagem
    e será utilizado para excluí-la ou alterar sua visibilidade.
    """

    id_mensagem: str
    recibo: str
    corpo: str
    tentativas_recebimento: int


class InterfaceFila(Protocol):
    """
    Define o contrato de comunicação com o sistema de mensageria.
    """

    def publicar_mensagem(
        self,
        corpo: str,
        event_id: str,
        task_id: str
    ) -> str:
        """
        Publica uma mensagem na fila.

        event_id:
            Identificador único do evento Outbox.
            Utilizado como chave de deduplicação no FIFO.

        task_id:
            Identificador da tarefa.
            Utilizado como grupo de mensagens no FIFO.

        Retorna o identificador fornecido pelo serviço.
        """

        ...

    def receber_mensagens(
        self,
        quantidade_maxima: int = 1,
        tempo_espera: int = 20,
        tempo_visibilidade: int = 60
    ) -> list[MensagemRecebida]:
        """
        Recebe mensagens disponíveis na fila.

        O recebimento não exclui a mensagem.
        Ela permanece temporariamente invisível para outros consumidores.
        """

        ...

    def excluir_mensagem(self, recibo: str) -> None:
        """
        Confirma o processamento e solicita a exclusão da mensagem.
        """

        ...

    def alterar_visibilidade(
        self,
        recibo: str,
        tempo_visibilidade: int
    ) -> None:
        """
        Altera o período durante o qual a mensagem permanece invisível.
        """

        ...
