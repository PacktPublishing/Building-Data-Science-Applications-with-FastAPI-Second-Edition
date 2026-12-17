from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from fastapi import status
from fastapi.testclient import TestClient

from chapter13.chapter13_api import app as chapter13_api_app
from chapter13.websocket_object_detection.app import app, object_detection

coffee_shop_image_file = Path(__file__).parent.parent / "assets" / "coffee-shop.jpg"
detected_labels = {"person", "couch", "chair", "laptop", "dining table"}


@pytest.mark.fastapi(app=chapter13_api_app)
@pytest.mark.asyncio
class TestChapter13API:
    async def test_invalid_payload(self, client: httpx.AsyncClient):
        response = await client.post("/object-detection", files={})

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    async def test_valid_payload(self, client: httpx.AsyncClient):
        response = await client.post(
            "/object-detection", files={"image": open(coffee_shop_image_file, "rb")}
        )

        assert response.status_code == status.HTTP_200_OK
        json = response.json()
        objects = json["objects"]
        assert len(objects) > 0
        for object in objects:
            assert "box" in object
            assert object["label"] in detected_labels


class TestChapter13WebSocketobjectDetection:
    def test_single_detection(self):
        with TestClient(app) as client:
            with client.websocket_connect("/object-detection") as websocket:
                websocket.send_bytes(coffee_shop_image_file.read_bytes())
                objects = websocket.receive_json()["objects"]
                assert len(objects) > 0
                for object in objects:
                    assert "box" in object
                    assert object["label"] in detected_labels

    def test_backpressure(self):
        image = coffee_shop_image_file.read_bytes()
        with TestClient(app) as client, patch.object(
            object_detection, "predict", wraps=object_detection.predict
        ) as predict:
            with client.websocket_connect("/object-detection") as websocket:
                for _ in range(11):
                    websocket.send_bytes(image)
                assert websocket.receive_json() is not None
            predict.assert_called_once()
