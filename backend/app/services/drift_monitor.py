"""DriftMonitor: evalúa el error de las predicciones y activa el reentrenamiento (RF-05, RF-09)."""

from collections.abc import Sequence

from app.ml.drift.base import DriftDetector


class DriftMonitor:
    def __init__(self, detectors: list[DriftDetector]):
        self.detectors = detectors

    def register_outcome(self, predicted: int, actual: int) -> list[str]:
        """Registra un resultado real y devuelve los detectores que reportan drift."""
        error = int(predicted != actual)
        triggered = []
        for detector in self.detectors:
            detector.update(error)
            if detector.drift_detected:
                triggered.append(detector.name)
        return triggered

    def replay(self, errors: Sequence[int]) -> dict[str, int | None]:
        """Pasa una secuencia de errores (1 = falló) por cada detector desde cero.

        Devuelve, por detector, el índice del primer error que disparó drift (o None).
        Al ser determinista y sin estado guardado, el resultado no depende de reinicios del servidor.
        """
        self.reset()
        first: dict[str, int | None] = {d.name: None for d in self.detectors}
        for index, error in enumerate(errors):
            for detector in self.detectors:
                detector.update(int(error))
                if first[detector.name] is None and detector.drift_detected:
                    first[detector.name] = index
        self.reset()
        return first

    def reset(self) -> None:
        for detector in self.detectors:
            detector.reset()
