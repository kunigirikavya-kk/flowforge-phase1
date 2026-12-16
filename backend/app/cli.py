import asyncio
import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from sqlalchemy import select

from app.database import SessionLocal
from app.engine.executor import WorkflowExecutor
from app.engine.graph import WorkflowGraph
from app.models import Workflow, WorkflowExecution
from app.modules.documents import process_document
from app.modules.etl import clean_and_normalize, export_csv, export_excel, extract_csv, extract_excel, extract_json

app = typer.Typer(help="FlowForge Python-first automation CLI")
workflow_app = typer.Typer(help="Workflow operations")
execution_app = typer.Typer(help="Execution operations")
document_app = typer.Typer(help="Document operations")
etl_app = typer.Typer(help="ETL operations")
app.add_typer(workflow_app, name="workflow")
app.add_typer(execution_app, name="execution")
app.add_typer(document_app, name="document")
app.add_typer(etl_app, name="etl")
console = Console()

@workflow_app.command("list")
def workflow_list():
    with SessionLocal() as db:
        workflows = db.scalars(select(Workflow).order_by(Workflow.created_at.desc())).all()
    table = Table("ID", "Name", "Status")
    for workflow in workflows:
        table.add_row(str(workflow.id), workflow.name, workflow.status)
    console.print(table)

@workflow_app.command("create")
def workflow_create(name: str, description: Optional[str] = typer.Option(None)):
    with SessionLocal() as db:
        workflow = Workflow(name=name, description=description, status="draft", graph_json={})
        db.add(workflow)
        db.commit()
        db.refresh(workflow)
        console.print(f"[green]Created workflow {workflow.id}: {workflow.name}")

@workflow_app.command("validate")
def workflow_validate(path: Path):
    graph = json.loads(path.read_text(encoding="utf-8"))
    errors = WorkflowGraph(graph).validate()
    if errors:
        for error in errors:
            console.print(f"[red]ERROR:[/] {error}")
        raise typer.Exit(code=2)
    console.print("[green]Workflow graph is valid")

@workflow_app.command("run")
def workflow_run(path: Path, timeout: float = typer.Option(300.0)):
    graph = json.loads(path.read_text(encoding="utf-8"))
    result = asyncio.run(WorkflowExecutor(timeout_seconds=timeout).execute(graph))
    console.print(f"[green]Execution completed: {result.status}")
    console.print_json(data=result.context.values)

@workflow_app.command("import")
def workflow_import(path: Path, name: str):
    graph = json.loads(path.read_text(encoding="utf-8"))
    errors = WorkflowGraph(graph).validate()
    if errors:
        raise typer.BadParameter("; ".join(errors))
    with SessionLocal() as db:
        workflow = Workflow(name=name, status="draft", graph_json=graph)
        db.add(workflow)
        db.commit()
        db.refresh(workflow)
        console.print(f"Imported workflow {workflow.id}")

@workflow_app.command("export")
def workflow_export(workflow_id: int, path: Path):
    with SessionLocal() as db:
        workflow = db.get(Workflow, workflow_id)
        if workflow is None:
            raise typer.BadParameter("Workflow not found")
    path.write_text(json.dumps(workflow.graph_json, indent=2), encoding="utf-8")
    console.print(f"Exported workflow to {path}")

@execution_app.command("status")
def execution_status(execution_id: int):
    with SessionLocal() as db:
        execution = db.get(WorkflowExecution, execution_id)
        if execution is None:
            raise typer.BadParameter("Execution not found")
        console.print(f"{execution.id}: {execution.status}")

@execution_app.command("logs")
def execution_logs(execution_id: int):
    with SessionLocal() as db:
        execution = db.get(WorkflowExecution, execution_id)
        if execution is None:
            raise typer.BadParameter("Execution not found")
        console.print_json(data=execution.context_json)

@execution_app.command("cancel")
def execution_cancel(execution_id: int):
    with SessionLocal() as db:
        execution = db.get(WorkflowExecution, execution_id)
        if execution is None:
            raise typer.BadParameter("Execution not found")
        execution.status = "cancelled"
        db.commit()
        console.print(f"Cancelled execution {execution_id}")

@document_app.command("process")
def document_process(path: Path):
    result = process_document(path)
    console.print_json(data={
        "path": result.path,
        "suffix": result.suffix,
        "size_bytes": result.size_bytes,
        "sha256": result.sha256,
        "text_preview": result.text[:2000],
        "metadata": result.metadata,
    })

@etl_app.command("run")
def etl_run(
    input_path: Path,
    output_path: Path,
    required_columns: Optional[str] = typer.Option(None, help="Comma-separated required columns"),
):
    suffix = input_path.suffix.lower()
    if suffix == ".csv":
        frame = extract_csv(input_path)
    elif suffix in (".xlsx", ".xls"):
        frame = extract_excel(input_path)
    elif suffix == ".json":
        frame = extract_json(input_path)
    else:
        raise typer.BadParameter("Supported input formats: CSV, Excel, JSON")
    columns = required_columns.split(",") if required_columns else None
    frame = clean_and_normalize(frame, columns)
    if output_path.suffix.lower() == ".xlsx":
        export_excel(frame, output_path)
    else:
        export_csv(frame, output_path)
    console.print(f"[green]Processed {len(frame)} rows to {output_path}")

if __name__ == "__main__":
    app()
