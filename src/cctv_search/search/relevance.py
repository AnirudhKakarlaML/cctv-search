"""Decide whether a frame really shows what was searched for.

Cosine similarity always has a "closest" frame, even when the footage has nothing to do with
the query. So each frame is also compared with a list of everyday scenes. If an unrelated scene
describes the frame clearly better than the query does, the frame is not a match.
"""
import re
from collections.abc import Callable, Sequence

import numpy as np

from ..models import Detection

# Scenes this similar to the query mean nearly the same thing, so they do not compete with it.
SAME_MEANING = 0.75
MIN_DETECTION_CONFIDENCE = 0.5

TEMPLATES = ("a photo of {}", "CCTV footage of {}", "{}")

SCENES = """
a person walking
a person standing still
a person sitting down
a person running
people talking
a group of people
a crowd of people
a man
a woman
a child
a person carrying a bag
a person wearing a backpack
a person using a phone
a person riding a bicycle
a person riding a motorcycle
people fighting
a person falling down
a person holding a gun
a person stealing something
a person opening a door
an empty room
an empty street
an empty parking lot
an empty corridor
a hallway with doors
an office with desks and computers
a classroom with chairs
a shop with shelves of products
a restaurant with tables
a kitchen
a bedroom
a living room with a sofa
a warehouse
a staircase
an elevator
a lobby with seating
a train station platform
an airport terminal
a hospital corridor
a bank counter
a petrol station
a building entrance
a gate and a fence
a garden with grass and trees
a park with a path
a road with traffic
a busy intersection
a car
a parked car
a truck
a van
a bus
a motorcycle
a bicycle
a train
a boat on water
an airplane
a dog
a cat
a bird
a horse
a cow
a suitcase
a handbag
a backpack on the floor
an umbrella
a chair
a table
a bottle
a cup
a plate of food
fruit and vegetables
a laptop computer
a television screen
a book
a box
a trash can
a window
a wall
a wooden floor
a concrete floor
a street lamp
a traffic light
a sign with text
fire and flames
smoke
an explosion
snow on the ground
rain at night
a dark night scene
a blurry image
a sports field
a swimming pool
a beach
mountains
a tall building
a toy
clothes
flowers
a clock
people walking outdoors
people walking indoors
a person in an ordinary room
a public place seen from above
an ordinary CCTV scene with nothing unusual happening
a surveillance camera view
a person standing with empty hands
a person reaching for an item on a shelf
a person looking around
a road seen from above
a plain surface
a white wall
a camera on a tripod
a person holding a camera
a person holding a stick
a person pointing at something
people walking across a campus
a paved path beside a lawn
people in the distance outdoors
""".strip().splitlines()

# "Shooting" alone also means sport or photography, so CLIP scores it highly on harmless scenes.
# A search about guns must also look like someone holding a gun.
GUN_WORDS = set("gun guns gunman gunfire gunshot gunshots gunpoint shooting shooter shoot shooters "
                "pistol pistols rifle rifles handgun handguns shotgun firearm firearms".split())
GUN_SCENE = "a person holding a gun"
# That second test already removes most false matches, so allow a little more doubt here:
# missing a real gun costs more than one extra frame to check.
GUN_ALLOWANCE = 0.02

_PERSON = "person people human humans someone somebody pedestrian pedestrians".split()
_OBJECTS = {word: "person" for word in _PERSON} | {
    word: name for name, words in {
        "car": "car cars", "truck": "truck trucks", "bus": "bus buses",
        "bicycle": "bicycle bicycles bike bikes cycle", "motorcycle": "motorcycle motorcycles motorbike",
        "backpack": "backpack backpacks", "handbag": "handbag handbags",
        "suitcase": "suitcase suitcases", "umbrella": "umbrella umbrellas",
        "bottle": "bottle bottles", "chair": "chair chairs", "laptop": "laptop laptops",
        "dog": "dog dogs", "cat": "cat cats", "bird": "bird birds", "horse": "horse horses",
    }.items() for word in words.split()}
# Words that add nothing a detector would need to check.
_FILLER = set("a an the of in on at with and or some any is are there walking standing moving "
              "visible video footage frame cctv camera".split())


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def named_objects(text: str) -> set[str]:
    """YOLO classes that fully describe the query, or an empty set if it says anything more.

    "person walking" gives {"person"}. "a red car" gives nothing: YOLO cannot confirm the colour.
    """
    words = [word for word in _words(text) if word not in _FILLER]
    if not words or any(word not in _OBJECTS for word in words):
        return set()
    return {_OBJECTS[word] for word in words}


class RelevanceCheck:
    """Built once per query from unit-length query and scene vectors."""

    def __init__(self, text: str, query: np.ndarray, scenes: np.ndarray,
                 min_margin: float = 0.0, gun_scene: np.ndarray | None = None):
        """min_margin is the lead a query needs over the best everyday scene."""
        self.objects = named_objects(text)
        self.min_margin = min_margin
        self.gun_scene = gun_scene if GUN_WORDS & set(_words(text)) else None
        same_meaning = scenes @ query >= SAME_MEANING
        if self.gun_scene is not None:
            self.min_margin -= GUN_ALLOWANCE
            same_meaning |= scenes @ self.gun_scene >= SAME_MEANING
        self.scenes = scenes[~same_meaning]

    def matches(self, frames: np.ndarray, scores: np.ndarray) -> np.ndarray:
        """Which frames show the query, as booleans."""
        return self.margins(frames, scores) >= self.min_margin

    def margins(self, frames: np.ndarray, scores: np.ndarray) -> np.ndarray:
        """Query similarity minus the best unrelated scene's similarity, for unit-length frames."""
        if not len(self.scenes):
            return np.full(len(frames), np.inf)
        if self.gun_scene is not None:
            scores = np.minimum(scores, frames @ self.gun_scene)
        return scores - (frames @ self.scenes.T).max(axis=1)

    def confirmed_by(self, detections: Sequence[Detection]) -> bool:
        """True if YOLO found every object the query names, e.g. a distant "bicycle"."""
        found = {d.class_name for d in detections if d.confidence >= MIN_DETECTION_CONFIDENCE}
        return bool(self.objects) and self.objects <= found


def embed_phrases(embed_texts: Callable[[list[str]], np.ndarray],
                  phrases: Sequence[str]) -> np.ndarray:
    """Average each phrase over a few wordings. This steadies CLIP on short queries."""
    texts = [template.format(phrase.strip()) for phrase in phrases for template in TEMPLATES]
    vectors = embed_texts(texts).reshape(len(phrases), len(TEMPLATES), -1).mean(axis=1)
    return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
