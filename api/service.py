import json
from pathlib import Path
import joblib
import pandas as pd
from src.config import ARTIFACTS_DIR, load_params
from src.models.train import FEATURES_STATS, entrenar_y_evaluar


class HybridPredictorService:
    """
    Servicio que carga los pipelines serializados (NLP y Estadísticas) al iniciar la API
    y calcula la predicción combinada sin reimplementar el preprocesamiento.
    """

    def __init__(
        self,
        artifacts_dir: Path | str | None = None,
        auto_train: bool = True,
    ):
        base_artifacts = Path(artifacts_dir) if artifacts_dir else ARTIFACTS_DIR
        self.artifacts_dir = base_artifacts
        self.nlp_model_path = base_artifacts / "model_nlp.joblib"
        self.stats_model_path = base_artifacts / "model_stats.joblib"
        self.metrics_path = base_artifacts / "metrics.json"

        if auto_train and not self.nlp_model_path.exists():
            entrenar_y_evaluar()

        self.model_nlp = (
            joblib.load(self.nlp_model_path) if self.nlp_model_path.exists() else None
        )
        self.model_stats = (
            joblib.load(self.stats_model_path) if self.stats_model_path.exists() else None
        )
        if self.metrics_path.exists():
            with open(self.metrics_path, "r", encoding="utf-8") as f:
                self.metrics = json.load(f)
        else:
            self.metrics = {}
        self.params = load_params()

    def _verificar_modelo_nlp(self) -> None:
        """Verifica que el artefacto serializado del primer parcial exista y esté cargado."""
        if not self.nlp_model_path.exists():
            raise FileNotFoundError(
                f"No se encontró el artefacto del modelo NLP en {self.nlp_model_path}"
            )
        if self.model_nlp is None:
            self.model_nlp = joblib.load(self.nlp_model_path)

    def _verificar_modelo_stats(self) -> None:
        """Verifica que el artefacto estadístico serializado exista y esté cargado."""
        if not self.stats_model_path.exists():
            raise FileNotFoundError(
                f"No se encontró el artefacto estadístico en {self.stats_model_path}"
            )
        if self.model_stats is None:
            self.model_stats = joblib.load(self.stats_model_path)

    def predict(self, texto: str) -> dict:
        """
        Ejecuta únicamente el pipeline serializado de NLP del primer parcial
        (TextPreprocessor -> TF-IDF -> Clasificador) sobre un comentario.
        """
        self._verificar_modelo_nlp()
        clases_nlp = list(self.model_nlp.classes_)
        probs_nlp_arr = self.model_nlp.predict_proba([texto])[0]
        probs_nlp = {
            clases_nlp[i]: round(float(probs_nlp_arr[i]), 4)
            for i in range(len(clases_nlp))
        }
        etiqueta = max(probs_nlp, key=probs_nlp.get)
        probabilidad = probs_nlp[etiqueta]

        preprocessor = self.model_nlp.named_steps["preprocessor"]
        explicacion_nlp = preprocessor.explain_text(texto)

        return {
            "label": etiqueta,
            "probability": probabilidad,
            "probabilities": probs_nlp,
            "modelo_nlp": self.metrics.get("modelo_nlp_en_produccion", "desconocido"),
            "preprocesamiento": explicacion_nlp,
        }

    def predecir_partido(self, payload: dict) -> dict:
        """Calcula la predicción híbrida combinando NLP (comentarios) y estadísticas."""
        # 1. Predicción de probabilidades desde el pipeline de NLP (comentarios)
        pred_nlp = self.predict(payload["comentario"])
        probs_nlp = pred_nlp["probabilities"]
        explicacion_nlp = pred_nlp["preprocesamiento"]

        # 2. Predicción de probabilidades desde el modelo estadístico (goles y racha)
        self._verificar_modelo_stats()
        df_stats = pd.DataFrame([{col: payload[col] for col in FEATURES_STATS}])
        clases_stats = list(self.model_stats.classes_)
        probs_stats_arr = self.model_stats.predict_proba(df_stats)[0]
        probs_stats = {
            clases_stats[i]: float(probs_stats_arr[i])
            for i in range(len(clases_stats))
        }

        # 3. Ensamble ponderado (Ej. 60% Estadísticas + 40% NLP Comentarios)
        w_stats = self.params["ensamble"]["peso_stats"]
        w_nlp = self.params["ensamble"]["peso_nlp"]

        probs_finales = {}
        for c in ["local", "empate", "visitante"]:
            p_comb = (w_stats * probs_stats.get(c, 0.0)) + (w_nlp * probs_nlp.get(c, 0.0))
            probs_finales[c] = round(p_comb, 4)

        prediccion_ganadora = max(probs_finales, key=probs_finales.get)

        return {
            "prediccion_final": prediccion_ganadora,
            "probabilidades_combinadas": probs_finales,
            "desglose_modelos": {
                "probabilidades_nlp_comentarios": probs_nlp,
                "probabilidades_estadisticas_goles_racha": {
                    k: round(v, 4) for k, v in probs_stats.items()
                },
                "pesos_aplicados": {"peso_stats": w_stats, "peso_nlp": w_nlp},
            },
            "preprocesamiento_paso_a_paso": explicacion_nlp,
        }
