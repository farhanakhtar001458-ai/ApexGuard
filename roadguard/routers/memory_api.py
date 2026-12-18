"""Project memory API — dashboard reads REAL memory files + consistency checks."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response

from roadguard.memory import manager

router = APIRouter()


@router.get("/memory/overview")
def mem_overview() -> dict:
    ov = manager.overview()
    return ov.model_dump(mode="json")


@router.get("/memory/consistency")
def mem_consistency() -> dict:
    return manager.consistency_report().model_dump(mode="json")


@router.get("/memory/files")
def mem_files() -> list[dict]:
    return manager.list_memory_files()


@router.get("/memory/files/{path:path}")
def mem_file(path: str, response: Response) -> str:
    try:
        return manager.read_file(path)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/memory/session/latest")
def mem_session() -> dict:
    return manager.latest_session()


@router.get("/memory/agents")
def mem_agents() -> list[dict]:
    return manager.agent_activity()
