class EmbeddingService:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        return self._model

    def encode(self, values: list[str]) -> list[list[float]]:
        if not values:
            return []
        embeddings = self._get_model().encode(values, normalize_embeddings=True)
        return [embedding.tolist() for embedding in embeddings]

    @property
    def dimension(self) -> int:
        dimension = self._get_model().get_sentence_embedding_dimension()
        if not isinstance(dimension, int) or dimension <= 0:
            raise RuntimeError(
                f"Embedding model {self.model_name!r} returned invalid dimension {dimension!r}"
            )
        return dimension
