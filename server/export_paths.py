import os
from datetime import datetime

from downloader import get_site_name


def get_export_id(url: str) -> str:
    return get_site_name(url)


def get_export_path(exports_dir: str, url: str) -> str:
    return os.path.join(exports_dir, get_export_id(url))


def get_export_timestamp(export_path: str) -> str | None:
    design_system_path = os.path.join(export_path, "design-system.html")
    candidate = (
        design_system_path if os.path.isfile(design_system_path) else export_path
    )

    try:
        return datetime.fromtimestamp(os.path.getmtime(candidate)).isoformat()
    except OSError:
        return None
