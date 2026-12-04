from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.ml.models.base import MLModel


class LogisticRegressionModel(MLModel):
    algorithm = "Regresión Logística"

    def _build_estimator(self):
        # Las variables tienen escalas muy distintas (daño por minuto vs. KDA): se estandarizan.
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=self.random_seed))
