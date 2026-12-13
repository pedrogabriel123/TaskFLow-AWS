
import boto3

from botocore.exceptions import BotoCoreError, ClientError

from messaging.queue_interface import (
    InterfaceFila,
    MensagemRecebida
)


class SQSQueue(InterfaceFila):
    """
    Implementação da InterfaceFila utilizando Amazon SQS.

    Compatível com filas Standard e FIFO.
    """

    def __init__(
        self,
        fila_url: str,
        regiao_aws: str,
        tipo_fila: str = "fifo"
    ):
        self.fila_url = fila_url
        self.tipo_fila = tipo_fila.strip().lower()

        if self.tipo_fila not in ("standard", "fifo"):
            raise ValueError(
                "O tipo de fila deve ser 'standard' ou 'fifo'."
            )

        nome_fila = fila_url.rstrip("/").split("/")[-1]
        fila_e_fifo = nome_fila.endswith(".fifo")

        if self.tipo_fila == "fifo" and not fila_e_fifo:
            raise ValueError(
                "A URL informada não corresponde a uma fila FIFO."
            )

        if self.tipo_fila == "standard" and fila_e_fifo:
            raise ValueError(
                "A URL informada corresponde a uma fila FIFO."
            )

        self.cliente = boto3.client(
            "sqs",
            region_name=regiao_aws
        )

    def publicar_mensagem(
        self,
        corpo: str,
        event_id: str,
        task_id: str
    ) -> str:
        """
        Publica uma mensagem na fila SQS.

        Na modalidade FIFO, utiliza:
        - event_id como identificador de deduplicação;
        - task_id como identificador do grupo de mensagens.

        Na modalidade Standard, esses parâmetros são omitidos.
        """

        parametros = {
            "QueueUrl": self.fila_url,
            "MessageBody": corpo
        }

        if self.tipo_fila == "fifo":

            if not event_id or not task_id:
                raise ValueError(
                    "FIFO exige event_id e task_id."
                )

            parametros.update({
                "MessageGroupId": task_id,
                "MessageDeduplicationId": event_id
            })

        try:
            resposta = self.cliente.send_message(
                **parametros
            )

            return resposta["MessageId"]

        except (BotoCoreError, ClientError) as erro:
            raise RuntimeError(
                "Não foi possível publicar a mensagem no SQS."
            ) from erro

    def receber_mensagens(
        self,
        quantidade_maxima: int = 1,
        tempo_espera: int = 20,
        tempo_visibilidade: int = 60
    ) -> list[MensagemRecebida]:
        """
        Recebe mensagens disponíveis na fila SQS.
        """

        if not 1 <= quantidade_maxima <= 10:
            raise ValueError(
                "A quantidade máxima deve estar entre 1 e 10."
            )

        if not 0 <= tempo_espera <= 20:
            raise ValueError(
                "O tempo de espera deve estar entre 0 e 20 segundos."
            )

        if not 0 <= tempo_visibilidade <= 43200:
            raise ValueError(
                "O tempo de visibilidade deve estar entre 0 e 43200 segundos."
            )

        try:
            resposta = self.cliente.receive_message(
                QueueUrl=self.fila_url,
                MaxNumberOfMessages=quantidade_maxima,
                WaitTimeSeconds=tempo_espera,
                VisibilityTimeout=tempo_visibilidade,
                MessageSystemAttributeNames=[
                    "ApproximateReceiveCount"
                ]
            )

            mensagens = []

            for mensagem in resposta.get("Messages", []):
                mensagens.append(
                    MensagemRecebida(
                        id_mensagem=mensagem["MessageId"],
                        recibo=mensagem["ReceiptHandle"],
                        corpo=mensagem["Body"],
                        tentativas_recebimento=int(
                            mensagem.get("Attributes", {}).get(
                                "ApproximateReceiveCount",
                                "1"
                            )
                        )
                    )
                )

            return mensagens

        except (BotoCoreError, ClientError) as erro:
            raise RuntimeError(
                "Não foi possível receber mensagens do SQS."
            ) from erro

    def excluir_mensagem(self, recibo: str) -> None:
        """
        Exclui uma mensagem após o processamento bem-sucedido.
        """

        try:
            self.cliente.delete_message(
                QueueUrl=self.fila_url,
                ReceiptHandle=recibo
            )

        except (BotoCoreError, ClientError) as erro:
            raise RuntimeError(
                "Não foi possível excluir a mensagem do SQS."
            ) from erro

    def alterar_visibilidade(
        self,
        recibo: str,
        tempo_visibilidade: int
    ) -> None:
        """
        Altera o tempo de invisibilidade da mensagem.
        """

        if not 0 <= tempo_visibilidade <= 43200:
            raise ValueError(
                "O tempo de visibilidade deve estar entre 0 e 43200 segundos."
            )

        try:
            self.cliente.change_message_visibility(
                QueueUrl=self.fila_url,
                ReceiptHandle=recibo,
                VisibilityTimeout=tempo_visibilidade
            )

        except (BotoCoreError, ClientError) as erro:
            raise RuntimeError(
                "Não foi possível alterar a visibilidade da mensagem."
            ) from erro
