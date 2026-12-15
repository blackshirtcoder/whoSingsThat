"""Request and response contracts for catalog confirmations."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from who_sings_that.application.catalog_mutations import Confirmation, Mutation
from who_sings_that.web.admin_catalog_problems import (
    CatalogProblemDetails,
    problem_details,
)
from who_sings_that.web.admin_models import TrackId, TrackResponse


class DeleteSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["delete"]
    track_ids: Annotated[list[TrackId], Field(min_length=1)]

    def mutation(self) -> Mutation:
        return Mutation(self.operation, tuple(self.track_ids))


class ReplacementSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["replace"]
    original_id: TrackId
    replacement_id: TrackId | None = None

    def mutation(self) -> Mutation:
        return Mutation(self.operation, (self.original_id,), self.replacement_id)


class ProblemSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["relocation", "conflict"]
    problem_id: TrackId

    def mutation(self) -> Mutation:
        return Mutation(self.operation, problem_id=self.problem_id)


Selection = Annotated[
    DeleteSelection | ReplacementSelection | ProblemSelection,
    Field(discriminator="operation"),
]


class ExecuteMutation(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    selection: Selection
    token: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    delete_original: bool = False
    candidate_path: Annotated[str, Field(min_length=1)] | None = None
    retained_id: TrackId | None = None

    @model_validator(mode="after")
    def validate_choice(self):
        operation = self.selection.operation
        if (
            (self.candidate_path is not None) != (operation == "relocation")
            or (self.retained_id is not None) != (operation == "conflict")
            or (self.delete_original and operation != "replace")
        ):
            raise ValueError("Invalid choice for the selected catalog operation")
        return self


class PlaylistImpact(BaseModel):
    playlist_id: str
    name: str
    track_ids: tuple[str, ...]


class MutationConfirmation(BaseModel):
    tracks: tuple[TrackResponse, ...]
    playlists: tuple[PlaylistImpact, ...]
    problem: CatalogProblemDetails | None
    tokens: dict[str, str]

    @classmethod
    def from_confirmation(cls, value: Confirmation):
        return cls(
            tracks=tuple(TrackResponse.model_validate(track) for track in value.tracks),
            playlists=tuple(
                PlaylistImpact(
                    playlist_id=id_, name=name, track_ids=tuple(map(str, ids))
                )
                for id_, name, ids in value.playlists
            ),
            problem=problem_details(value.problem) if value.problem else None,
            tokens=value.tokens,
        )
