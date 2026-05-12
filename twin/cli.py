"""CLI for the twin daemon."""

import os
import sys
import json
import signal
import time
import webbrowser
from pathlib import Path

import click

from twin.config import load_config, save_config, CONFIG_DIR, get_db_path
from twin.daemon import app
from twin.db.identity import set_default_identity

PID_FILE = CONFIG_DIR / "daemon.pid"
PID = None


def _write_pid():
    pid = os.getpid()
    PID_FILE.write_text(str(pid))


def _read_pid():
    if PID_FILE.exists():
        try:
            return int(PID_FILE.read_text().strip())
        except (ValueError, OSError):
            return None
    return None


def _is_running(pid):
    if pid is None:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


@click.group()
def main():
    """Twin — a local-first digital twin daemon."""
    pass


@main.command()
def start():
    """Start the twin daemon and open browser."""
    pid = _read_pid()
    if _is_running(pid):
        click.echo("Twin is already running.")
        sys.exit(1)

    cfg = load_config()
    port = cfg.get("port", 7842)

    # Ensure defaults
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    set_default_identity()

    import uvicorn
    import threading

    def _run_server():
        uvicorn.run(
            "twin.daemon:app",
            host="127.0.0.1",
            port=port,
            log_level="warning",
            reload=False,
        )

    server_thread = threading.Thread(target=_run_server, daemon=True)
    server_thread.start()

    # Write PID
    _write_pid()

    # Open browser after brief delay
    time.sleep(1)
    webbrowser.open(f"http://127.0.0.1:{port}")

    click.echo(f"Twin started on http://127.0.0.1:{port}")
    click.echo("Press Ctrl+C to stop.")

    try:
        signal.pause()
    except KeyboardInterrupt:
        pass
    finally:
        if PID_FILE.exists():
            PID_FILE.unlink()


@main.command()
def stop():
    """Stop the twin daemon."""
    pid = _read_pid()
    if pid and _is_running(pid):
        try:
            os.kill(pid, signal.SIGTERM)
            click.echo("Twin stopped.")
        except OSError as e:
            click.echo(f"Error stopping twin: {e}")
        finally:
            if PID_FILE.exists():
                PID_FILE.unlink()
    else:
        click.echo("Twin is not running.")


@main.command()
def status():
    """Show twin daemon status."""
    pid = _read_pid()
    cfg = load_config()
    running = _is_running(pid)

    click.echo(f"Status:    {'Running' if running else 'Stopped'} (pid: {pid or 'n/a'})")
    click.echo(f"Port:      {cfg.get('port', 7842)}")
    click.echo(f"Provider:  {cfg.get('llm', {}).get('provider', 'none')}")
    vault = cfg.get("vault_path")
    click.echo(f"Vault:     {vault or 'Not connected'}")
    click.echo(f"Setup:     {'Complete' if cfg.get('setup_complete') else 'Incomplete'}")

    db = get_db_path()
    click.echo(f"DB:        {db} ({'exists' if db.exists() else 'empty'})")


@main.command()
def bootstrap():
    """Re-run personality bootstrap."""
    from twin.bootstrap.runner import run_bootstrap
    click.echo("Starting bootstrap…")
    run_bootstrap(rebuild=True)
    click.echo("Bootstrap complete.")


@main.command()
def reset():
    """Delete ~/.twin/ and start over."""
    if not CONFIG_DIR.exists():
        click.echo("Nothing to reset.")
        return

    click.confirm(
        f"This will delete {CONFIG_DIR} and all its contents. Continue?",
        abort=True,
    )
    import shutil
    shutil.rmtree(CONFIG_DIR)
    click.echo("Reset complete.")


if __name__ == "__main__":
    main()