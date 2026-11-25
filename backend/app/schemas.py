
from typing import Literal

from pydantic import BaseModel, Field


# Operações disponíveis no TaskFlow
TaskOperation = Literal[
    "word_count",
    "frequent_words",
    "uppercase",
    "text_stats"
]


# Dados que o usuário deverá enviar
class TaskCreate(BaseModel):

    input_text: str = Field(
        min_length=1,
        max_length=10000,
        description="Texto que será processado"
    )

    operation: TaskOperation = Field(
        description="Operação que será executada"
    )


# Estrutura de uma tarefa devolvida pela API
class TaskResponse(BaseModel):

    id: str
    input_text: str
    operation: TaskOperation
    status: Literal[
        "pending",
        "processing",
        "completed",
        "failed"
    ]

    result: str | None
    created_at: str
    updated_at: str
