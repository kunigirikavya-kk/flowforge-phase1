from fastapi import APIRouter

from app.api.v1.ai import router as ai
from app.api.v1.auth import router as auth
from app.api.v1.departments import router as departments
from app.api.v1.operations import approvals_router, notifications_router, tasks_router
from app.api.v1.organizations import router as organizations
from app.api.v1.platform import router as platform
from app.api.v1.platform_extra import analytics_router, integrations_router, templates_router
from app.api.v1.python_modules import router as python_modules
from app.api.v1.users import router as users
from app.routes import router as workflows

router = APIRouter()
router.include_router(auth)
router.include_router(users)
router.include_router(organizations)
router.include_router(departments)
router.include_router(workflows)
router.include_router(platform)
router.include_router(tasks_router)
router.include_router(approvals_router)
router.include_router(notifications_router)
router.include_router(templates_router)
router.include_router(integrations_router)
router.include_router(analytics_router)
router.include_router(ai)
router.include_router(python_modules)
