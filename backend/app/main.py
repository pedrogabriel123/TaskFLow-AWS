
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.routes import router as tasks_router


# Inicialização e encerramento da aplicação
@asynccontextmanager
async def lifespan(app: FastAPI):

    # Executado quando a aplicação inicia
    init_db()

    yield

    # Executado quando a aplicação encerra


# Criação da aplicação FastAPI
app = FastAPI(
    title="TaskFlow AWS",
    description="Sistema de processamento assíncrono de tarefas",
    version="1.0.0",
    lifespan=lifespan
)


# Registro das rotas de tarefas
app.include_router(tasks_router)


# Rota inicial
@app.get("/")
def pagina_inicial():

    return {
        "aplicacao": "TaskFlow AWS",
        "mensagem": "Servidor funcionando!",
        "status": "online"
    }


# Rota de verificação de saúde
@app.get("/health")
def verificar_saude():

    return {
        "status": "healthy"
    }
