"""
predictor/urls.py
=================
URL routing for the predictor app.

Routes:
    POST   /predict            → manual crop recommendation (all 7 inputs)
    POST   /predict-live       → live crop recommendation (lat, lon, N, P, K)
    GET    /health             → model status check
    GET    /weather            → current weather by lat/lon
    GET    /soil               → soil data by lat/lon
    GET    /satellite          → satellite / NDVI data by lat/lon
    GET    /location/reverse   → reverse geocode lat/lon
    GET    /location/search    → search for a place by query string
    POST   /crops/recommend    → alias for /predict (frontend-friendly path)
    POST   /disease/predict    → leaf disease detection (image upload)
    GET    /market/prices      → market prices by state
    POST   /auth/login         → (stub) user login
    POST   /auth/register      → (stub) user registration
"""

from django.urls import path
from .views import (
    predict,
    predict_live,
    health,
    location_reverse_view,
    location_search_view,
    crops_recommend_view,
)

from .regional import api as regional
from . import farm_analysis, gemini, reports
from . import workspace as w, providers as p, monitoring as m, ledger as l

urlpatterns = [
    path("auth/csrf", w.csrf),
    path("auth/me", w.me),
    path("auth/logout", w.sign_out),
    path("auth/password", w.change_password),
    path("farms/<int:farm_id>/ledger", l.entries),
    path("ledger/<int:entry_id>/delete", l.delete_entry),
    path("farms", w.farms),
    path("farms/<int:farm_id>/delete", w.farm_delete),
    path("farms/<int:farm_id>/tasks", w.tasks),
    path("tasks/<int:task_id>", w.task_update),
    path("history", w.history),
    path("ready", w.ready),
    path("assistant", w.assistant),
    path("assistant/stream", gemini.chat),
    path("connections", farm_analysis.connections),
    path("satellite/history", farm_analysis.trend),
    path("reports/<int:pk>.pdf", reports.report),
    # Core ML endpoints
    path("predict", predict, name="predict"),
    path("predict-live", predict_live, name="predict_live"),
    path("health", health, name="health"),

    # Frontend-facing API endpoints
    path("crops/recommend", crops_recommend_view, name="crops_recommend"),
    path("weather", p.weather, name="weather"),
    path("soil", p.soil, name="soil"),
    path("regional/options", regional.options),
    path("regional/profile", regional.profile),
    path("regional/rank", regional.rank),
    path("regional/data.csv", regional.csv_download),
    path("research", m.research),
    path("satellite/scene", m.scene),
    path("disease/status", m.disease_status),
    path("satellite", m.satellite, name="satellite"),
    path("disease/history", m.disease_history),
    path("disease/predict", m.disease_predict, name="disease_predict"),
    path("market/prices", p.market, name="market_prices"),

    # Location
    path("location/reverse", location_reverse_view, name="location_reverse"),
    path("location/search", location_search_view, name="location_search"),

    # Session authentication
    path("auth/login", w.sign_in, name="auth_login"),
    path("auth/register", w.register, name="auth_register"),
]
