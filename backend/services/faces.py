import os

from fastapi import HTTPException

from .aws import client


def collection(code):
    return os.environ["PREFIX"] + "-" + code


def create(code):
    client("rekognition").create_collection(CollectionId=collection(code))


def index(code, photo, image):
    response = client("rekognition").index_faces(
        CollectionId=collection(code),
        Image={"Bytes": image},
        ExternalImageId=photo,
        QualityFilter="AUTO",
    )
    return [r["Face"]["FaceId"] for r in response["FaceRecords"]]


def remove(code, faces):
    rek = client("rekognition")
    if faces:
        try:
            rek.delete_faces(CollectionId=collection(code), FaceIds=faces)
        except rek.exceptions.ResourceNotFoundException:
            pass


def drop(code):
    rek = client("rekognition")
    try:
        rek.delete_collection(CollectionId=collection(code))
    except rek.exceptions.ResourceNotFoundException:
        pass


def search(code, a, b):
    rek = client("rekognition")
    try:
        first, second = ({"Bytes": a}, {"Bytes": b})
        face = rek.detect_faces(Image=first)["FaceDetails"]
        tilted = rek.detect_faces(Image=second)["FaceDetails"]
        if (
            len(face) != 1
            or len(tilted) != 1
            or abs(face[0]["Pose"]["Roll"] - tilted[0]["Pose"]["Roll"]) < 12
        ):
            raise HTTPException(
                400, "Keep one face in view. Start upright, then tilt further."
            )
        if not rek.compare_faces(
            SourceImage=first, TargetImage=second, SimilarityThreshold=97
        )["FaceMatches"]:
            raise HTTPException(400, "Faces didn't match. Try brighter lighting.")
        result = rek.search_faces_by_image(
            CollectionId=collection(code),
            Image=first,
            FaceMatchThreshold=98,
            MaxFaces=4096,
        )
        return list({m["Face"]["ExternalImageId"] for m in result["FaceMatches"]})
    except (
        rek.exceptions.InvalidImageFormatException,
        rek.exceptions.InvalidParameterException,
    ):
        raise HTTPException(400, "Unable to read your face. Please retry.")
