# Names the fragments take from earlier blocks or from the app.
import logging
import os
from datetime import UTC, datetime, timedelta
from typing import Any

import cent
from cent import token

client = cent.Client("http://localhost:8000/api", api_key=os.environ.get("CENTRIFUGO_API_KEY", ""))
data: Any = {"text": "hi"}
channels = ["news:1", "news:2"]
msg_id = "msg-1"
log = logging.getLogger(__name__)
res: Any = client.publish(channel="news", data=data)
key = token.Key.hmac("secret")
exp = datetime.now(UTC) + timedelta(hours=1)


def handle(data: Any) -> None: ...


def user_from_cookie(cookie: str | None) -> str | None: ...


{{code}}
