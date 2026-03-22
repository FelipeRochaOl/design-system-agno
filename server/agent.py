import os

from dotenv import load_dotenv

load_dotenv()

from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.groq import Groq
from agno.models.anthropic import Claude

from model_defaults import DEFAULT_ANTHROPIC_MODEL, DEFAULT_GROQ_MODEL
from tools import DesignSystemToolkit, WebExtractorToolkit

_SERVER_DIR = os.path.dirname(os.path.abspath(__file__))

groq_model = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL)
groq_key = os.getenv("GROQ_API_KEY")

agent = Agent(
    name="Design System Extractor",
    id="design-system-extractor",
    description=(
        "Agente especializado em baixar sites completos e gerar um design-system.html "
        "showcase a partir do site extraído."
    ),
    model=Groq(
        id=groq_model,
        api_key=groq_key,
    ),
    tools=[WebExtractorToolkit(), DesignSystemToolkit(provider="groq")],
    stream=True,
    markdown=True,
    db=SqliteDb(db_file=os.path.join(_SERVER_DIR, "agno.db")),
    add_history_to_context=True,
    num_history_runs=5,
    instructions=[
        "Você é um agente especializado em extração de sites e geração de design systems.",
        "Responda sempre em português brasileiro.",
        "",
        "Quando o usuário fornecer uma URL, execute SEMPRE as duas etapas a seguir na ordem:",
        "  1. Chame `extract_website` com a URL fornecida e aguarde a conclusão.",
        "  2. No resultado de `extract_website`, localize a linha '📁 Pasta:' e copie o caminho completo.",
        "     Em seguida chame `build_design_system` passando esse caminho como `export_folder`.",
        "",
        "Se a extração falhar, informe o usuário e NÃO tente gerar o design system.",
        "Ao final, informe ao usuário:",
        "  - O caminho onde os arquivos foram salvos",
        "  - A URL relativa para acessar o design-system.html (ex: /exports/{pasta}/design-system.html)",
        "Se o mesmo site for gerado novamente, a pasta existente deve ser substituída.",
        "Se o usuário fornecer uma URL sem protocolo (ex: example.com), adicione https:// automaticamente.",
    ],
)

agent_anthropic = Agent(
    name="Design System Extractor (Anthropic)",
    id="design-system-extractor-anthropic",
    description=(
        "Agente especializado em baixar sites completos e gerar um design-system.html "
        "showcase a partir do site extraído."
    ),
    model=Claude(
        api_key=os.getenv("ANTHROPIC_API_KEY"),
        id=os.getenv("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL),
    ),
    tools=[WebExtractorToolkit(), DesignSystemToolkit(provider="anthropic")],
    stream=True,
    markdown=True,
    db=SqliteDb(db_file=os.path.join(_SERVER_DIR, "agno_anthropic.db")),
    add_history_to_context=True,
    num_history_runs=5,
    instructions=[
        "Você é um agente especializado em extração de sites e geração de design systems.",
        "Responda sempre em português brasileiro.",
        "",
        "Quando o usuário fornecer uma URL, execute SEMPRE as duas etapas a seguir na ordem:",
        "  1. Chame `extract_website` com a URL fornecida e aguarde a conclusão.",
        "  2. No resultado de `extract_website`, localize a linha '📁 Pasta:' e copie o caminho completo.",
        "     Em seguida chame `build_design_system` passando esse caminho como `export_folder`.",
        "",
        "Se a extração falhar, informe o usuário e NÃO tente gerar o design system.",
        "Ao final, informe ao usuário:",
        "  - O caminho onde os arquivos foram salvos",
        "  - A URL relativa para acessar o design-system.html (ex: /exports/{pasta}/design-system.html)",
        "Se o mesmo site for gerado novamente, a pasta existente deve ser substituída.",
        "Se o usuário fornecer uma URL sem protocolo (ex: example.com), adicione https:// automaticamente.",
    ],
)
