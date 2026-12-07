
import os

from dataclasses import dataclass
from dotenv import load_dotenv


# Carrega as variáveis definidas no arquivo .env.
load_dotenv()


@dataclass(frozen=True)
class ConfiguracoesAWS:
    """
    Armazena as configurações necessárias para acessar a AWS.
    """

    regiao: str
    fila_url: str

    @classmethod
    def carregar(cls):
        """
        Carrega e valida as configurações do ambiente.
        """

        regiao = os.getenv("AWS_REGION")
        fila_url = os.getenv("SQS_QUEUE_URL")

        configuracoes_ausentes = []

        if not regiao:
            configuracoes_ausentes.append("AWS_REGION")

        if not fila_url:
            configuracoes_ausentes.append("SQS_QUEUE_URL")

        if configuracoes_ausentes:
            nomes = ", ".join(configuracoes_ausentes)

            raise RuntimeError(
                f"Configurações AWS não encontradas: {nomes}"
            )

        return cls(
            regiao=regiao,
            fila_url=fila_url
        )
