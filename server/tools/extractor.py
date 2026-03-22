import os
import sys

from agno.tools import Toolkit

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
_SERVER_DIR = os.path.dirname(_TOOLS_DIR)
if _SERVER_DIR not in sys.path:
    sys.path.insert(0, _SERVER_DIR)

from downloader import (
    WebsiteDownloader,
    take_preview_screenshot,
)  # noqa: E402
from export_paths import get_export_path  # noqa: E402

EXPORTS_DIR = os.path.join(_SERVER_DIR, "exports")


class WebExtractorToolkit(Toolkit):
    """Toolkit for downloading a full website (HTML, CSS, JS, images, fonts)."""

    def __init__(self):
        super().__init__(name="web_extractor")
        self.register(self.extract_website)

    def extract_website(self, url: str) -> str:
        """Download a website and save all its assets to the exports folder.

        Captures the fully rendered page using a headless Chromium browser,
        downloads every referenced asset (stylesheets, scripts, images, fonts),
        rewrites all URLs to work offline, and saves everything to a stable
        folder inside exports/. Also captures a preview screenshot (preview.png).

        Args:
            url: Full URL of the website to download (e.g. https://example.com).

        Returns:
            A summary string containing the export folder path and extraction logs.
        """
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        export_path = get_export_path(EXPORTS_DIR, url)
        # Note: WebsiteDownloader.__init__ deletes & recreates export_path
        os.makedirs(export_path, exist_ok=True)

        logs: list[str] = []

        def log_callback(msg: str) -> None:
            logs.append(msg)

        try:
            downloader = WebsiteDownloader(url, export_path, log_callback=log_callback)
            success = downloader.process()
            log_text = "\n".join(logs)

            if not success:
                return (
                    f"❌ Falha na extração do site.\n\n"
                    f"**Logs:**\n```\n{log_text}\n```"
                )

            assets_count = len(downloader.resource_cache)
            log_callback("📸 Capturando screenshot para preview...")
            take_preview_screenshot(export_path)

            return (
                f"✅ Site extraído com sucesso!\n"
                f"📁 Pasta: {export_path}\n"
                f"📦 Assets salvos: {assets_count}\n\n"
                f"**Logs:**\n```\n{log_text}\n```\n\n"
                f"export_folder={export_path}"
            )

        except Exception as exc:
            log_text = "\n".join(logs)
            return (
                f"❌ Erro durante a extração: {exc}\n\n"
                f"**Logs:**\n```\n{log_text}\n```"
            )
