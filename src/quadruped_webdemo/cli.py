"""CLI entrypoints for building and serving the quadruped web demo."""

from __future__ import annotations

import argparse
from pathlib import Path

from .builder import build_application, build_pages_bundle, describe_assets
from .config import DEFAULT_HOST, DEFAULT_PAGES_REPO_NAME, DEFAULT_PORT


def _default_output_dir() -> Path:
    return Path.cwd() / "dist"


def _default_pages_output_dir() -> Path:
    return Path.cwd() / "build" / "gh-pages"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build, serve, and export the quadruped browser demo.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser("build", help="Build static assets.")
    build_parser.add_argument("--output-dir", default=str(_default_output_dir()))
    build_parser.add_argument("--base-path", default="/")

    serve_parser = subparsers.add_parser("serve", help="Build and serve the demo locally.")
    serve_parser.add_argument("--output-dir", default=str(_default_output_dir()))
    serve_parser.add_argument("--base-path", default="/")
    serve_parser.add_argument("--host", default=DEFAULT_HOST)
    serve_parser.add_argument("--port", default=DEFAULT_PORT, type=int)
    serve_parser.add_argument("--no-browser", action="store_true")

    pages_parser = subparsers.add_parser(
        "build-pages",
        help="Build a GitHub Pages bundle with a repository-prefixed base path.",
    )
    pages_parser.add_argument("--output-dir", default=str(_default_pages_output_dir()))
    pages_parser.add_argument("--repo-name", default=DEFAULT_PAGES_REPO_NAME)

    info_parser = subparsers.add_parser("info", help="Print package-local asset locations.")
    info_parser.add_argument("--json", action="store_true")

    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    if args.command == "build":
        build_application(output_dir=args.output_dir, base_path=args.base_path)
        return

    if args.command == "serve":
        app = build_application(output_dir=args.output_dir, base_path=args.base_path)
        app.launch(
            host=args.host,
            port=args.port,
            open_browser=not args.no_browser,
        )
        return

    if args.command == "build-pages":
        build_pages_bundle(output_dir=args.output_dir, repo_name=args.repo_name)
        return

    if args.command == "info":
        info = describe_assets()
        if args.json:
            import json

            print(json.dumps(info, indent=2))
        else:
            for key, value in info.items():
                print(f"{key}: {value}")
        return

    raise RuntimeError(f"Unknown command: {args.command}")
