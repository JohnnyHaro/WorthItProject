"""HTTP entry point for the local WorthIt app."""

from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from accounts import ACCOUNT_PATH, check_local_request, router as account_router
from explanations import ExplanationUnavailable, generate_explanation
from finance import InputError, draw_what_if, evaluate_purchase

app = FastAPI(title="WorthIt", version="0.1.0")
app.include_router(account_router)


class EvaluationRequest(BaseModel):
    profile: dict[str, Any]
    purchase: dict[str, Any]
    goal: dict[str, Any] | None = None


@app.exception_handler(InputError)
async def handle_input_error(_request: Request, error: InputError) -> JSONResponse:
    return JSONResponse(
        status_code=422, content={"field": error.field, "message": str(error)}
    )


@app.exception_handler(RequestValidationError)
async def handle_request_error(request: Request, error: RequestValidationError) -> JSONResponse:
    # The field path lets React take the user back to the input that needs fixing.
    location = error.errors()[0]["loc"]
    field = ".".join(str(part) for part in location[1:])
    message = "Check the profile, purchase and goal data and try again."
    if request.url.path.startswith(ACCOUNT_PATH):
        message = "Check the account information and try again."
    return JSONResponse(status_code=422, content={"field": field, "message": message})


@app.post("/api/evaluate")
def analyze(data: EvaluationRequest) -> dict:
    return evaluate_purchase(data.profile, data.purchase, data.goal)


@app.post("/api/what-if")
def what_if(data: EvaluationRequest) -> dict:
    return draw_what_if(data.profile, data.purchase, data.goal)


@app.post("/api/explain", dependencies=[Depends(check_local_request)])
def explain(data: EvaluationRequest) -> dict:
    # The optional explanation starts from the same Python result as the regular check.
    result = analyze(data)
    try:
        return {"explanation": generate_explanation(result)}
    except ExplanationUnavailable as error:
        raise HTTPException(503, str(error)) from None
