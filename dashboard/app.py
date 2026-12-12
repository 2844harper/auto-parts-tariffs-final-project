"""Keep the existing Streamlit Cloud entrypoint after the dashboard move."""

import sys
from pathlib import Path


def main():
    """Run the dashboard from its current source directory."""
    source_dir = str(Path(__file__).resolve().parent / "Dashboard_build_up")
    if source_dir not in sys.path:
        sys.path.insert(0, source_dir)

    from Dashboard_build_up.app import main as render_dashboard

    render_dashboard()


if __name__ == "__main__":
    main()
