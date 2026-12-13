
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
    tipo_fila: str

    @classmethod
    def carregar(cls):
        """
        Carrega e valida as configurações do ambiente.
        """

        regiao = os.getenv("AWS_REGION")
        fila_url = os.getenv("SQS_QUEUE_URL")

        # FIFO é a modalidade padrão do projeto.
        tipo_fila = os.getenv(
            "SQS_QUEUE_TYPE",
            "fifo"
        ).strip().lower()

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

        # Valida a modalidade selecionada.
        if tipo_fila not in ("standard", "fifo"):
            raise RuntimeError(
                "SQS_QUEUE_TYPE deve ser 'standard' ou 'fifo'."
            )

        # Identifica a modalidade pelo nome da fila na URL.
        nome_fila = fila_url.rstrip("/").split("/")[-1]

        fila_e_fifo = nome_fila.endswith(".fifo")

        if tipo_fila == "fifo" and not fila_e_fifo:
            raise RuntimeError(
                "A modalidade configurada é FIFO, mas a URL "
                "não corresponde a uma fila FIFO (.fifo)."
            )

        if tipo_fila == "standard" and fila_e_fifo:
            raise RuntimeError(
                "A modalidade configurada é Standard, mas a URL "
                "corresponde a uma fila FIFO (.fifo)."
            )

        return cls(
            regiao=regiao,
            fila_url=fila_url,
            tipo_fila=tipo_fila
        )
