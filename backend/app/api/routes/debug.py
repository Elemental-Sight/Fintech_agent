"""Debug endpoints for router planning."""

from fastapi import APIRouter

from app.agents.router import build_intent_plan
from app.schemas.api import ChatRequest, PlanDebugResponse

router = APIRouter(prefix="/v1", tags=["debug"])


@router.post("/query/plan", response_model=PlanDebugResponse)
async def query_plan(body: ChatRequest) -> PlanDebugResponse:
    plan = await build_intent_plan(body.message)
    return PlanDebugResponse(plan=plan.model_dump(mode="json"))
