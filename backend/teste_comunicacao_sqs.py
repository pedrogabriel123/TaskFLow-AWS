
import boto3
import json
import uuid

REGIAO = "us-east-2"

URL_FILA = (
    "https://sqs.us-east-2.amazonaws.com/"
    "864118801516/taskflow-tarefas.fifo"
)

cliente_sqs = boto3.client("sqs", region_name=REGIAO)

# Identificadores exclusivos para evitar colisões de deduplicação.
identificador_evento = str(uuid.uuid4())
identificador_tarefa = str(uuid.uuid4())

mensagem = {
    "event_id": identificador_evento,
    "event_type": "task.created",
    "task_id": identificador_tarefa
}

print("1. Publicando mensagem...")

resposta_envio = cliente_sqs.send_message(
    QueueUrl=URL_FILA,
    MessageBody=json.dumps(mensagem),
    MessageGroupId="taskflow-validacao",
    MessageDeduplicationId=identificador_evento
)

print("Mensagem publicada:", resposta_envio["MessageId"])

print("\n2. Recebendo mensagem...")

resposta_recebimento = cliente_sqs.receive_message(
    QueueUrl=URL_FILA,
    MaxNumberOfMessages=1,
    WaitTimeSeconds=2,
    VisibilityTimeout=30
)

mensagens = resposta_recebimento.get("Messages", [])

if not mensagens:
    raise RuntimeError("Nenhuma mensagem foi recebida.")

mensagem_recebida = mensagens[0]
corpo_recebido = json.loads(mensagem_recebida["Body"])

if corpo_recebido != mensagem:
    raise RuntimeError("O conteúdo recebido não corresponde ao enviado.")

print("Mensagem recebida corretamente!")
print("Event ID:", corpo_recebido["event_id"])
print("Task ID:", corpo_recebido["task_id"])

print("\n3. Excluindo mensagem...")

cliente_sqs.delete_message(
    QueueUrl=URL_FILA,
    ReceiptHandle=mensagem_recebida["ReceiptHandle"]
)

print("Mensagem excluída com sucesso!")

print("\nTESTE COMPLETO: SUCESSO!")
