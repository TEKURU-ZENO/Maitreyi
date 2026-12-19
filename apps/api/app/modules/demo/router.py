from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.modules.demo.service import bootstrap_founder_demo

router = APIRouter(prefix="/demo", tags=["founder-demo"])


@router.post("/bootstrap", status_code=status.HTTP_201_CREATED)
def launch_founder_demo(db: Session = Depends(get_db)) -> dict[str, Any]:
    return bootstrap_founder_demo(db, force_reset=False)


@router.post("/reset", status_code=status.HTTP_201_CREATED)
def reset_founder_demo(db: Session = Depends(get_db)) -> dict[str, Any]:
    return bootstrap_founder_demo(db, force_reset=True)
