"""
Upgraded Matching Algorithm — v2
---------------------------------
Replaces raw KNN on MediaPipe face-mesh landmarks with proper face-embedding
comparison using DeepFace (VGG-Face / ArcFace / Facenet).

Falls back to the legacy KNN mesh approach if DeepFace is not installed,
so the system stays functional either way.
"""

import os
import json
import traceback
import warnings
from collections import defaultdict

import numpy as np
import pandas as pd

warnings.filterwarnings(action="ignore")

from pages.helper import db_queries

# ── Constants ─────────────────────────────────────────────────────────────────
DEEPFACE_AVAILABLE = False
try:
    from deepface import DeepFace  # noqa: F401
    DEEPFACE_AVAILABLE = True
except ImportError:
    pass

KNN_THRESHOLD = 3.0
COSINE_THRESHOLD = 0.30
DEEPFACE_MODEL = "VGG-Face"  # options: "VGG-Face", "ArcFace", "Facenet512"


def _cosine_distance(a, b):
    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom == 0:
        return 1.0
    return float(1.0 - np.dot(a, b) / denom)


def confidence_from_distance(distance: float, threshold: float) -> float:
    return max(0.0, min(100.0, (1.0 - distance / threshold) * 100))


def _get_embedding(image_path: str):
    try:
        from deepface import DeepFace
        result = DeepFace.represent(
            img_path=image_path,
            model_name=DEEPFACE_MODEL,
            enforce_detection=False,
        )
        if result:
            return result[0]["embedding"]
        return None
    except Exception:
        traceback.print_exc()
        return None


def match_deepface() -> dict:
    resources_dir = "./resources"
    if not os.path.isdir(resources_dir):
        return {"status": False, "message": "No resources directory found"}

    public_cases = db_queries.fetch_public_cases(train_data=False, status="NF")
    if not public_cases:
        return {"status": False, "message": "No public (NF) cases to match against"}

    from pages.helper.data_models import RegisteredCases
    from pages.helper.db_queries import engine
    from sqlmodel import Session, select
    with Session(engine) as session:
        reg_cases = session.exec(
            select(RegisteredCases.id, RegisteredCases.status)
            .where(RegisteredCases.status == "NF")
        ).all()

    if not reg_cases:
        return {"status": False, "message": "No registered NF cases found"}

    matched_images = defaultdict(list)

    reg_embeddings = {}
    for (reg_id, _) in reg_cases:
        img_path = os.path.join(resources_dir, f"{reg_id}.jpg")
        if not os.path.exists(img_path):
            continue
        emb = _get_embedding(img_path)
        if emb is not None:
            reg_embeddings[reg_id] = emb

    if not reg_embeddings:
        return {"status": False, "message": "No usable images found for registered cases"}

    for pub_case in public_cases:
        pub_id = pub_case[0]
        pub_img = os.path.join(resources_dir, f"{pub_id}.jpg")
        if not os.path.exists(pub_img):
            continue

        pub_emb = _get_embedding(pub_img)
        if pub_emb is None:
            continue

        for reg_id, reg_emb in reg_embeddings.items():
            dist = _cosine_distance(pub_emb, reg_emb)
            if dist <= COSINE_THRESHOLD:
                conf = confidence_from_distance(dist, COSINE_THRESHOLD)
                matched_images[reg_id].append((pub_id, float(dist), float(conf)))

    for reg_id in matched_images:
        matched_images[reg_id].sort(key=lambda x: x[1])

    return {"status": True, "result": matched_images, "method": "deepface"}


def get_public_cases_data(status="NF"):
    try:
        result = db_queries.fetch_public_cases(train_data=True, status=status)
        d1 = pd.DataFrame(result, columns=["label", "face_mesh"])
        d1["face_mesh"] = d1["face_mesh"].apply(lambda x: json.loads(x))
        d2 = pd.DataFrame(d1.pop("face_mesh").values.tolist(), index=d1.index).rename(
            columns=lambda x: "fm_{}".format(x + 1)
        )
        df = d1.join(d2)
        for col in df.columns:
            if col != "label":
                df[col] = pd.to_numeric(df[col], errors="coerce")
        return df
    except Exception:
        traceback.print_exc()
        return None


def get_registered_cases_data(status="NF"):
    try:
        from pages.helper.db_queries import engine, RegisteredCases
        from sqlmodel import Session, select

        with Session(engine) as session:
            result = session.exec(
                select(RegisteredCases.id, RegisteredCases.face_mesh, RegisteredCases.status)
            ).all()
            d1 = pd.DataFrame(result, columns=["label", "face_mesh", "status"])
            if status:
                d1 = d1[d1["status"] == status]
            d1["face_mesh"] = d1["face_mesh"].apply(lambda x: json.loads(x))
            d2 = pd.DataFrame(
                d1.pop("face_mesh").values.tolist(), index=d1.index
            ).rename(columns=lambda x: "fm_{}".format(x + 1))
            df = d1.join(d2)
            for col in df.columns:
                if col not in ["label", "status"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
            return df
    except Exception:
        traceback.print_exc()
        return None


def match_knn(distance_threshold=KNN_THRESHOLD) -> dict:
    from sklearn.neighbors import KNeighborsClassifier

    matched_images = defaultdict(list)
    public_cases_df = get_public_cases_data()
    registered_cases_df = get_registered_cases_data()

    if public_cases_df is None or registered_cases_df is None:
        return {"status": False, "message": "Couldn't connect to database"}
    if len(public_cases_df) == 0 or len(registered_cases_df) == 0:
        return {"status": False, "message": "No public or registered cases found"}

    original_reg_labels = registered_cases_df.iloc[:, 0].tolist()
    original_pub_labels = public_cases_df.iloc[:, 0].tolist()

    reg_features = registered_cases_df.iloc[:, 2:].values.astype(float)
    numeric_labels = list(range(len(reg_features)))

    knn = KNeighborsClassifier(n_neighbors=1, algorithm="ball_tree", weights="distance")
    knn.fit(reg_features, numeric_labels)

    for enum_idx, (df_idx, row) in enumerate(public_cases_df.iterrows()):
        pub_label = original_pub_labels[enum_idx]
        face_encoding = np.array(row[1:]).astype(float)
        try:
            closest_distances = knn.kneighbors([face_encoding])[0][0]
            closest_distance = float(np.min(closest_distances))
            if closest_distance <= distance_threshold:
                predicted_idx = knn.predict([face_encoding])[0]
                reg_label = original_reg_labels[predicted_idx]
                conf = confidence_from_distance(closest_distance, distance_threshold)
                matched_images[reg_label].append((pub_label, closest_distance, conf))
        except Exception:
            continue

    return {"status": True, "result": matched_images, "method": "knn_mesh"}


def match(distance_threshold=KNN_THRESHOLD) -> dict:
    if DEEPFACE_AVAILABLE:
        return match_deepface()
    return match_knn(distance_threshold)


def get_match_method() -> str:
    return "DeepFace (VGG-Face embeddings)" if DEEPFACE_AVAILABLE else "KNN Face-Mesh (legacy)"


if __name__ == "__main__":
    print(f"Match method: {get_match_method()}")
    result = match()
    print(result)
