"""Manage exercises and the cue library."""

from fastapi import APIRouter

from app.api.deps import DbDep
from app.schemas.common import Message
from app.schemas.exercise import (
    CueCreate,
    CueOut,
    CueUpdate,
    ExerciseAdminOut,
    ExerciseCreate,
    ExerciseUpdate,
)
from app.services import exercises as service

router = APIRouter()


@router.post(
    "/exercises", response_model=ExerciseAdminOut, status_code=201, summary="Create an exercise"
)
async def create_exercise(body: ExerciseCreate, db: DbDep):
    return await service.create_exercise(db, body.model_dump())


@router.patch(
    "/exercises/{exercise_id}", response_model=ExerciseAdminOut, summary="Edit an exercise"
)
async def update_exercise(exercise_id: int, body: ExerciseUpdate, db: DbDep):
    return await service.update_exercise(db, exercise_id, body.model_dump(exclude_unset=True))


@router.delete("/exercises/{exercise_id}", response_model=Message, summary="Deactivate an exercise")
async def deactivate_exercise(exercise_id: int, db: DbDep):
    await service.deactivate_exercise(db, exercise_id)
    return Message(message="Exercise deactivated")


@router.post(
    "/exercises/{exercise_id}/cues", response_model=CueOut, status_code=201, summary="Add a cue"
)
async def add_cue(exercise_id: int, body: CueCreate, db: DbDep):
    return await service.add_cue(db, exercise_id, body.model_dump())


@router.patch("/cues/{cue_id}", response_model=CueOut, summary="Edit a cue")
async def update_cue(cue_id: int, body: CueUpdate, db: DbDep):
    return await service.update_cue(db, cue_id, body.model_dump(exclude_unset=True))


@router.delete("/cues/{cue_id}", response_model=Message, summary="Delete a cue")
async def delete_cue(cue_id: int, db: DbDep):
    await service.delete_cue(db, cue_id)
    return Message(message="Cue deleted")
