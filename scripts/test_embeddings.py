"""Run from the project root: uv run python -m scripts.test_embeddings"""
import math

from app.embeddings import embed_texts, get_embedder


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


if __name__ == "__main__":
    embedder = get_embedder()
    texts = [
        "Java is a programming language.",
        "Spring Boot simplifies backend development.",
        "PostgreSQL is a relational database.",
        "The cat sat on the mat.",
        "A kitten was sitting on the rug.",
    ]
    vectors = embed_texts(embedder, texts)
    print("Model:", embedder.model, "| vectors:", len(vectors), "| dim:", len(vectors[0]))
    print("cat vs kitten:   ", round(cosine(vectors[3], vectors[4]), 3))
    print("cat vs postgres: ", round(cosine(vectors[3], vectors[2]), 3))
