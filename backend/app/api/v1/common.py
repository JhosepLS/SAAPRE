"""Traducción de errores del dominio a respuestas HTTP (sin filtrar detalles internos)."""

import logging

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.ml.retraining.manager import InsufficientDataError, PatchNotFoundError
from app.pipeline.collectors.base import (
    ExternalAPIError,
    InvalidCredentialsError,
    MissingCredentialsError,
    PlayerNotFoundError,
    RateLimitedError,
)
from app.services.analysis_service import NoDataError, PatchRangeError
from app.services.collection_service import UnsupportedGameError
from app.services.prediction_service import ModelArtifactError

logger = logging.getLogger("saapre.api")

HANDLED_ERRORS = (
    UnsupportedGameError,
    MissingCredentialsError,
    PlayerNotFoundError,
    InvalidCredentialsError,
    RateLimitedError,
    ExternalAPIError,
    NoDataError,
    PatchRangeError,
    PatchNotFoundError,
    InsufficientDataError,
    ModelArtifactError,
    IntegrityError,
)


def not_implemented(feature: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"{feature}: aún no implementado.",
    )


def http_error(exc: Exception) -> HTTPException:
    """Convierte una excepción del dominio en HTTPException. Los mensajes no incluyen secretos."""
    if isinstance(exc, UnsupportedGameError):
        return HTTPException(status.HTTP_501_NOT_IMPLEMENTED, str(exc))
    if isinstance(exc, MissingCredentialsError):
        return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "La clave de la API de Riot no está configurada.")
    if isinstance(exc, PlayerNotFoundError):
        return HTTPException(
            status.HTTP_404_NOT_FOUND, "No se encontró esa cuenta en Riot. Revisa el Riot ID (Nombre#TAG)."
        )
    if isinstance(exc, InvalidCredentialsError):
        logger.error("Riot rechazó la clave del servidor (estado %s).", exc.status_code)
        return HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Riot rechazó la solicitud del servidor. Avisa al administrador."
        )
    if isinstance(exc, RateLimitedError):
        return HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Riot está limitando las solicitudes. Intenta de nuevo en un minuto.",
            headers={"Retry-After": "60"},
        )
    if isinstance(exc, ExternalAPIError):
        return HTTPException(status.HTTP_502_BAD_GATEWAY, "Riot no respondió correctamente. Intenta más tarde.")
    if isinstance(exc, (NoDataError, PatchRangeError, PatchNotFoundError)):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    if isinstance(exc, InsufficientDataError):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    if isinstance(exc, IntegrityError):
        return HTTPException(
            status.HTTP_409_CONFLICT,
            "Hay otra actualización en curso para estos datos. Intenta de nuevo en unos segundos.",
        )
    if isinstance(exc, ModelArtifactError):
        logger.error("Artefacto de modelo inválido: %s", exc)
        return HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "El modelo guardado no es válido; reentrena el modelo."
        )
    raise exc
