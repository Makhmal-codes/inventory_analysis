import typer
from .commands.analyze import analyze

app = typer.Typer()
app.command(name="analyze")(analyze)

if __name__ == "__main__":
    app()