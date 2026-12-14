# TaskFlow AWS

> Aplicação acadêmica de processamento assíncrono de tarefas com
> FastAPI, SQLite, Amazon SQS FIFO e Worker Python. O frontend React +
> TypeScript é executado localmente durante a demonstração; o backend e
> os componentes de processamento permanecem na AWS.

## Índice

1. [Visão geral](#1-visão-geral)
2. [Arquitetura e fluxo](#2-arquitetura-e-fluxo)
3. [Infraestrutura AWS](#3-infraestrutura-aws)
4. [Tecnologias](#4-tecnologias)
5. [API](#5-api)
6. [Execução para apresentação](#6-execução-para-apresentação)
7. [Testes pelo terminal](#7-testes-pelo-terminal)
8. [Monitoramento](#8-monitoramento)
9. [Segurança e limitações](#9-segurança-e-limitações)
10. [Estado atual](#10-estado-atual)

---

## 1. Visão geral

O TaskFlow AWS demonstra processamento assíncrono em uma arquitetura
distribuída. A API recebe a solicitação, registra a tarefa e um evento
de publicação no banco de dados. Um Publisher envia o evento para uma
fila SQS FIFO. Um Worker independente consome a mensagem, executa a
operação e persiste o resultado. O cliente consulta o estado da tarefa
pela API.

Objetivos demonstrados:

- Separação entre recebimento HTTP e execução do processamento.
- Comunicação assíncrona por fila de mensagens.
- Persistência de tarefas e eventos pendentes.
- Processamento por Worker independente.
- Integração com serviços gerenciados da AWS.

## 2. Arquitetura e fluxo

### Componentes

| Componente | Responsabilidade |
| --- | --- |
| Frontend React | Interface de criação e consulta; executado localmente na demonstração. |
| API FastAPI | Recebe requisições HTTP, valida dados e disponibiliza consultas. |
| SQLite em EBS | Armazena tarefas e registros da Outbox em volume persistente. |
| Transactional Outbox | Registra o evento na mesma transação da criação da tarefa. |
| Publisher | Publica eventos pendentes da Outbox na SQS. |
| Amazon SQS FIFO | Transporta mensagens de forma assíncrona. |
| Worker | Consome mensagens, executa operações e atualiza tarefas. |
| DLQ | Recebe mensagens que excedem o limite configurado de tentativas. |

### Fluxo

``` text
Usuário
  |
Frontend React
  |
  | HTTP
  v
API FastAPI
  |
  | transação
  v
SQLite: tarefa + evento Outbox
  |
Publisher
  |
  | SendMessage
  v
Amazon SQS FIFO
  |
  | ReceiveMessage
  v
Worker
  |
  | processamento
  v
SQLite: resultado + status
  |
API: consulta
  |
Frontend: exibe resultado
```

1. O usuário envia um texto e escolhe uma operação.
2. A API valida os dados e cria a tarefa no SQLite.
3. Na mesma transação, registra o evento na Outbox.
4. O Publisher identifica eventos pendentes e publica na SQS FIFO.
5. O Worker recebe a mensagem e executa a operação.
6. O Worker persiste o resultado e atualiza o estado da tarefa.
7. Após concluir a persistência, a mensagem é removida da fila.
8. O frontend consulta a API e apresenta o estado atualizado.

### Mecanismos relevantes

- **Transactional Outbox:** tarefa e evento são registrados na mesma
    transação, reduzindo o risco de a tarefa existir sem a intenção de
    publicação.
- **Idempotência:** evita efeitos duplicados em reprocessamentos.
- **Lease e heartbeat:** controlam a execução e permitem renovar a
    visibilidade da mensagem.
- **Visibility Timeout:** controla quando uma mensagem recebida pode
    voltar a ficar disponível.
- **DLQ:** isola mensagens que falham repetidamente, conforme a
    política de redrive.

A SQS transporta eventos; o SQLite mantém o estado persistente das
tarefas.

## 3. Infraestrutura AWS

### EC2

| Recurso | Configuração |
| --- | --- |
| Região | `us-east-2` — Ohio |
| Instance ID | `i-0f5a35fd9fe8feebe` |
| Nome | `TaskFlow-Servidor` |
| Sistema | Ubuntu Server 24.04 LTS |
| Tipo | `t3.micro` |
| IPv4 público registrado | `13.59.56.221` |
| Usuário SSH | `ubuntu` |
| API | `127.0.0.1:8000` |
| Backend | `/opt/taskflow/backend` |
| Dados persistentes | `/var/lib/taskflow` |
| Banco | `/var/lib/taskflow/tasks.db` |

O IPv4 público pode mudar após parar e iniciar a instância, caso não
exista Elastic IP. Se o SSH falhar, confira o endereço atual no console
EC2.

### EBS

- Volume raiz: 8 GiB gp3.
- Volume adicional: 10 GiB gp3.
- Volume adicional montado em `/var/lib/taskflow`.
- O banco SQLite fica no volume adicional, separado do sistema
    operacional.

### Amazon SQS

#### Fila principal

- Nome: `taskflow-tarefas.fifo`.
- Tipo: FIFO.
- Região: `us-east-2`.
- Long polling: 20 segundos.
- Visibility Timeout: 120 segundos.
- Retenção: 4 dias.
- Criptografia: SSE-SQS.
- Redrive: até 5 recebimentos antes do encaminhamento à DLQ.

#### Dead-Letter Queue

- Nome: `taskflow-tarefas-dlq.fifo`.
- Tipo: FIFO.
- Retenção: 14 dias.
- Criptografia: SSE-SQS.

### IAM

A EC2 utiliza a role `TaskFlow-EC2-SQS-Role`, com permissões específicas
na fila principal:

- `sqs:SendMessage`
- `sqs:ReceiveMessage`
- `sqs:DeleteMessage`
- `sqs:ChangeMessageVisibility`
- `sqs:GetQueueAttributes`

O boto3 utiliza as credenciais temporárias da IAM Role da instância. Não
são necessárias Access Keys no código ou no `.env` da aplicação.

### Serviços systemd

| Serviço | Função |
| --- | --- |
| `taskflow-api` | API FastAPI |
| `taskflow-publisher` | Publicação da Outbox na SQS |
| `taskflow-worker` | Consumo e processamento |

Os três serviços estão configurados para iniciar com o sistema e
reiniciar em caso de falha, conforme suas unidades.

## 4. Tecnologias

| Tecnologia | Uso |
| --- | --- |
| Python | Backend e processamento |
| FastAPI | API HTTP |
| Pydantic | Validação |
| SQLite | Persistência e Outbox |
| boto3 | Integração AWS |
| EC2 | Hospedagem do backend |
| EBS | Armazenamento persistente |
| Amazon SQS FIFO | Fila de mensagens |
| IAM Role | Autorização da aplicação |
| systemd | Gerenciamento dos processos |
| React + TypeScript + Vite | Frontend local |
| SSH | Acesso remoto e túnel da API |

## 5. API

A API escuta em `127.0.0.1:8000` na EC2; a porta 8000 não precisa estar
exposta publicamente.

| Método | Endpoint | Finalidade |
| --- | --- | --- |
| `GET` | `/health` | Saúde da API e conexão com banco |
| `GET` | `/` | Página inicial |
| `GET` | `/tasks` | Listar tarefas |
| `POST` | `/tasks` | Criar tarefa |
| `GET` | `/tasks/{task_id}` | Consultar tarefa |
| `GET` | `/docs` | Swagger/OpenAPI |
| `GET` | `/openapi.json` | Especificação OpenAPI |

### Operações aceitas

| Valor de `operation` | Operação |
| --- | --- |
| `word_count` | Contagem de palavras |
| `frequent_words` | Palavras mais frequentes |
| `uppercase` | Converter para maiúsculas |
| `text_stats` | Estatísticas do texto |

### Exemplo de criação

``` http
POST /tasks
Content-Type: application/json
```

``` json
{
  "input_text": "TaskFlow AWS utiliza processamento assincrono com filas de mensagens.",
  "operation": "word_count"
}
```

A API retorna um identificador (`id`) e o estado inicial. Como o
processamento é assíncrono, o primeiro retorno pode apresentar
`pending`. Depois, consulte `GET /tasks/IDENTIFICADOR_DA_TAREFA`.

## 6. Execução para apresentação

### Pré-requisitos

- Linux com cliente SSH.
- Node.js e npm.
- Repositório disponível no notebook.
- Chave `taskflow-chave-ec2.pem` em `~/Downloads/`.
- IP do notebook autorizado na regra SSH do Security Group.

O frontend roda no notebook. A API, o SQLite e Publisher/Worker
continuam na EC2. O notebook não acessa diretamente o SQLite nem a SQS:
ele chama a API, e o backend acessa esses recursos.

### Terminal 1 — túnel SSH

Na raiz do projeto:

``` bash
ssh -i ~/Downloads/taskflow-chave-ec2.pem \
  -L 8000:127.0.0.1:8000 \
  ubuntu@13.59.56.221
```

O encaminhamento criado é:

``` text
Notebook 127.0.0.1:8000  --->  EC2 127.0.0.1:8000
```

Mantenha esse terminal aberto durante a apresentação.

Se houver erro de permissão na chave:

``` bash
chmod 400 ~/Downloads/taskflow-chave-ec2.pem
```

Se o SSH não conectar, confira o IPv4 atual da EC2 e se o IP público do
notebook está autorizado no Security Group.

### Terminal 2 — frontend

Abra outro terminal integrado no VS Code:

``` bash
cd ~/tsi/tsi-2026.2/sd/2°-projeto/TaskFLow-AWS/frontend
npm run dev
```

Abra no navegador o endereço informado pelo Vite, normalmente:

``` text
http://localhost:5173/
```

Mantenha o Vite em execução.

### Terminal 3 — verificar a API

``` bash
curl http://127.0.0.1:8000/health
```

Resposta esperada:

``` json
{
  "status": "healthy",
  "database": "connected"
}
```

Isso confirma que o túnel encaminha a requisição à API na EC2 e que a
API consegue se conectar ao banco.

### Proxy do Vite

Para evitar CORS durante o desenvolvimento local,
`frontend/vite.config.ts` deve conter:

``` typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (caminho) => caminho.replace(/^\/api/, ''),
      },
    },
  },
})
```

O frontend deve chamar caminhos relativos:

``` typescript
fetch('/api/tasks')
fetch('/api/health')
```

O Vite remove `/api` e encaminha a chamada pelo túnel SSH para a API.

**Nota:** esse proxy existe apenas no servidor de desenvolvimento do
Vite; não é usado no build de produção.

## 7. Testes pelo terminal

Execute estes comandos no notebook enquanto o túnel SSH estiver aberto.

### Saúde

``` bash
curl http://127.0.0.1:8000/health
```

### Criar tarefa

``` bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "input_text": "TaskFlow AWS utiliza processamento assincrono e filas de mensagens.",
    "operation": "word_count"
  }'
```

Copie o `id` retornado.

### Consultar tarefa

``` bash
curl http://127.0.0.1:8000/tasks/ID_DA_TAREFA
```

Substitua `ID_DA_TAREFA` pelo identificador recebido. Se o status ainda
for `pending`, consulte novamente após alguns segundos.

### Listar tarefas

``` bash
curl http://127.0.0.1:8000/tasks
```

## 8. Monitoramento

Os comandos abaixo devem ser executados **dentro da sessão SSH da EC2**.

### Estado dos serviços

``` bash
sudo systemctl status taskflow-api taskflow-publisher taskflow-worker
```

### Logs em tempo real

API:

``` bash
sudo journalctl -u taskflow-api -f
```

Publisher:

``` bash
sudo journalctl -u taskflow-publisher -f
```

Worker:

``` bash
sudo journalctl -u taskflow-worker -f
```

Saia da visualização com `Ctrl + C`.

### Serviços com falha

``` bash
sudo systemctl --failed
```

### Reiniciar um serviço

``` bash
sudo systemctl restart taskflow-api
sudo systemctl restart taskflow-publisher
sudo systemctl restart taskflow-worker
```

Reinicie somente o serviço necessário e confira seu estado com
`systemctl status`.

## 9. Segurança e limitações

### Segurança implementada

- API vinculada a `127.0.0.1:8000` na EC2.
- Acesso administrativo por SSH com chave privada.
- Regra SSH do Security Group restrita ao IP autorizado do notebook
    (`/32`).
- IAM Role da EC2 para acesso à SQS.
- Arquivo de ambiente de produção em `/etc/taskflow/taskflow.env`, com
    permissões restritas.
- Banco de dados em volume EBS separado.
- Nenhuma Access Key da AWS no frontend.

### CloudFront e hospedagem do frontend

O plano inicial era hospedar o frontend em um bucket S3 privado e
distribuí-lo pelo CloudFront com HTTPS. A criação da distribuição foi
bloqueada pela AWS com a mensagem de que a conta precisa ser verificada
antes de adicionar novos recursos. Um caso foi aberto no suporte, mas a
liberação ainda não foi confirmada.

**Solução para a apresentação:** frontend local conectado à API da EC2
por túnel SSH. Isso permite demonstrar o processamento real na AWS sem
depender da liberação do CloudFront.

Consequências:

- O frontend não está publicado na internet.
- `localhost:5173` funciona no notebook que executa o Vite.
- O túnel SSH deve permanecer aberto.
- O IP do notebook precisa estar autorizado no Security Group.
- O navegador acessa o frontend local; a API permanece hospedada na EC2.
- O trecho notebook–EC2 é protegido pelo SSH.

### Limitações arquiteturais

- SQLite em uma única EC2; não é uma arquitetura de múltiplos
    escritores distribuídos.
- A implantação atual não representa escala horizontal.
- A demonstração depende da EC2, da rede e do túnel SSH.
- A publicação do frontend em S3 + CloudFront permanece pendente.

### Custos

A conta possui créditos promocionais e plano gratuito, mas isso não
garante que todos os recursos sejam permanentemente gratuitos. Acompanhe
créditos e faturamento no console AWS. Ao encerrar o projeto, avalie
parar ou excluir recursos para evitar cobranças futuras.

## 10. Estado atual

| Item | Situação |
| --- | --- |
| EC2 Ubuntu | Implantada |
| Volume EBS adicional | Montado e validado |
| SQLite no EBS | Criado e validado |
| IAM Role para SQS | Configurada e testada |
| Fila SQS FIFO | Criada e testada |
| DLQ FIFO | Criada e configurada |
| API FastAPI | Implantada e respondendo |
| Publisher | Implantado e ativo |
| Worker | Implantado e ativo |
| systemd | Configurado |
| Fluxo API → Outbox → Publisher → SQS → Worker → SQLite | Testado ponta a ponta |
| Frontend React local | Execução local prevista |
| Integração frontend–API por túnel SSH | Depende da configuração do proxy e validação no navegador |
| Bucket S3 privado | Criado |
| CloudFront | Bloqueado pela verificação da conta |
| HTTPS público do frontend | Pendente |

### Validação ponta a ponta já realizada no backend

Um teste real na EC2 confirmou:

1. A API recebeu e registrou uma tarefa no SQLite.
2. O Publisher publicou o evento na fila FIFO.
3. O Worker recebeu a mensagem e executou `word_count`.
4. O resultado foi persistido no SQLite.
5. A mensagem foi removida da fila.
6. A API retornou a tarefa com estado `completed`.

O fluxo principal do backend foi, portanto, validado em ambiente AWS.

---

## Referência rápida --- apresentação

| Onde | Ação |
| --- | --- |
| Terminal 1 | Abrir o túnel SSH e mantê-lo aberto |
| Terminal 2 | Executar `npm run dev` dentro de `frontend` |
| Terminal 3 | Executar `curl http://127.0.0.1:8000/health` |
| Navegador | Abrir `http://localhost:5173/` |

**Ordem:** túnel SSH → frontend → verificação `/health` → demonstração
de criação e consulta de tarefas.
