"""Command-line entry point. Later slices add the real commands."""

import typer

from hakf import __version__

app = typer.Typer(help="HAKF (Metis): a knowledge factory.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """HAKF (Metis): a knowledge factory."""


@app.command()
def version() -> None:
    """Print the installed HAKF version."""
    typer.echo(__version__)
