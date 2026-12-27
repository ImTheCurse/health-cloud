"""Read routes: the signed-in user's measurements, shaped for charts.

Grouped by what they measure rather than by table, and named after Google's data
types. Every route needs a session, reads only that user's rows, and keeps to the
sources in ``READ_PLATFORMS``. Ranges are civil dates, half-open: ``end`` is
excluded.
"""

from fastapi import APIRouter

from server.api.data.activity.routes import router as activity_router
from server.api.data.body.routes import router as body_router
from server.api.data.breathing.routes import router as breathing_router
from server.api.data.exercise.routes import router as exercise_router
from server.api.data.food.routes import router as food_router
from server.api.data.heart_rate.routes import router as heart_rate_router
from server.api.data.sleep.routes import router as sleep_router

router = APIRouter(prefix="/data", tags=["data"])
router.include_router(heart_rate_router)
router.include_router(breathing_router)
router.include_router(sleep_router)
router.include_router(activity_router)
router.include_router(exercise_router)
router.include_router(food_router)
router.include_router(body_router)
