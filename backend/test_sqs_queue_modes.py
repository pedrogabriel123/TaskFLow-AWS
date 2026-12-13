
from unittest.mock import MagicMock, patch

from messaging.sqs_queue import SQSQueue


def testar_publicacao_fifo():

    with patch("messaging.sqs_queue.boto3.client") as cliente_mock:

        cliente = MagicMock()
        cliente.send_message.return_value = {
            "MessageId": "mensagem-fifo-123"
        }

        cliente_mock.return_value = cliente

        fila = SQSQueue(
            fila_url="https://sqs.us-east-2.amazonaws.com/123456789012/taskflow-tarefas.fifo",
            regiao_aws="us-east-2",
            tipo_fila="fifo"
        )

        resultado = fila.publicar_mensagem(
            corpo='{"event_type":"task.created"}',
            event_id="evento-123",
            task_id="tarefa-456"
        )

        parametros = cliente.send_message.call_args.kwargs

        assert resultado == "mensagem-fifo-123"
        assert parametros["MessageGroupId"] == "tarefa-456"
        assert parametros["MessageDeduplicationId"] == "evento-123"

        print("FIFO: publicação validada!")


def testar_publicacao_standard():

    with patch("messaging.sqs_queue.boto3.client") as cliente_mock:

        cliente = MagicMock()
        cliente.send_message.return_value = {
            "MessageId": "mensagem-standard-123"
        }

        cliente_mock.return_value = cliente

        fila = SQSQueue(
            fila_url="https://sqs.us-east-2.amazonaws.com/123456789012/taskflow-tarefas",
            regiao_aws="us-east-2",
            tipo_fila="standard"
        )

        resultado = fila.publicar_mensagem(
            corpo='{"event_type":"task.created"}',
            event_id="evento-123",
            task_id="tarefa-456"
        )

        parametros = cliente.send_message.call_args.kwargs

        assert resultado == "mensagem-standard-123"
        assert "MessageGroupId" not in parametros
        assert "MessageDeduplicationId" not in parametros

        print("Standard: publicação validada!")


def testar_rejeicao_url_incompativel():

    try:
        SQSQueue(
            fila_url="https://sqs.us-east-2.amazonaws.com/123456789012/taskflow-tarefas",
            regiao_aws="us-east-2",
            tipo_fila="fifo"
        )

    except ValueError:
        print("Validação de URL: incompatibilidade rejeitada!")

    else:
        raise AssertionError(
            "A configuração incompatível deveria ser rejeitada."
        )


if __name__ == "__main__":

    testar_publicacao_fifo()
    testar_publicacao_standard()
    testar_rejeicao_url_incompativel()

    print("\nTodos os testes passaram!")
