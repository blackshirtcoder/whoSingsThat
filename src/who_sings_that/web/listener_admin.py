"""No HTTP role changes or provider reassociation."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.exc import IntegrityError

from who_sings_that.database import listeners

router = APIRouter(prefix="/api/admin/listeners")
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


class NewListener(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: Name
    email: str


class EditListener(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: Name | None = None
    enabled: bool | None = None


@router.get("")
def listing(request: Request):
    with request.app.state.database_engine.connect() as db:
        rows = db.exec_driver_sql(
            "SELECT id,name,email,enabled,administrator,subject IS NOT NULL AS enrolled FROM listeners ORDER BY name,id"
        ).mappings()
        return {"listeners": [dict(row) for row in rows]}


@router.post("", status_code=201)
def create(request: Request, body: NewListener):
    try:
        with request.app.state.database_engine.begin() as db:
            return {"id": listeners.add(db, body.name, body.email)}
    except ValueError:
        raise HTTPException(422, {"message": "Enter a valid Google email address."})
    except IntegrityError:
        raise HTTPException(409, {"message": "That email is already authorized."})


@router.patch("/{key}")
def edit(request: Request, key: str, body: EditListener):
    if body.name is None and body.enabled is None:
        raise HTTPException(422)
    if body.enabled is False and key == request.state.listener.id:
        raise HTTPException(
            409, {"message": "You cannot disable your own administrator account."}
        )
    with request.app.state.database_engine.begin() as db:
        if not db.exec_driver_sql(
            "UPDATE listeners SET name=coalesce(?,name),enabled=coalesce(?,enabled) WHERE id=?",
            (body.name, body.enabled, key),
        ).rowcount:
            raise HTTPException(404)
        if body.enabled is False:
            listeners.revoke(db, key)
    return {"id": key}


@router.post("/{key}/revoke")
def revoke(request: Request, key: str):
    with request.app.state.database_engine.begin() as db:
        if not db.exec_driver_sql("SELECT 1 FROM listeners WHERE id=?", (key,)).first():
            raise HTTPException(404)
        listeners.revoke(db, key)
    return {"id": key}
