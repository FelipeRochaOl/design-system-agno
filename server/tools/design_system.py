import os
import re
from typing import Generator

from dotenv import load_dotenv
from groq import Groq as GroqClient
import anthropic as AnthropicClient
from agno.tools import Toolkit

from model_defaults import DEFAULT_ANTHROPIC_MODEL, DEFAULT_GROQ_MODEL

load_dotenv()

# Resolve paths
_SERVER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PROJECT_ROOT = os.path.dirname(_SERVER_DIR)

EXPORTS_DIR = os.path.join(_SERVER_DIR, "exports")
PROMPT_FILE = os.path.join(_PROJECT_ROOT, "prompt", "extract-design-system.md")


class DesignSystemToolkit(Toolkit):
    """Toolkit for generating a design-system.html from an extracted website folder."""

    def __init__(self, provider: str = "groq"):
        super().__init__(name="design_system")
        self.provider = provider
        self.register(self.build_design_system)

    def build_design_system(self, export_folder: str) -> str:
        """Generate a design-system.html showcase from an extracted website folder.

        Reads the index.html from the export folder, combines it with the design
        system extraction prompt, calls the Groq API to generate the showcase,
        and saves the result as design-system.html in the same folder.

        Args:
            export_folder: Path to the extracted website folder (absolute path or
                           folder name relative to exports/). Must contain index.html.

        Returns:
            Path to the generated design-system.html on success, or an error message.
        """
        # Accept both absolute path and bare folder name
        if not os.path.isabs(export_folder):
            export_folder = os.path.join(EXPORTS_DIR, export_folder)

        index_html_path = os.path.join(export_folder, "index.html")
        if not os.path.exists(index_html_path):
            return (
                f"❌ index.html não encontrado em: {export_folder}\n"
                "Verifique se a extração foi concluída com sucesso."
            )

        if not os.path.exists(PROMPT_FILE):
            return f"❌ Arquivo de prompt não encontrado: {PROMPT_FILE}"

        with open(index_html_path, "r", encoding="utf-8", errors="ignore") as fh:
            html_content = fh.read()

        with open(PROMPT_FILE, "r", encoding="utf-8") as fh:
            prompt_template = fh.read()

        # Substitute $ARGUMENTS placeholder with the actual HTML
        prompt = prompt_template.replace(
            "`$ARGUMENTS`",
            f"```html\n{html_content}\n```",
        )
        print(f"Provider is {self.provider}")
        if self.provider == "anthropic":
            model_name = os.getenv("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL)
            client = AnthropicClient.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
            message = client.messages.create(
                model=model_name,
                max_tokens=16384,
                messages=[{"role": "user", "content": prompt}],
            )
            design_system_content = message.content[0].text if message.content else ""
        else:
            model_name = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL)
            client = GroqClient(api_key=os.getenv("GROQ_API_KEY"))
            completion = client.chat.completions.create(
                model=model_name,
                max_tokens=8192,
                messages=[{"role": "user", "content": prompt}],
            )
            design_system_content = completion.choices[0].message.content or ""

        # Strip markdown code fence if the model wrapped the output
        html_match = re.search(
            r"```html\s*([\s\S]*?)```",
            design_system_content,
        )
        if html_match:
            design_system_content = html_match.group(1).strip()
        else:
            # Try to extract starting from <!DOCTYPE or <html if no fence found
            raw_match = re.search(
                r"(<!DOCTYPE\s+html[\s\S]*|<html[\s\S]*)",
                design_system_content,
                re.IGNORECASE,
            )
            if raw_match:
                design_system_content = raw_match.group(1).strip()

        output_path = os.path.join(export_folder, "design-system.html")
        with open(output_path, "w", encoding="utf-8") as fh:
            fh.write(design_system_content)

        # Build relative path from EXPORTS_DIR for the URL (handles domain/timestamp structure)
        relative = self.generate_link_open_design_system(export_folder)
        return f"✅ Design system gerado com sucesso: {relative}"

    def _prepare_prompt(self, export_folder: str) -> tuple[str, str] | str:
        """Read files and build the LLM prompt.

        Returns:
            (prompt, export_folder) on success, or an error string.
        """
        if not os.path.isabs(export_folder):
            export_folder = os.path.join(EXPORTS_DIR, export_folder)

        index_html_path = os.path.join(export_folder, "index.html")
        if not os.path.exists(index_html_path):
            return (
                f"❌ index.html não encontrado em: {export_folder}\n"
                "Verifique se a extração foi concluída com sucesso."
            )

        if not os.path.exists(PROMPT_FILE):
            return f"❌ Arquivo de prompt não encontrado: {PROMPT_FILE}"

        with open(index_html_path, "r", encoding="utf-8", errors="ignore") as fh:
            html_content = fh.read()

        with open(PROMPT_FILE, "r", encoding="utf-8") as fh:
            prompt_template = fh.read()

        prompt = prompt_template.replace(
            "`$ARGUMENTS`",
            f"```html\n{html_content}\n```",
        )
        return prompt, export_folder

    @staticmethod
    def _extract_html(content: str) -> str:
        """Strip markdown code fences, returning raw HTML."""
        html_match = re.search(r"```html\s*([\s\S]*?)```", content)
        if html_match:
            return html_match.group(1).strip()
        raw_match = re.search(
            r"(<!DOCTYPE\s+html[\s\S]*|<html[\s\S]*)",
            content,
            re.IGNORECASE,
        )
        if raw_match:
            return raw_match.group(1).strip()
        return content

    def build_design_system_stream(
        self, export_folder: str
    ) -> Generator[str, None, None]:
        """Stream the design-system.html generation token-by-token.

        Yields text delta chunks as they arrive from the Anthropic streaming
        API. After the stream completes, saves the full output to
        design-system.html and yields a final success message.

        Args:
            export_folder: Path to the extracted website folder.

        Yields:
            Text chunks (deltas) from the model, then a final status message.
        """
        prepared = self._prepare_prompt(export_folder)
        if isinstance(prepared, str):
            yield prepared
            return

        prompt, export_folder = prepared
        model_name = os.getenv("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL)
        client = AnthropicClient.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

        accumulated = []
        with client.messages.stream(
            model=model_name,
            max_tokens=16384,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            for text in stream.text_stream:
                accumulated.append(text)
                yield text

        full_content = self._extract_html("".join(accumulated))

        output_path = os.path.join(export_folder, "design-system.html")
        with open(output_path, "w", encoding="utf-8") as fh:
            fh.write(full_content)

        link = self.generate_link_open_design_system(export_folder)
        yield f"\n\n✅ Design system gerado com sucesso: {link}"

    def generate_link_open_design_system(self, export_folder: str) -> str:
        """Generate a markdown link to the design-system.html for a given export folder."""
        relative = os.path.relpath(export_folder, EXPORTS_DIR)
        return f"[Design System](/exports/{relative}/design-system.html)"
