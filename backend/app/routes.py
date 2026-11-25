
from fastapi import APIRouter, HTTPException, status

from app import database
from app.schemas import TaskCreate, TaskResponse


# Agrupador das rotas relacionadas às tarefas
router = APIRouter(
    prefix="/tasks",
    tags=["Tarefas"]
)


# Criar uma nova tarefa
@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED
)
def criar_tarefa(task_data: TaskCreate):

    task = database.create_task(
        input_text=task_data.input_text,
        operation=task_data.operation
    )

    return task


# Listar todas as tarefas
@router.get(
    "",
    response_model=list[TaskResponse]
)
def listar_tarefas():

    tasks = database.list_tasks()

    return tasks


# Consultar uma tarefa específica
@router.get(
    "/{task_id}",
    response_model=TaskResponse
)
def consultar_tarefa(task_id: str):

    task = database.get_task(task_id)

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tarefa não encontrada."
        )

    return task
